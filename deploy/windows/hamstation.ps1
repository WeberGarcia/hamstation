# SPDX-License-Identifier: GPL-3.0-or-later
<#
.SYNOPSIS
    Prepara, testa e inicia o HamStation Hub no Windows.

.DESCRIPTION
    Compatível com o Windows PowerShell 5.1. Execute a partir da pasta do projeto:

        powershell -ExecutionPolicy Bypass -File deploy\windows\hamstation.ps1

    O parâmetro -ExecutionPolicy Bypass vale só para esta execução e não muda
    nenhuma configuração do Windows.

.PARAMETER Acao
    preparar  cria o ambiente Python, instala dependências e compila a interface
    testar    roda lint e todos os testes (backend e interface)
    iniciar   inicia o servidor em http://127.0.0.1:8000
    tudo      preparar e iniciar (padrão)

.PARAMETER AbrirNavegador
    Abre o painel no navegador ao iniciar.
#>
[CmdletBinding()]
param(
    [ValidateSet('preparar', 'testar', 'iniciar', 'tudo')]
    [string]$Acao = 'tudo',
    [switch]$AbrirNavegador
)

$ErrorActionPreference = 'Stop'
$Raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Venv = Join-Path $Raiz '.venv'
$Python = Join-Path $Venv 'Scripts\python.exe'
$Frontend = Join-Path $Raiz 'frontend'

function Etapa([string]$Texto) {
    Write-Host ''
    Write-Host "==> $Texto" -ForegroundColor Cyan
}

function Executar([string]$Programa, [string[]]$Argumentos) {
    & $Programa @Argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "Falhou: $Programa $($Argumentos -join ' ') (código $LASTEXITCODE)"
    }
}

function Versao-Minima([string]$Texto, [version]$Minima) {
    if ($Texto -match '(\d+)\.(\d+)\.(\d+)') {
        return ([version]"$($Matches[1]).$($Matches[2]).$($Matches[3])") -ge $Minima
    }
    return $false
}

function Verificar-Python {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        throw 'Python não encontrado. Instale o Python 3.11 ou superior em https://www.python.org/downloads/ (marque "py launcher").'
    }
    $versao = & py -3 --version
    if (-not (Versao-Minima "$versao" ([version]'3.11.0'))) {
        throw "É preciso Python 3.11 ou superior; encontrado: $versao"
    }
    Write-Host "Python: $versao"
}

function Verificar-Node {
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        throw 'Node.js não encontrado. Instale a versão LTS em https://nodejs.org (só é usado para compilar a interface).'
    }
    $versao = & node --version
    if (-not (Versao-Minima "$versao" ([version]'22.12.0'))) {
        throw "É preciso Node.js 22.12 ou superior; encontrado: $versao"
    }
    Write-Host "Node.js: $versao"
}

function Preparar {
    Etapa 'Verificando o Python e o Node.js'
    Verificar-Python
    Verificar-Node

    if (-not (Test-Path $Python)) {
        Etapa 'Criando o ambiente virtual (.venv)'
        Executar 'py' @('-3', '-m', 'venv', $Venv)
    }

    Etapa 'Instalando as dependências do backend'
    Executar $Python @('-m', 'pip', 'install', '--upgrade', '--quiet', 'pip')
    Executar $Python @('-m', 'pip', 'install', '--quiet', '-e', "$($Raiz)[dev]")

    Etapa 'Instalando as dependências e compilando a interface'
    Push-Location $Frontend
    try {
        Executar 'npm' @('ci', '--no-audit', '--no-fund')
        Executar 'npm' @('run', 'build')
    }
    finally {
        Pop-Location
    }

    $Env = Join-Path $Raiz '.env'
    if (-not (Test-Path $Env)) {
        Etapa 'Criando o .env a partir do .env.example'
        Copy-Item (Join-Path $Raiz '.env.example') $Env
    }
    Write-Host ''
    Write-Host 'Pronto. O HamStation Hub está preparado.' -ForegroundColor Green
}

function Testar {
    if (-not (Test-Path $Python)) { throw 'Rode primeiro: -Acao preparar' }
    Push-Location $Raiz
    try {
        Etapa 'Lint e formatação (Ruff)'
        Executar $Python @('-m', 'ruff', 'check', '.')
        Executar $Python @('-m', 'ruff', 'format', '--check', '.')
        Etapa 'Testes do backend (Pytest)'
        Executar $Python @('-m', 'pytest', '-q')
    }
    finally {
        Pop-Location
    }
    Push-Location $Frontend
    try {
        Etapa 'Verificação de tipos e testes da interface'
        Executar 'npm' @('run', 'check')
        Executar 'npm' @('test')
    }
    finally {
        Pop-Location
    }
    Write-Host ''
    Write-Host 'Todos os testes passaram.' -ForegroundColor Green
}

function Iniciar {
    if (-not (Test-Path $Python)) { throw 'Rode primeiro: -Acao preparar' }
    if (-not (Test-Path (Join-Path $Frontend 'dist\index.html'))) {
        Write-Warning 'A interface não está compilada; só a API vai responder. Rode: -Acao preparar'
    }
    Etapa 'Iniciando em http://127.0.0.1:8000 (Ctrl+C para parar)'
    if ($AbrirNavegador) {
        Start-Job -ScriptBlock { Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8000' } | Out-Null
    }
    Push-Location $Raiz
    try {
        & (Join-Path $Venv 'Scripts\hamstation.exe')
    }
    finally {
        Pop-Location
    }
}

switch ($Acao) {
    'preparar' { Preparar }
    'testar' { Testar }
    'iniciar' { Iniciar }
    'tudo' { Preparar; Iniciar }
}

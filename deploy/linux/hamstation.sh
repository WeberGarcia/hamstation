#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Prepara, testa e inicia o HamStation Hub no Raspberry Pi OS ou em outro Linux.
# Uso, a partir da pasta do projeto:
#
#   bash deploy/linux/hamstation.sh [preparar|testar|iniciar|tudo]
#
# Este script é para desenvolvimento e testes. A instalação definitiva no
# Raspberry Pi (serviço systemd, quiosque na tela de 7", logs na memória) é
# feita por deploy/linux/instalar.sh (Fase 7a, R1; ADR 0010).
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VENV="$RAIZ/.venv"
PYTHON="$VENV/bin/python"
FRONTEND="$RAIZ/frontend"
ACAO="${1:-tudo}"

etapa() { printf '\n\033[36m==> %s\033[0m\n' "$1"; }
erro() { printf '\033[31mErro: %s\033[0m\n' "$1" >&2; exit 1; }

versao_minima() {  # versao_minima "3.11.2" "3.11.0"
    [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]
}

preparar() {
    etapa "Verificando o Python"
    command -v python3 >/dev/null || erro "instale o Python 3.11 ou superior (sudo apt install python3 python3-venv)"
    local vpy
    vpy="$(python3 -c 'import platform; print(platform.python_version())')"
    versao_minima "$vpy" "3.11.0" || erro "é preciso Python 3.11 ou superior; encontrado: $vpy"
    echo "Python: $vpy"

    if [ ! -x "$PYTHON" ]; then
        etapa "Criando o ambiente virtual (.venv)"
        python3 -m venv "$VENV" || erro "falta o módulo venv (sudo apt install python3-venv)"
    fi

    etapa "Instalando as dependências do backend"
    "$PYTHON" -m pip install --upgrade --quiet pip
    "$PYTHON" -m pip install --quiet -e "$RAIZ[dev]"

    etapa "Interface"
    if command -v node >/dev/null && versao_minima "$(node --version | tr -d v)" "22.12.0"; then
        echo "Node.js: $(node --version)"
        (cd "$FRONTEND" && npm ci --no-audit --no-fund && npm run build)
    elif [ -f "$FRONTEND/dist/index.html" ]; then
        echo "Node.js 22.12+ não encontrado; usando a interface já compilada em frontend/dist."
    else
        echo "Node.js 22.12+ não encontrado e a interface não está compilada."
        echo "Compile no PC (npm run build em frontend) e copie a pasta frontend/dist para cá,"
        echo "ou instale o Node.js LTS (https://nodejs.org). O backend funciona mesmo assim."
    fi

    if [ ! -f "$RAIZ/.env" ]; then
        etapa "Criando o .env a partir do .env.example"
        cp "$RAIZ/.env.example" "$RAIZ/.env"
    fi
    printf '\n\033[32mPronto. O HamStation Hub está preparado.\033[0m\n'
}

testar() {
    [ -x "$PYTHON" ] || erro "rode primeiro: bash deploy/linux/hamstation.sh preparar"
    cd "$RAIZ"
    etapa "Lint e formatação (Ruff)"
    "$PYTHON" -m ruff check .
    "$PYTHON" -m ruff format --check .
    etapa "Testes do backend (Pytest)"
    "$PYTHON" -m pytest -q
    if command -v node >/dev/null && [ -d "$FRONTEND/node_modules" ]; then
        etapa "Verificação de tipos e testes da interface"
        (cd "$FRONTEND" && npm run check && npm test)
    fi
    printf '\n\033[32mTodos os testes passaram.\033[0m\n'
}

iniciar() {
    [ -x "$PYTHON" ] || erro "rode primeiro: bash deploy/linux/hamstation.sh preparar"
    [ -f "$FRONTEND/dist/index.html" ] || echo "Aviso: interface não compilada; só a API vai responder."
    etapa "Iniciando em http://127.0.0.1:8000 (Ctrl+C para parar)"
    cd "$RAIZ"
    exec "$VENV/bin/hamstation"
}

case "$ACAO" in
    preparar) preparar ;;
    testar) testar ;;
    iniciar) iniciar ;;
    tudo) preparar; iniciar ;;
    *) erro "ação desconhecida: $ACAO (use preparar, testar, iniciar ou tudo)" ;;
esac

# HamStation Hub

Painel web para estação de radioamador, com hotspot MMDVM. Desenvolvido no Windows; roda no Raspberry Pi 5 com tela de 7" (1024×600). Visão geral e instalação no `README.md`.

## Antes de começar

- Leia `docs/PENDENCIAS.md`, a lista viva do projeto. Item resolvido vai para "Resolvidas", com data e referência; item novo recebe o próximo número livre da seção.
- Consulte `docs/prompt-mestre.md` (regras do projeto) e `docs/adr/` antes de mudar escopo, arquitetura ou segurança.

## Convenções

- Português (BR) na documentação, nos comentários, nos commits e nos textos da tela.
- Um PR por entrega, com o CI verde.
- Mudança de escopo ou de arquitetura pede ADR novo, que nasce "Proposto"; só o operador aceita. ADR aceito não é reescrito: recebe nota datada ou é substituído. Atualize o índice em `docs/adr/README.md`.
- O roteiro oficial é o do Prompt Mestre v1.5 (`docs/prompt-mestre.md`, seção 22): Fase 7 = Raspberry Pi e versão 1.0 (7a a 7d), Fase 8 = complementos depois da 1.0. Cite a entrega pela fase e pelo item de `docs/PENDENCIAS.md` (ex.: Fase 7a, R1).
- Dependências sempre com versão fixa.
- Arquivos de código começam com `SPDX-License-Identifier: GPL-3.0-or-later`.

## Regras que não podem quebrar

- O TX do hotspot começa bloqueado, e nada transmite sozinho (ADR 0005). Canais só os do plano da Anatel (ADR 0007).
- O Hub não grava a configuração do MMDVMHost; mudar isso exige novo ADR (ADR 0005).
- CAT e SDR estão fora do escopo (ADRs 0002 e 0003).
- Rota que altera algo usa as proteções de login, CSRF e rede local (ADRs 0005 e 0006).
- A auditoria é só de inserção; só a limpeza por prazo apaga registros (ADR 0009).
- Segredos e dados pessoais não vão para o Git, para os logs nem para os exemplos.
- Dado simulado só aparece no modo DEMONSTRAÇÃO, sempre identificado na tela.

## Testes

```powershell
powershell -ExecutionPolicy Bypass -File deploy\windows\hamstation.ps1 -Acao testar
```

Roda Ruff, Pytest, svelte-check e Vitest. O Playwright é à parte, dentro de `frontend`, depois de `npm run build`:

```powershell
$env:HAMSTATION_PYTHON = (Resolve-Path ..\.venv\Scripts\python.exe).Path
npx playwright test
```

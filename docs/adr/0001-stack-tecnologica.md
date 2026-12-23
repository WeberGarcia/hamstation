# ADR 0001: Stack tecnológica e frontend em Svelte

- **Situação:** Aceito
- **Data:** 17/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O Prompt Mestre v1.1 define o backend em Python 3.11+ com FastAPI, WebSocket, SQLite, SQLAlchemy, Alembic e Pytest, e o frontend em "HTML5, CSS3 e JavaScript, sem framework pesado na fase inicial".

O operador pediu uma interface "bem bonita, moderna e inteligente". A interface terá 14 módulos atualizando em tempo real e precisa rodar 24 horas no Chromium em modo quiosque do Raspberry Pi 5, na tela Waveshare DSI de 7" (1024×600, toque), além de PC, tablet e celular.

Ambiente de desenvolvimento confirmado em 17/12/2026: Windows, Python 3.13.17 e Node.js v26.15.0.

## Decisão

1. **Backend** conforme o Prompt Mestre: Python 3.11 ou superior, FastAPI, Uvicorn, Pydantic, SQLAlchemy 2, Alembic, structlog e httpx. O código mantém compatibilidade com Python 3.11 porque o Raspberry Pi OS pode trazer essa versão.
2. **Frontend** em **Svelte 5 compilado pelo Vite, com TypeScript**, como aplicação de página única (SPA) e PWA. Não será usado SvelteKit nem renderização no servidor: o FastAPI serve os arquivos estáticos gerados pelo build.
3. **Node.js é ferramenta de desenvolvimento.** Ele só é necessário para compilar o frontend no PC e no CI. O Raspberry Pi recebe a pasta já compilada e não precisa de Node.
4. **Bibliotecas de apoio do frontend,** adicionadas quando o módulo correspondente for desenvolvido: uPlot (gráficos de séries temporais) e MapLibre GL com tiles do OpenStreetMap (mapas, com atribuição obrigatória).
5. **Testes:** Pytest no backend; Vitest e Playwright no frontend, incluindo a verificação do layout em 1024×600.
6. **Qualidade:** Ruff para lint e formatação; GitHub Actions rodando os testes em Linux e Windows.

## Consequências

- O Svelte é um compilador: o navegador recebe HTML, CSS e JavaScript comuns, sem um framework pesado rodando. Isso preserva a intenção do Prompt Mestre e mantém o pacote pequeno no Pi 5.
- Cada cartão do dashboard vira um componente reativo que se atualiza sozinho com os dados do WebSocket, reduzindo código manual de manipulação de DOM.
- Passa a existir uma etapa de build do frontend. O instalador e a imagem pronta do Raspberry Pi incluem o build pronto.
- Todas as dependências escolhidas têm licença MIT, BSD ou Apache-2.0, compatíveis com GPL-3.0-or-later.
- O Prompt Mestre precisa de uma versão 1.2 que troque a linha "Frontend" da seção 4. A v1.2 só entra em vigor com a aprovação do operador.

## Alternativas consideradas

| Opção | A favor | Contra |
| --- | --- | --- |
| Svelte 5 + Vite (escolhida) | Menor pacote, sem runtime pesado, sintaxe próxima do HTML | Comunidade menor que Vue e React |
| Vue 3 + Vite | Muito popular, bom ecossistema | Runtime de cerca de 35 KB no navegador |
| JavaScript puro (Prompt Mestre v1.1) | Nenhuma ferramenta de build | Muito código manual para tempo real; manutenção pior com o crescimento |

# Pendências do HamStation Hub

Lista viva das pendências do projeto. Cada item resolvido é marcado com `[x]`, com a data e a referência (commit, PR ou decisão), e vai para "Resolvidas" no fim do arquivo. Item novo entra na seção certa com o próximo número livre.

- **Atualizado em:** 23/12/2026

Os números de PR citados aqui são do repositório privado em que o projeto nasceu e não existem neste.

## Prioridade

| Ordem | Item | Responsável |
| --- | --- | --- |
| 1 | D4: roteiro de testes na placa real, incluindo o item 3.4a (chaves do `MMDVM.ini`) | Operador |
| 2 | D9: resto do roteiro da Fase 7a quando a tela chegar (quiosque, toque, brilho) e ADR 0010 | Operador |
| 3 | R1 e R15: Fase 7b (primeiro boot, com o relógio no boot), depois 7c e 7d, quando o operador pedir | Claude |

## Decisões e validações do operador

- [ ] **D4. Teste com a placa real:** rodar `docs/hardware/roteiro-testes-fase6.md` no Raspberry Pi 5 com a MMDVM_HS_Dual_Hat, usando carga fictícia de 50 Ω. Devolver a tabela preenchida, a versão do firmware e a do Pi-Star.
- [ ] **D9. Fase 7a no Raspberry Pi:** rodar `docs/hardware/roteiro-testes-fase7a.md` no Pi 5 com a tela de 7" e aceitar ou ajustar o ADR 0010 (PR #38). Teste parcial em 22/12/2026, no Pi 5 sem a tela: instalação (depois da correção T6), serviço subindo sozinho, reinício com o cadastro mantido, primeira configuração pelo túnel SSH, uso só no Wi-Fi e TX bloqueado, tudo ok. Faltam o quiosque, o toque, o teclado na tela e o brilho (esperam a tela) e a parada rápida com o MMDVMHost de verdade (espera a placa, D4).

## Segurança e conformidade

A exposição na rede (S1 a S4) foi resolvida no PR #30, a conformidade (S5 a S7) nos PRs #33 e #34, e o proxy local (S8) no PR #38.

Nenhuma pendência de segurança aberta no momento.

## Documentação

Nenhuma pendência de documentação no momento.

## Funcionalidades

- [ ] **R1. Instalação no Raspberry Pi (Fase 7, 7a a 7d):** 7a feita no PR #38 (instalador, serviço systemd, quiosque, logs na memória e teclado na tela; ADR 0010), com o teste no Pi em D9. Faltam 7b (primeiro boot), 7c (microSD, backup e atualização) e 7d (imagem pronta e validação).
- [ ] **R2. Módulo Repetidoras (Fase 8a, depois da 1.0):** só existe a página "em breve". Não há backend nem fonte de dados escolhida.
- [ ] **R3. PSK Reporter** no DX Monitor.
- [ ] **R4. Outras redes digitais:** TGIF, FreeDMR, XLX, YSF, P25 e NXDN.
- [ ] **R6. MMDVM-Host novo por MQTT** (ADR 0004).
- [ ] **R7. Gravar a configuração do MMDVMHost** pelo Hub. Hoje ele só confere e alerta. Precisa de um novo ADR (ADR 0005).
- [ ] **R8. WPSD conferido com hardware.**
- [ ] **R9. CAT só de leitura:** possível módulo futuro, sem compromisso (ADR 0002).
- [ ] **R15. Relógio no boot (Fase 7b):** no teste de 22/12/2026, logo depois de ligar, o relógio do Pi ficou uns 30 segundos com cerca de 2 minutos de atraso até acertar pela internet, e o serviço sobe antes disso; os primeiros horários do painel saem errados. Na 7b, esperar a sincronização do relógio (ou avisar na tela enquanto ela não vem).
- [ ] **R16. Telas animadas (depois da 1.0):** ideia do operador em 22/12/2026, só registro. Dar movimento às telas com os dados em tempo real (clima, satélites, comunicação etc.) para deixar o painel mais interessante. Não começar antes da versão 1.0.
- [ ] **R12. Bloquear o duplex quando faltar regra de repetidora:** hoje o painel só avisa (ADR 0007, item 6). Bloquear a liberação ou o início do hotspot quando uma regra do Ato 3448/2026, item 10.5, faltar no `MMDVM.ini`. Depende do R7 (gravar a configuração) e da confirmação das chaves na placa (D4, item 3.4a).

## Testes, CI e ambiente

Nenhuma pendência de testes no momento.

## Manutenção

Nenhuma pendência de manutenção no momento.

## Resolvidas

| Data | Item | Referência |
| --- | --- | --- |
| 23/12/2026 | P6. Telas do sistema no README (`docs/telas/`), sem dados de outros radioamadores, para a publicação do repositório | 23/12/2026 |
| 22/12/2026 | T6. Pacote montado no Windows levava CRLF para `deploy/linux` e o instalador parava no visudo (achado na instalação real no Pi). `.gitattributes` fixa LF em `deploy/linux`, com teste do checkout e do `git archive` com `core.autocrlf=true` | PR #39 |
| 22/12/2026 | S8. As exceções da tela da estação (primeiro administrador, parada rápida sem login, ajustes com `X-Estacao`, primeira configuração) são recusadas quando o pedido traz cabeçalho de proxy (`Forwarded`, `X-Forwarded-*`, `X-Real-IP`, `Via`); a instalação no Pi serve o Hub direto, sem proxy. Testes no Pytest e no CI com systemd | PR #38, ADR 0010 |
| 22/12/2026 | D8. ADRs 0007, 0008 e 0009 aceitos, com a auditoria guardada por 365 dias. Nota 18 do Ato 926/2024 conferida no portal da Anatel: vale só para a linha de 147,0 MHz da Tabela LII, como está no código | decisão do operador, 22/12/2026 |
| 22/12/2026 | S9. O código CSRF passa a ser comparado em tempo constante (`hmac.compare_digest`) em todas as rotas protegidas e na parada rápida | PR #36 |
| 22/12/2026 | T5. Teste de satélites aceitava só 145,85 MHz e falhava quando o SO-50 estava no céu (a tela mostra a subida corrigida pelo Doppler); agora aceita 145,8465 a 145,8535 | PR #36 |
| 22/12/2026 | D5. Prompt Mestre no repositório (`docs/prompt-mestre.md`). As versões 1.2 (17/12), 1.4 e 1.5 (21/12) já tinham sido aprovadas pelo operador no projeto | PR #35 |
| 22/12/2026 | D6. Numeração das fases: vale a do Prompt Mestre v1.5 (6 hotspot, 7 Raspberry Pi e versão 1.0, 8 complementos depois da 1.0) | decisão do operador, 22/12/2026 |
| 22/12/2026 | P2. A instalação no Pi é a Fase 7 da v1.5 (R1) em todo o texto: README, script do Linux, código e ADRs 0005, 0006 e 0008; nota no ADR 0002 | PR #35 |
| 22/12/2026 | P3. Repetidoras na Fase 8a (v1.5): "Em breve" no menu e na página, teste e2e ajustado, nota no ADR 0003 (o módulo segue no R2) | PR #35 |
| 22/12/2026 | P5. `CLAUDE.md` do projeto criado | PR #35 |
| 22/12/2026 | S5. Retenção da auditoria: 365 dias por padrão (`HAMSTATION_AUDITORIA_DIAS`), limpeza diária em transação que mantém a tabela só de inserção, e sessões vencidas apagadas | PR #34, ADR 0009 |
| 22/12/2026 | S6. `HAMSTATION_SECRET_KEY` removida (nunca foi usada); `.env` antigo com a variável continua carregando | PR #34 |
| 22/12/2026 | T4. `npm run dev` conferido com as proteções do ADR 0006: `/ws` pelo proxy, preferências e brilho com `X-Estacao`, recusa sem ele e Host de fora barrado | PR #34 |
| 22/12/2026 | R14. A liberação do TX vem preenchida com o indicativo e a classe do cadastro | PR #34 |
| 22/12/2026 | R13. Assistente de primeira configuração: instalação nova sem cadastro de ninguém, só na tela da estação, com busca de cidade e criação do administrador | PR #33, ADR 0008 |
| 22/12/2026 | S7. Padrões com os dados do autor removidos do `StationConfig` | PR #33, ADR 0008 |
| 22/12/2026 | R5. Edição do cadastro da estação pela tela (Configurações, administrador) | PR #33, ADR 0008 |
| 21/12/2026 | R10. Canais do hotspot pela canalização da Anatel (Ato 926/2024, Tabelas LII e LIII): IVG no simplex, repetidora no duplex, todas as classes; subfaixa de satélite recusada; escolha de canal na tela | PR #32, ADR 0007 |
| 21/12/2026 | R11. Regras de repetidora (Ato 3448/2026, item 10.5) conferidas no `MMDVM.ini` e mostradas no painel, só leitura | PR #32, ADR 0007 |
| 21/12/2026 | D3. Base legal da tabela de faixas confirmada. O Ato 3448/2026 (requisitos operacionais, DOU de 13/03/2026) mantém o Ato 926/2024 como norma técnica de faixas (item 2.11), e a Cartilha 2026-03 também. Todas as classes podem usar 2 m, 1,3 m e 70 cm; a restrição está na canalização (R10) e nas regras de repetidora (R11) | PDFs em `normas/` (fora do Git) |
| 21/12/2026 | M1. Branches remotos mesclados apagados (`claude/project-thread-h7c3qe`, `seguranca/rotas-host-ws`, `docs/adrs-readme-menu`); conteúdo idêntico ao da `main` conferido antes | `git push --delete` |
| 21/12/2026 | D1. ADR 0004 aceito | PR #31 |
| 21/12/2026 | D2. ADR 0005 aceito | PR #31 |
| 21/12/2026 | D7. ADR 0006 aceito | PR #31 |
| 21/12/2026 | S1. rotas de ajuste exigem login pela rede; na tela da estação, cabeçalho `X-Estacao` | PR #30, `283df72` |
| 21/12/2026 | S2. middleware `ConferirHost` contra DNS rebinding (`HAMSTATION_HOSTS_PERMITIDOS`) | PR #30, `283df72` |
| 21/12/2026 | S3. `/ws` recusa navegador com `Origin` diferente do `Host` | PR #30, `283df72` |
| 21/12/2026 | S4. 48 testes em `tests/backend/test_seguranca_rede.py` | PR #30, `283df72` |
| 21/12/2026 | P1. status e visão geral do README atualizados | PR #31 |
| 21/12/2026 | P4. menu e alerta sem PSK Reporter e sem as redes que não existem | PR #31 |
| 21/12/2026 | T3. Testes locais: backend 386, svelte-check sem erros, Vitest 84, Playwright 60 | PR #30 |
| 21/12/2026 | T2. Ambiente local: `.venv` (Python 3.13.17) e `node_modules` (Node 26.15) prontos. O `.env` ainda não foi criado (não é preciso para os testes) | manual, sem o `hamstation.ps1` |
| 21/12/2026 | T1. CI da `main` aprovado depois do merge do PR #29 | run 50860163489, `6d70db2` |
| 21/12/2026 | Fase 6b a 6d (acesso, liberação do TX, parada rápida, Pi-Star) revisada e mesclada | PR #29, `6d70db2` |
| 21/12/2026 | Projeto clonado no computador de desenvolvimento, com as amostras locais `aprs/` e `inmet/` fora do Git | `.git/info/exclude` |

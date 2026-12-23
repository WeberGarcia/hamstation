# ADR 0008: Primeira configuração da estação e edição do cadastro

- **Situação:** Aceito em 22/12/2026 (PR #33)
- **Data:** 22/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O HamStation Hub é distribuído de graça no Brasil. Até aqui, sem o arquivo `data/estacao.json`, o cadastro da estação vinha preenchido no código: nome, indicativo e cidade do autor. Toda instalação nova saía com a identidade do autor. Esse indicativo era usado no login do DX Cluster e do APRS-IS e aparecia na barra superior e no painel. Para trocar, era preciso editar o JSON à mão.

Pendências R13, S7 e R5 de `docs/PENDENCIAS.md`. A autoria do software (copyright no `NOTICE` e no `pyproject.toml`, GPL) não muda: o problema era só a identidade da estação.

## Decisão

1. **Cadastro vazio por padrão.** `StationConfig` não tem mais operador, indicativo nem cidade de fábrica (`None`). A estação está "configurada" quando existe `estacao.json`. O `GET /api/v1/config` devolve `configurada`.
2. **Assistente de primeira configuração** em tela cheia enquanto a estação não estiver configurada. Etapas: boas-vindas, estação (operador, indicativo, classe), localização, hotspot (DMR ID, opcional), administrador e revisão.
3. **Só na tela da própria estação** (loopback), como já valia para o primeiro administrador (ADR 0005). Pela rede, a página explica e não deixa configurar; a recusa vai para a auditoria. Assim ninguém na rede de casa cadastra a estação antes do dono.
4. **Uma chamada só** (`POST /api/v1/estacao/primeira-configuracao`) cria o administrador, entra com ele e grava o cadastro. A senha fraca é recusada antes de gravar o cadastro. Numa instalação antiga que já tem administrador e não tem `estacao.json`, o assistente pede o login desse administrador em vez de criar outro.
5. **Busca de cidade** pelo Open-Meteo Geocoding, a mesma fonte do clima. Ela preenche cidade, estado, país, fuso e grid locator (6 caracteres, calculado pelas coordenadas). Só o nome digitado sai da estação, e só quando o operador clica em buscar. O grid também pode ser digitado, sem internet. A busca é aceita na primeira configuração (na estação) ou para o administrador, para não virar um repasse aberto a quem estiver na rede.
6. **Edição pelo administrador** em Configurações (`PUT /api/v1/estacao`, rede local, login e CSRF). A auditoria guarda só os nomes dos campos que mudaram, nunca os valores (LGPD).
7. **Vale na hora, sem reiniciar o serviço.** O objeto do cadastro é atualizado no lugar, o motor de alertas recebe o fuso novo e o supervisor reinicia os módulos. O DX Cluster e o APRS-IS reconectam com o indicativo novo.
8. **Sem indicativo, nada de login em serviço de fora.** O DX Cluster fica "aguardando o cadastro da estação" e o APRS-IS não conecta. A demonstração usa o indicativo fictício `Q0HUB`.

## Consequências

- Os testes deixam de depender do padrão no código: o contexto de teste e os servidores do Playwright gravam um cadastro fictício explícito. Um servidor do Playwright fica sem cadastro, para testar o assistente.
- Quem atualiza uma instalação que dependia do padrão (sem `estacao.json`) vê o assistente uma vez. Quem já tinha o arquivo não percebe mudança.
- Na tela de 7" ainda falta teclado virtual para digitar no assistente sem teclado físico (Fase 7, R1 em `docs/PENDENCIAS.md`). *(Nota de 22/12/2026: o teclado na tela chegou na Fase 7a, PR #38, ADR 0010.)*
- A liberação do TX pedia indicativo e classe de novo; desde o PR #34 (R14), os dois vêm preenchidos com o cadastro.

## Alternativas consideradas

- **Perguntar no script de instalação (terminal):** recusada. O Raspberry Pi da estação é usado pela tela de toque, e o mesmo cadastro precisa de edição depois pela interface.
- **Manter um padrão genérico ("N0CALL"):** recusada. Um indicativo falso faria login no cluster e no APRS-IS em nome de ninguém e esconderia que a estação não foi configurada.
- **Permitir a primeira configuração pela rede local:** recusada. Quem chegasse primeiro pela rede viraria administrador.
- **Reiniciar o serviço depois de salvar:** recusada. Reiniciar os módulos pelo supervisor tem o mesmo efeito, sem derrubar a interface.

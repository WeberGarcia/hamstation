# ADR 0003: Módulo SDR fora do escopo

- **Situação:** Aceito
- **Data:** 21/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O Prompt Mestre (seção 10) previa um módulo SDR: lista de receptores web de terceiros (KiwiSDR, OpenWebRX, WebSDR), favoritos e abertura do receptor já sintonizado. O menu reservava um bloco "SDR" como módulo futuro da Fase 5.

Em 21/12/2026, ao começar essa entrega, o operador decidiu que o SDR não será usado no projeto.

## Decisão

1. O módulo SDR **sai do escopo**. Não haverá lista de receptores, favoritos nem integração com KiwiSDR, OpenWebRX ou WebSDR.
2. Sai do menu o bloco "SDR" e o seu ícone. O README deixa de listar "Receptores SDR remotos".
3. Nenhuma fonte de dados de receptores (como kiwisdr.com) é acessada pela estação.
4. O SDR pode voltar no futuro como módulo opcional, por um novo ADR.

## Consequências

- O menu passa de 12 para 11 blocos. Com o Painel (2×2), Alertas e Configurações ocupam duas colunas cada para fechar a grade 4×4.
- A Fase 5 fica com meteorologia, avisos, satélites, redes digitais, APRS e repetidoras. *(Nota de 22/12/2026: as repetidoras não foram entregues na Fase 5; pelo Prompt Mestre v1.5 (21/12/2026), o módulo fica na Fase 8a, depois da versão 1.0, item R2 de `docs/PENDENCIAS.md`.)*
- O Prompt Mestre precisa da v1.4 sem a seção do SDR. As instruções do projeto só mudam com a aprovação do operador.

## Alternativas consideradas

- **Manter o bloco como "em breve":** descartado pelo operador; o módulo não será usado.

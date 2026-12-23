# ADR 0002: Controle CAT de transceptor fora do escopo

- **Situação:** Aceito
- **Data:** 17/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O Prompt Mestre v1.1 incluía um módulo de controle CAT do transceptor (Hamlib/rigctld) com transmissão pela interface (seção 16 e Fase 7), e a interface já reservava um indicador "CAT" na barra superior e um bloco "Rádio (CAT)" no menu.

O operador observou que o produto de referência (DPX) não tem controle CAT: ele é um monitor de estação somado a um hotspot MMDVM. O HamStation Hub tem o mesmo foco. O modelo do rádio para o CAT nunca chegou a ser definido.

## Decisão

1. O controle CAT de transceptor e a transmissão comandada pela interface (PTT de um rádio externo) **saem do escopo**. A Fase 7 deixa de existir. *(Nota de 22/12/2026: o Prompt Mestre v1.5, aprovado em 21/12/2026, renumerou as fases sem buracos; a Fase 7 passou a ser "Raspberry Pi e versão 1.0", item R1 de `docs/PENDENCIAS.md`. Nada muda nesta decisão.)*
2. Sai da interface o indicador "CAT" da barra superior e o bloco "Rádio (CAT)" do menu. O Hamlib deixa de ser dependência prevista.
3. A única transmissão do sistema passa a ser a do **hotspot MMDVM** (placa MMDVM_HS_Dual_Hat). As salvaguardas continuam valendo para ela: TX desligado até a configuração ser concluída, frequências conferidas contra as faixas da licença, confirmação para mudanças que afetem a transmissão, auditoria e nenhuma transmissão automática criada pelo HamStation Hub.
4. A categoria de alerta `tx` permanece como categoria de segurança (não pode ser desativada nem silenciada), agora com o nome "Transmissão do hotspot".
5. O CAT pode voltar no futuro como módulo opcional, por um novo ADR, com as salvaguardas da v1.1.

## Consequências

- Menos superfície de risco: não há caminho de PTT de rádio externo pela rede.
- O menu passa de 13 para 12 blocos; o bloco "Configurações" ocupa duas colunas para fechar a grade 4×4.
- O Prompt Mestre precisa da v1.2 sem o CAT. As instruções do projeto só mudam com a aprovação do operador.

## Alternativas consideradas

- **Manter o CAT na Fase 7:** descartado pelo operador; não faz parte do conceito de monitor + hotspot.
- **CAT só de leitura (frequência e modo, sem PTT):** fica como possibilidade de um módulo futuro, sem compromisso.

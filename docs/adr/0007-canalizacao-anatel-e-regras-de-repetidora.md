# ADR 0007: Canais do hotspot pela canalização da Anatel e regras de repetidora

- **Situação:** Aceito em 22/12/2026 (PR #32)
- **Data:** 21/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O ADR 0005 criou a tabela de faixas do hotspot: 144 a 148 MHz e 430 a 440 MHz para as classes A, B e C, com as subfaixas de satélite só como aviso. Para um software distribuído de graça no Brasil, isso é permissivo demais: o operador podia liberar qualquer frequência dentro da faixa, fora do plano de canais da Anatel e até dentro da subfaixa exclusiva de satélites. Os próprios dados de exemplo (RX 433,8 / TX 438,8 MHz) não eram par de repetidora do plano.

As normas conferidas (o PDF do Ato 3448/2026 está em `normas/`, fora do Git; a Tabela LII e a Nota 18 do Ato 926/2024 foram conferidas em 22/12/2026 no texto do [portal da Anatel](https://informacoes.anatel.gov.br/legislacao/atos-de-requisitos-tecnicos-de-gestao-do-espectro/2024/1919-ato-926), que não substitui o do DOU de 05/02/2024):

- **Resolução Anatel nº 697/2018:** 2 m (144 a 148 MHz), 1,3 m (220 a 225 MHz) e 70 cm (430 a 440 MHz) valem para todas as classes.
- **Ato Anatel nº 926/2024** (requisitos técnicos, em vigor):
  - seção 9, Tabela LII: canalização de repetidora de fonia, `Fn = F1 + BW x (n - 1)` (RX da repetidora) e `F'n = Fn + ED` (TX). Na linha de 147,0 MHz vale a Nota 18: ali `Fn` é a transmissão;
  - seção 10, Tabela LIII: canalização de IVG (Internet Voice Gateway), `Fn = F1 + BW x (n - 1)`;
  - item 6.10: não é permitida criptografia em voz digital.
- **Ato Anatel nº 3448/2026** (requisitos operacionais, de 11/03/2026, DOU de 13/03/2026): mantém o Ato 926/2024 como norma técnica (item 2.11). O item 10.5 traz as regras da estação repetidora: identificação automática a cada hora no máximo, controle e desligamento remotos (10.5.1), no máximo 5 s de transmissão depois do sinal de entrada (10.5.2), desligamento automático depois de 10 minutos de uso contínuo, reiniciado a cada pausa (10.5.3), e acesso aberto a todos, sem codificação que restrinja (10.5.5).

Pendências D3, R10 e R11 de `docs/PENDENCIAS.md`.

## Decisão

1. **Hotspot simplex é IVG; hotspot duplex é estação repetidora.** O modo sai do par de frequências: RX igual a TX é simplex, diferente é duplex.
2. **Só canal do plano.** A tabela (`dados/faixas-hotspot.json`, versão `2026-12-21-canais`) passa a guardar os parâmetros das Tabelas LII e LIII (F1, ED, BW, N), com a fonte de cada linha. O servidor calcula os canais e aceita só o par RX/TX exato de um canal:

   | Modo | Faixa | Canais (RX) | TX | N |
   | --- | --- | --- | --- | --- |
   | IVG | 2 m | 145,015 a 145,195 MHz, a cada 15 kHz | = RX | 13 |
   | IVG | 1,3 m | 223,715 a 223,745 MHz, a cada 15 kHz | = RX | 3 |
   | IVG | 70 cm | 433,065 a 433,140 MHz, a cada 15 kHz | = RX | 6 |
   | Repetidora | 2 m | 144,61 a 144,89 MHz, a cada 20 kHz | +600 kHz | 15 |
   | Repetidora | 2 m | 146,01 a 146,37 MHz, a cada 20 kHz | +600 kHz | 19 |
   | Repetidora | 2 m | 147,60 a 147,99 MHz, a cada 30 kHz (Nota 18) | −600 kHz | 14 |
   | Repetidora | 1,3 m | 222,26 a 223,38 MHz, a cada 40 kHz | +1,6 MHz | 29 |
   | Repetidora | 70 cm | 434,025 a 434,975 MHz, a cada 25 kHz | +5 MHz | 39 |

   As faixas de 6 m, 33 cm e 23 cm das tabelas ficam de fora: a placa MMDVM_HS_Dual_Hat (ADF7021) não opera nelas.
3. **Subfaixa de satélite recusada**, não só avisada (145,8 a 146 MHz e 435 a 438 MHz). Nenhum canal do plano cai nelas; a conferência continua valendo para uma tabela trocada pelo operador.
4. **Recusa com o canal mais próximo**, para o operador corrigir sem abrir o Ato.
5. **Tela de liberação por escolha, não por digitação:** modo (simplex IVG ou duplex repetidora), faixa e canal. O "Importar do MMDVMHost" acha o canal quando as frequências batem; quando não batem, avisa e deixa o canal em branco.
6. **Regras de repetidora (R11), só leitura.** No duplex, `GET /api/v1/hotspot/repetidora` confere o arquivo do MMDVMHost e o painel mostra cada regra como atendida, faltando ou "conferir" (sem valor no arquivo):
   - identificação: `[CW Id] Enable=1` e `Time` de até 60 min (`[FM] CallsignTime` com FM ligado);
   - cauda: `TXHang` de até 5 s nos modos digitais ligados (`[FM] HangTime` no FM);
   - desligamento automático: `[General] Timeout` de 1 a 600 s (`[FM] Timeout` no FM);
   - acesso aberto: nenhum `SelfOnly=1` nem `WhiteList` nos modos ligados;
   - controle e desligamento remotos: atendidos pela parada rápida do HamStation Hub;
   - criptografia: o MMDVMHost não cifra a voz (aviso para os rádios).

   O resultado traz só a regra e o valor conferido, nunca o conteúdo do arquivo (senhas de rede ficam de fora). Por enquanto o painel avisa e não bloqueia a liberação: o HamStation Hub ainda não grava o arquivo do MMDVMHost (R7), e os nomes das chaves precisam ser confirmados numa placa real.
7. **Todas as classes.** A tabela tem `"classes": ["A", "B", "C"]`; a classe continua obrigatória no pedido e na auditoria.

## Consequências

- A versão nova da tabela invalida a conferência anterior: o administrador confere de novo e, se o TX estava liberado fora do plano, ele volta a ficar bloqueado até um canal válido ser escolhido.
- Uma tabela do operador no formato antigo (`faixas`) é recusada com mensagem que aponta este ADR.
- Os dados de exemplo e a demonstração passam a usar RX 434,200 / TX 439,200 MHz (canal 8 de repetidora em 70 cm), com as regras de repetidora atendidas.
- Os nomes das chaves do `MMDVM.ini` seguem o arquivo de referência do MMDVMHost e entram no roteiro de testes com a placa (D4). Pi-Star e WPSD podem usar padrões diferentes quando a chave falta; por isso "sem valor" aparece como "conferir", e não como atendido.
- Bloquear a liberação quando uma regra de repetidora faltar fica para quando o R7 (gravar a configuração) existir.

## Alternativas consideradas

- **Manter a faixa livre com aviso:** recusada. Num software distribuído, a configuração padrão precisa seguir o plano da Anatel sem depender do conhecimento de cada operador.
- **Lista fixa de frequências no JSON:** recusada. Guardar os parâmetros do Ato (F1, ED, BW, N) deixa a tabela igual ao texto da norma e fácil de conferir.
- **Tolerância de alguns kHz em torno do canal:** recusada. O ajuste fino do cristal fica em `RXOffset`/`TXOffset` do MMDVMHost; a frequência nominal precisa ser a do canal.
- **Bloquear a liberação no duplex quando faltar uma regra do item 10.5:** adiada (item 6 acima).

# ADR 0004: Integração com o MMDVMHost

- **Situação:** Aceito em 21/12/2026 (entrega 6a, PR #28)
- **Data:** 21/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O hotspot MMDVM (seção 8 do Prompt Mestre) é a única fonte de RF do sistema. O ecossistema aberto já tem o MMDVMHost (g4klx, GPL-2.0), que fala com a placa MMDVM_HS_Dual_Hat, e os gateways (DMRGateway, YSFGateway, P25Gateway, NXDNGateway). O Pi-Star e o WPSD usam esses mesmos programas.

Em dezembro de 2026 o MMDVMHost oficial (agora chamado MMDVM-Host) não grava mais log em arquivo: escreve na saída padrão e publica por MQTT (tópicos `<Name>/log` e `<Name>/json`). O Pi-Star, o WPSD e as versões até 2025 gravam `/var/log/pi-star/MMDVM-AAAA-MM-DD.log`. O texto de cada linha é o mesmo nos três caminhos.

## Decisão

1. O HamStation Hub **não reimplementa** o MMDVMHost nem fala direto com a placa. Ele lê o que o MMDVMHost registra e, nas próximas entregas, controla o serviço dele com as salvaguardas da seção 16.
2. Na entrega 6a a leitura é **só leitura**: linhas do log (arquivo do dia, com rotação diária em UTC) e um resumo do arquivo de configuração.
3. O resumo da configuração é montado por uma **lista fechada de campos** (indicativo, ID, duplex, frequências, modos, porta do modem, display, pasta do log). Nenhum outro campo sai do arquivo, e por isso senhas de rede e de MQTT nunca chegam ao frontend nem aos logs.
4. O leitor de linhas não depende de onde a linha veio, para que a leitura por MQTT (MMDVM-Host novo) entre depois sem mudar o painel.
5. O painel só diz o que o log registrou: "recebendo por RF" ou "recebendo da rede". Não afirma que o hotspot transmitiu (seção 8).
6. Sem MMDVMHost no computador, o módulo fica aguardando e explica o motivo. No modo DEMONSTRAÇÃO, um simulador escreve linhas no mesmo formato, com indicativos de prefixo Q (não atribuído a radioamadores).

## Consequências

- O painel funciona igual com Pi-Star, WPSD ou MMDVMHost instalado à mão, desde que o log em arquivo esteja ligado.
- A versão do firmware da placa aparece no painel quando o log trouxer a linha "MMDVM protocol version", o que resolve a pendência da seção 27 com a placa real.
- A leitura por MQTT fica para uma entrega própria, quando o Pi usar o MMDVM-Host novo.

## Alternativas consideradas

- **Falar direto com a placa pela serial:** descartado. Duplicaria o MMDVMHost, que é mantido pela comunidade, e aumentaria o risco de TX indevido.
- **Ler o painel web do Pi-Star:** descartado. É HTML sem contrato estável e depende do Pi-Star.

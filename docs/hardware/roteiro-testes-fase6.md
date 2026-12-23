# Roteiro de testes com a placa real (Fase 6, entrega 6d)

Para fazer no Raspberry Pi 5 com a MMDVM_HS_Dual_Hat v1.3 e o Pi-Star (ou WPSD). Anote o resultado de cada item (ok, falhou, observação) e mande para o projeto. Nada aqui é dado como validado sem esse retorno.

**Segurança antes de tudo**

- Faça os testes com **antena fictícia (carga de 50 Ω)** ou com a potência mínima da placa, nas frequências da sua licença.
- Tenha à mão a parada rápida (botão vermelho no alto da tela do Hotspot e na barra inferior).
- O rádio de teste deve estar programado com o seu indicativo e DMR ID.

## 1. Preparação

1. Instale a regra do sudo: `sudo install -m 0440 deploy/linux/99-hamstation-hotspot.sudoers /etc/sudoers.d/` (troque `hamstation` pelo usuário do serviço) e confira com `sudo visudo -c`.
2. Confira que o log em arquivo está ligado no Pi-Star: existe `/var/log/pi-star/MMDVM-AAAA-MM-DD.log` com a data de hoje (UTC)?
3. Abra o HamStation Hub na tela de 7" e vá em Hotspot.

| Item | Esperado | Resultado |
| --- | --- | --- |
| 1.1 Painel lendo o log | "Lendo o log do MMDVMHost", frequências e "Duplex" corretos | |
| 1.2 Versão do firmware | Rodapé mostra "Placa: MMDVM_HS_Dual_Hat-v…" (anote a versão) | |
| 1.3 Serviços | Transmissão → Serviços lista `mmdvmhost` e os gateways com o estado certo | |
| 1.4 Alerta de TX bloqueado | Com o MMDVMHost rodando e o TX ainda bloqueado no Hub, aparece "Hotspot no ar com o TX bloqueado" | |

## 2. Parada rápida e vigia do Pi-Star

| Item | Esperado | Resultado |
| --- | --- | --- |
| 2.1 Parar na tela da estação | Um toque em PARAR HOTSPOT para o MMDVMHost em até 5 s, sem pedir senha | |
| 2.2 Continua parado | Depois de 5 minutos, o MMDVMHost segue parado (o `mmdvmhost.timer` do Pi-Star não religou) | |
| 2.3 Parar pela rede sem login | De outro computador, a parada é recusada e a recusa aparece na Auditoria | |
| 2.4 Comando manual | `systemctl status mmdvmhost` confirma "inactive" | |

## 3. Acesso e liberação

| Item | Esperado | Resultado |
| --- | --- | --- |
| 3.1 Criar administrador | Só funciona na tela da estação; de outro computador aparece a explicação | |
| 3.2 Login pela rede | Funciona de um computador da rede local; de fora (por exemplo, 4G sem VPN) é recusado | |
| 3.3 Importar do Pi-Star | "Importar do MMDVMHost" preenche o indicativo, acha o canal (modo, faixa e canal) e mostra "Pi-Star x.y.z"; com frequência fora do plano, avisa e deixa o canal em branco | |
| 3.4 Canal do plano da Anatel | Só aparecem canais do Ato 926/2024 (IVG no simplex, repetidora no duplex); uma frequência fora do plano posta à mão no arquivo é apontada | |
| 3.4a Regras de repetidora (duplex) | O quadro "Regras de repetidora" bate com o `MMDVM.ini` da placa: `[CW Id]`, `TXHang`, `[General] Timeout` e `SelfOnly`. Anote toda chave que o Pi-Star/WPSD escreva com outro nome (ADR 0007) | |
| 3.5 Liberar | Depois de conferir a tabela e segurar o botão, o TX fica "Liberado" e a Auditoria registra | |
| 3.6 Iniciar | "Iniciar hotspot" pede para segurar e o MMDVMHost volta a rodar | |

## 4. Rádio e duplex

Com o TX liberado e o MMDVMHost rodando:

| Item | Esperado | Resultado |
| --- | --- | --- |
| 4.1 DMR slot 1 | Chamada do rádio no TS1 aparece no cartão "Slot 1" com BER | |
| 4.2 DMR slot 2 | Chamada no TS2 aparece no cartão "Slot 2" (duplex: os dois slots) | |
| 4.3 Duas chamadas simultâneas | Uma pela rede num slot e outra pelo rádio no outro, ao mesmo tempo | |
| 4.4 C4FM (YSF) | Chamada aparece com o refletor/DG-ID | |
| 4.5 P25 e NXDN | Se tiver rádio, chamada aparece no cartão do modo | |
| 4.6 D-Star | Anote se a placa e o firmware aceitam (pendência do hardware) | |
| 4.7 Assistente de offset | Depois de 5 chamadas pelo rádio, o assistente dá uma recomendação coerente com o BER | |
| 4.8 Potência e frequência | Medidor ou outro rádio confirma a frequência de TX liberada no Hub | |

## 5. Volta ao estado seguro

1. Use a parada rápida e confira que o MMDVMHost parou.
2. Em Transmissão, toque em "Bloquear TX".
3. Mande para o projeto: esta tabela preenchida, a versão do firmware (item 1.2), a versão do Pi-Star e um trecho do log do MMDVMHost do teste (sem a seção de senhas do arquivo de configuração).

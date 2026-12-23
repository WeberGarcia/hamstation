# Roteiro de testes no Raspberry Pi (Fase 7a)

Para fazer no Raspberry Pi 5 com a tela DSI de 7" e o Raspberry Pi OS com área de trabalho (labwc). Anote o resultado de cada item (ok, falhou, observação) e mande para o projeto. Nada aqui é dado como validado sem esse retorno.

O que já foi testado fora do Pi: a instalação de verdade num Ubuntu com systemd (job "Instalação no Linux (systemd)" do CI), o teclado na tela no Playwright em 1024×600 e o instalador em modo simulado no Pytest. O que só dá para ver no Pi está abaixo.

**Segurança:** a instalação não libera transmissão nem mexe na configuração do MMDVMHost. Se a placa estiver ligada, mantenha a carga fictícia de 50 Ω como no roteiro da Fase 6.

## 1. Instalação

1. Atualize o sistema e instale o necessário: `sudo apt update && sudo apt install -y git python3-venv chromium curl`.
2. Traga o projeto: `git clone https://github.com/WeberGarcia/hamstation.git && cd hamstation`.
3. A interface precisa estar compilada. Sem Node.js no Pi, rode `npm run build` em `frontend` no PC e copie a pasta `frontend/dist` para a mesma pasta no Pi.
4. Instale: `sudo bash deploy/linux/instalar.sh` (com o usuário da área de trabalho; o instalador usa quem chamou o sudo).

| Item | Esperado | Resultado |
| --- | --- | --- |
| 1.1 Instalador | Termina com "Pronto. O HamStation Hub responde em http://127.0.0.1:8000" | |
| 1.2 Tempo | Anote quanto tempo levou (o pip baixa e instala as dependências) | |
| 1.3 Serviço | `systemctl status hamstation-hub` mostra "active (running)" e usuário `hamstation` | |
| 1.4 Regra do sudo | `sudo visudo -c` diz que está tudo certo | |

## 2. Início automático e quiosque

Reinicie: `sudo reboot`.

| Item | Esperado | Resultado |
| --- | --- | --- |
| 2.1 Sobe sozinho | Sem tocar em nada, o painel abre em tela cheia em até 1 minuto (anote o tempo) | |
| 2.2 Tela cheia | Sem barra do navegador, sem painel do sistema, sem aviso de "restaurar páginas" | |
| 2.3 Cursor | O cursor do mouse não aparece na tela | |
| 2.4 Layout | Tudo cabe em 1024×600, sem rolagem lateral; o menu abre e as páginas trocam pelo toque | |
| 2.5 Navegador reabre | Feche o Chromium (Alt+F4 com um teclado USB): ele abre de novo sozinho em poucos segundos | |
| 2.6 Tela não apaga | Sem tocar por 15 minutos, a tela não apaga sozinha pelo sistema (o descanso do Hub, se ligado, entra no tempo escolhido) | |
| 2.7 Brilho | Em Configurações, o brilho muda de verdade a luz da tela | |

## 3. Teclado na tela

| Item | Esperado | Resultado |
| --- | --- | --- |
| 3.1 Abre no toque | Toque num campo de texto (por exemplo, a busca de cidade na primeira configuração ou o usuário em Hotspot → Acesso): o teclado aparece embaixo | |
| 3.2 Campo à vista | O campo tocado fica visível acima do teclado | |
| 3.3 Digitação | Letras, ç, maiúsculas, números e símbolos entram no campo; ⌫ apaga | |
| 3.4 Senha | No campo de senha aparecem só os pontos; OK envia o formulário | |
| 3.5 Parada rápida | Com o teclado aberto, a barra inferior (com a parada rápida) continua visível | |
| 3.6 Fechar | O botão ▾ fecha o teclado e a tela volta ao tamanho normal | |
| 3.7 Toque duplo | Teclas tocadas rápido não dão zoom nem selecionam texto | |

## 4. Logs na memória e microSD

| Item | Esperado | Resultado |
| --- | --- | --- |
| 4.1 Log do Hub | `sudo ls -l /run/hamstation-hub/` mostra `hamstation.log`, e `findmnt -T /run/hamstation-hub` diz `tmpfs` | |
| 4.2 Journal | `journalctl --header \| grep -i "file path"` aponta para `/run/log/journal` (não `/var/log/journal`) | |
| 4.3 Dados no cartão | `sudo ls -l /var/lib/hamstation-hub/` mostra `hamstation.db`; depois de reiniciar, o cadastro da estação continua lá | |

## 5. Tela da estação e rede

| Item | Esperado | Resultado |
| --- | --- | --- |
| 5.1 Primeira configuração | Na tela de 7", o assistente aparece e deixa cadastrar a estação e o administrador | |
| 5.2 Só a estação | Por padrão, de outro computador da rede, `http://IP-do-Pi:8000` não abre (o Hub só atende o próprio Pi) | |
| 5.3 Abrindo à rede (opcional) | Troque `HAMSTATION_HOST=0.0.0.0` em `/etc/hamstation-hub/hamstation-hub.env` e rode `sudo systemctl restart hamstation-hub`: de outro computador o painel abre, mas ajustes e parada pedem login | |
| 5.4 Proxy (opcional) | Do próprio Pi: `curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'X-Parada-Rapida: 1' -H 'X-Forwarded-For: 1.2.3.4' http://127.0.0.1:8000/api/v1/hotspot/parar` responde 401 | |

## 6. Parada rápida dentro do serviço (com o MMDVMHost instalado)

| Item | Esperado | Resultado |
| --- | --- | --- |
| 6.1 Parar na tela | Com o MMDVMHost rodando, PARAR HOTSPOT na tela de 7" para o serviço sem pedir senha | |
| 6.2 Auditoria | A parada aparece em Hotspot → Auditoria | |

## 7. Remover

| Item | Esperado | Resultado |
| --- | --- | --- |
| 7.1 Remover | `sudo bash deploy/linux/instalar.sh --remover`: o serviço some; `/var/lib/hamstation-hub` e `/etc/hamstation-hub` ficam | |
| 7.2 Área de trabalho | Depois de reiniciar, a área de trabalho normal do Raspberry Pi OS volta (painel e ícones) | |
| 7.3 Reinstalar | Instalar de novo traz de volta o cadastro e os usuários de antes | |

Anote também: modelo da tela, versão do Raspberry Pi OS (`cat /etc/os-release`), versão do Chromium (`chromium --version`) e do Python (`python3 --version`).

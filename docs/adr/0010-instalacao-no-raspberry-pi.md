# ADR 0010: Instalação no Raspberry Pi, quiosque e teclado na tela

- **Situação:** Proposto
- **Data:** 22/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

Fase 7a do Prompt Mestre v1.5 (pendência R1 de `docs/PENDENCIAS.md`): o HamStation Hub precisa subir sozinho no Raspberry Pi 5, abrir em tela cheia na tela DSI de 7" (1024×600, só toque), poupar o microSD e deixar digitar sem teclado físico. Até aqui só havia o script de desenvolvimento `deploy/linux/hamstation.sh`, que roda o Hub de dentro da pasta do projeto.

A pendência S8 pede cuidado com um proxy na mesma máquina: as exceções da tela da estação (primeiro administrador, parada rápida sem login, ajustes com `X-Estacao` e primeira configuração; ADRs 0005, 0006 e 0008) valem para pedidos do loopback, e um proxy local faria todo acesso da rede chegar pelo 127.0.0.1.

O Raspberry Pi OS atual usa Wayland com o compositor labwc; o início automático da sessão fica em `~/.config/labwc/autostart`. O teclado do sistema (squeekboard) depende de configuração e não aparece de forma confiável no Chromium em modo quiosque.

## Decisão

1. **Instalador próprio** (`deploy/linux/instalar.sh`, com sudo):
   - usuário de sistema `hamstation`, sem login, no grupo `video` (brilho da tela);
   - programa em `/opt/hamstation-hub`, com ambiente virtual próprio e instalação normal (não editável) do pacote; a interface compilada vai para `/opt/hamstation-hub/frontend`;
   - dados em `/var/lib/hamstation-hub`; ajustes em `/etc/hamstation-hub/hamstation-hub.env` (0640, root e o serviço), mantidos numa reinstalação;
   - `--remover` tira serviço, programa e regras, e mantém dados e ajustes.
2. **Serviço systemd `hamstation-hub`**, ligado no boot. Proteções: `ProtectSystem=strict`, `ProtectHome`, `PrivateTmp` e outras. `NoNewPrivileges` e `RestrictSUIDSGID` ficam de fora de propósito, porque a parada rápida usa `sudo -n systemctl stop` (regra `99-hamstation-hotspot`, só para parar e iniciar o MMDVMHost). `ProtectKernelTunables` também fica de fora, por causa do brilho em `/sys/class/backlight`.
3. **Logs na memória.** O log do Hub vai para `/run/hamstation-hub` (tmpfs, `RuntimeDirectory`), com a rotação que já existia (1 MB e 3 arquivos). O journal do sistema passa a volátil (`journald.conf.d/hamstation-hub.conf`, até 32 MB). Os registros somem ao desligar. A auditoria continua no banco, no microSD, só de inserção (ADR 0009).
4. **Sem proxy, servido direto (S8).** O Hub atende direto no 127.0.0.1:8000; a abertura à rede local continua sendo escolha consciente do operador (`HAMSTATION_HOST=0.0.0.0`). Além disso, o código passa a recusar as exceções da tela da estação quando o pedido traz cabeçalho de proxy (`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, `X-Real-IP` ou `Via`): o pedido é tratado como vindo da rede, com login. Proxies comuns (nginx, Caddy, Apache) mandam pelo menos um desses cabeçalhos.
5. **Quiosque.** O instalador acrescenta um bloco marcado ao `~/.config/labwc/autostart` do usuário da sessão gráfica, que roda `/opt/hamstation-hub/bin/quiosque.sh` (pelo `lwrespawn`, que reabre o navegador se ele fechar). O script espera o serviço responder e abre o Chromium com `--kiosk` em `http://127.0.0.1:8000/?quiosque=1`. Com o `raspi-config`, liga o login automático na área de trabalho e desliga o apagamento da tela do sistema; o próprio Hub já tem descanso de tela.
6. **Teclado na tela dentro da interface.** No modo quiosque (`?quiosque=1`) ou numa tela só de toque, um teclado próprio aparece ao tocar num campo de texto: letras com ç, números e símbolos, maiúsculas, apagar, OK (envia o formulário) e fechar. As teclas não tiram o foco do campo. A interface encolhe pela altura do teclado, e a barra inferior, com a parada rápida, continua à vista. Em Configurações: automático, sempre ou nunca. No quiosque o cursor do mouse some.
7. **`?quiosque=1` só muda a aparência.** Nenhuma permissão depende dele; as exceções da tela da estação continuam decididas no servidor pelo endereço de origem e pela falta de cabeçalho de proxy.

## Consequências

- A instalação roda de verdade no CI (job "Instalação no Linux (systemd)"): sobe o serviço, confere logs em tmpfs e dados no disco, faz a parada rápida pelo sudo dentro do serviço com um MMDVMHost de mentira, confere a recusa pelo proxy, reinstala e remove. O modo simulado (`--raiz DIR --simular`) é testado no Pytest.
- No Pi, o que depende da tela, do labwc e do Chromium fica no roteiro `docs/hardware/roteiro-testes-fase7a.md`, a cargo do operador.
- Quem quiser um proxy com HTTPS na frente do Hub perde as exceções da tela da estação pela rede, o que é o comportamento seguro; na tela de 7" (direto no 127.0.0.1) elas continuam valendo.
- O journal volátil vale para o sistema inteiro: registros de outros serviços também somem ao desligar. Para voltar, basta apagar o arquivo do `journald.conf.d`.
- O primeiro boot (7b), o microSD, backup e atualização (7c) e a imagem pronta (7d) vêm em entregas próprias.

## Alternativas consideradas

- **Proxy reverso (nginx ou Caddy) na frente do Hub:** recusada por ora. Não traz nada para a tela local, acrescenta peças e é exatamente o risco do S8.
- **Teclado do sistema (squeekboard):** recusada. Precisa de configuração por versão do sistema, não aparece de forma confiável no Chromium e não dá para testar no CI.
- **Rodar o serviço como o usuário da sessão gráfica:** recusada. O serviço ficaria com acesso à casa do usuário e a tudo o que ele pode fazer; um usuário próprio limita o estrago de uma falha.
- **`overlayroot` (sistema de arquivos só de leitura):** fica para a 7c (microSD), junto com backup e atualização.

# ADR 0006: Proteção das rotas de ajuste, do cabeçalho Host e do WebSocket

- **Situação:** Aceito em 21/12/2026 (PR #30)
- **Data:** 21/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

O ADR 0005 colocou login, perfis e CSRF nas rotas do hotspot. As rotas que já existiam ficaram abertas: brilho da tela, preferências de alertas, APRS, redes e satélites, procurados do DX, alerta de teste e "marcar como lido". Com `HAMSTATION_HOST=0.0.0.0`, qualquer aparelho da rede de casa podia apagar a tela ou silenciar alertas.

Havia ainda dois caminhos pelo navegador:

- **DNS rebinding:** um site de fora faz o próprio nome apontar para 127.0.0.1 ou para o IP da estação e passa a ser "o mesmo site" para o navegador. O servidor não conferia o cabeçalho Host.
- **WebSocket de outro site:** o navegador não aplica a política de mesma origem ao WebSocket. Qualquer página aberta podia assinar o `/ws` e receber o tempo real da estação (estado do hotspot, alertas, localização pelo grid).

Pendências S1 a S4 de `docs/PENDENCIAS.md`.

## Decisão

1. **Rotas de ajuste** usam a dependência `ajuste_da_estacao`:
   - na tela da própria estação (loopback), valem sem login, desde que o pedido traga o cabeçalho `X-Estacao: 1`, como a parada rápida do ADR 0005. Um site de fora não consegue mandar esse cabeçalho, porque o servidor não libera CORS;
   - pela rede, exigem o perfil operador, a rede local (`HAMSTATION_REDE_LOCAL`) e o código CSRF da sessão.
   A recusa vem antes da validação do corpo do pedido. As leituras (GET) continuam livres.
2. **Cabeçalho Host:** um middleware recusa HTTP (400) e WebSocket (código 1008) com nome desconhecido. São aceitos qualquer endereço IP, `localhost`, o nome desta máquina (com e sem `.local`) e os nomes de `HAMSTATION_HOSTS_PERMITIDOS`. Um IP no Host não serve para DNS rebinding, que depende do nome do atacante.
3. **Origem do WebSocket:** com o cabeçalho `Origin`, a conexão só é aceita se ele for igual ao `Host` (a página veio da própria estação). Sem `Origin`, não é um navegador, e a conexão é aceita, como as leituras da API.

## Consequências

- Quem abre o painel pela rede precisa entrar como operador para mudar qualquer ajuste; visitante só vê.
- A tela de 7" continua funcionando sem senha, o que importa enquanto não houver teclado na tela (Fase 7, R1 em `docs/PENDENCIAS.md`).
- Acesso por um nome próprio (proxy reverso, DNS da casa) precisa de `HAMSTATION_HOSTS_PERMITIDOS`.
- O `Origin` só barra navegadores. Um programa na rede local continua lendo o `/ws` e os GET, como antes; isso é aceito porque são os mesmos dados públicos do painel.
- Testes automáticos em `tests/backend/test_seguranca_rede.py`.

## Alternativas consideradas

- **Login para tudo, inclusive na tela da estação:** descartado por ora; sem teclado na tela de 7", o operador ficaria sem ajustar o brilho.
- **`TrustedHostMiddleware` do Starlette:** não aceita "qualquer IP" sem listar cada endereço, e o IP do Pi muda com o DHCP.
- **Exigir sessão também no `/ws`:** fica para quando o painel tiver dados que não são públicos; hoje as mesmas informações já saem pelas rotas GET.

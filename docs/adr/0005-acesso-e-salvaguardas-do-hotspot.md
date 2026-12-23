# ADR 0005: Acesso, auditoria e salvaguardas do TX do hotspot

- **Situação:** Aceito em 21/12/2026 (entregas 6b a 6d, PR #29). A tabela de faixas (itens 6 e 7) passou a ser a canalização da Anatel no [ADR 0007](0007-canalizacao-anatel-e-regras-de-repetidora.md).
- **Data:** 21/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

A seção 16 do Prompt Mestre pede, para a única transmissão do sistema (o hotspot MMDVM): TX desligado até a configuração, verificação de faixas pela licença, confirmação explícita, parada rápida, comandos só da rede local, perfis de acesso, auditoria que não pode ser desligada e nenhum TX automático. A estação é um Raspberry Pi com tela de toque de 7", sem teclado na maior parte do tempo, e também é aberta pelo navegador de outros computadores da casa.

## Decisão

1. **Usuários e senhas no SQLite**, com hash `scrypt` da biblioteca padrão do Python (n = 2¹⁵, r = 8, p = 1, sal aleatório). Sem dependência nova. Senha mínima de 10 caracteres.
2. **Sessão por cookie** `HttpOnly`, `SameSite=Strict`, guardada no banco só como hash do token. Expira com 2 horas sem uso ou 12 horas no total. Todo pedido que muda algo leva o cabeçalho `X-CSRF-Token` da sessão.
3. **Rede local** pelo endereço da conexão (`request.client.host`). O cabeçalho `X-Forwarded-For` é ignorado, para que ninguém finja estar na rede local. As redes aceitas ficam em `HAMSTATION_REDE_LOCAL`. Cinco senhas erradas de um mesmo endereço bloqueiam o login dele por 15 minutos.
4. **Primeiro administrador só na própria estação** (loopback). Sem administrador, ninguém pela rede consegue se promover.
5. **Perfis:** visitante (vê os painéis), operador (vê também a auditoria) e administrador (configura e libera o TX e cuida dos usuários).
6. **Liberação do TX em duas etapas.** `preparar` confere indicativo, classe, frequências contra a tabela de faixas validada e o termo de responsabilidade, e devolve o que vai mudar com um código de uso único válido por 2 minutos. `confirmar` aplica (a tela pede para segurar o botão). A liberação perde o valor quando a integração muda de versão, quando a configuração vem de um backup e quando a tabela de faixas muda ou perde a validação.
7. **Tabela de faixas versionada** dentro do pacote (`dados/faixas-hotspot.json`), substituível por um arquivo na pasta de dados. É uma tabela de partida: o administrador precisa marcar que a conferiu com a regulamentação da Anatel antes de qualquer liberação, e a data da conferência aparece no painel.
8. **Parada rápida sem login na tela da estação.** Parar só reduz o risco, então quem está diante da estação pode parar sem senha. A exceção vale só para pedidos do próprio Pi (loopback) com o cabeçalho `X-Parada-Rapida: 1`, que um site de fora não consegue enviar. Pela rede, a parada exige login e CSRF. Toda parada, feita ou recusada, vai para a auditoria e gera um alerta.
9. **Controle do MMDVMHost pelo systemd**, com `sudo -n` e uma regra (`deploy/linux/99-hamstation-hotspot.sudoers`) que autoriza só parar `mmdvmhost.service` e `mmdvmhost.timer` e iniciar `mmdvmhost.service`. O temporizador é parado antes, para o vigia do Pi-Star não religar o hotspot. Iniciar exige administrador, TX liberado e confirmação; nunca acontece sozinho.
10. **Auditoria só de acréscimo**, na tabela que já tem gatilhos contra alteração e exclusão (Fase 1). Grava data em UTC, usuário, origem, ação, resultado, motivo e detalhes. Campos com nome de senha, token ou CSRF são retirados antes de gravar.
11. **Alerta de segurança** (categoria `tx`, que não pode ser silenciada) quando o MMDVMHost está rodando com o TX bloqueado no HamStation Hub, por exemplo porque o Pi-Star o iniciou.

## Consequências

- Tudo o que a seção 16.5 manda testar tem teste automático com o adaptador simulado do MMDVM (`tests/backend/test_hotspot.py`) e um teste de ponta a ponta das telas (`frontend/e2e/hotspot.spec.ts`).
- O HamStation Hub ainda não grava a configuração do MMDVMHost: a liberação diz o que o operador autorizou e o painel avisa quando o MMDVMHost roda fora disso. Escrever no arquivo do MMDVMHost fica para depois, com novo ADR.
- O teclado na tela de 7" (para digitar a senha sem teclado físico) fica para a Fase 7, instalação no Raspberry Pi (R1 em `docs/PENDENCIAS.md`), junto com o modo quiosque.
- A tabela de faixas precisa ser conferida com o Ato da Anatel em vigor; o ambiente de desenvolvimento ainda não consegue abrir o site da Anatel.

## Alternativas consideradas

- **bcrypt ou argon2:** descartados por ora para não acrescentar dependência compilada no Pi; o scrypt da biblioteca padrão atende à seção 16.2.
- **Token no localStorage em vez de cookie:** descartado; o cookie `HttpOnly` não fica ao alcance de scripts da página.
- **Parada rápida sempre com login:** descartada; na emergência, quem está na frente da estação não deve depender de senha.
- **Rodar o HamStation Hub como root para controlar o systemd:** descartado; a regra do sudo limita o poder a três comandos.

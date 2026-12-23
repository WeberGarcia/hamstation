# HamStation Hub

Plataforma livre e integrada de monitoramento e comunicação digital para radioamadores.

> **Status:** Fases 1 a 6 concluídas: painel e modo estação, propagação, DX Monitor, meteorologia, satélites, redes digitais (BrandMeister), APRS e hotspot MMDVM. O TX do hotspot só pode ser liberado depois de conferir a tabela de faixas com a Anatel e testar com a placa real. Em andamento a Fase 7 (Raspberry Pi e versão 1.0): a instalação com modo quiosque (7a) está pronta para o teste no Pi; faltam o primeiro boot, o microSD e a imagem pronta; o módulo Repetidoras fica para a Fase 8, depois da 1.0. O roteiro das fases está no [Prompt Mestre](docs/prompt-mestre.md), seção 22. As pendências estão em [docs/PENDENCIAS.md](docs/PENDENCIAS.md).

O pacote Python se chama `hamstation`, e as variáveis de ambiente começam com `HAMSTATION_`.

## Visão geral

O HamStation Hub reúne, em uma única interface web, recursos para a estação de radioamador:

- Propagação e dados solares/geomagnéticos
- DX Cluster e Reverse Beacon Network (PSK Reporter planejado)
- Hotspot MMDVM (DMR, YSF, P25, NXDN e D-Star), com controle do TX e parada rápida
- Redes digitais: últimos ouvidos da BrandMeister (outras redes planejadas)
- Satélites de radioamador
- APRS (somente leitura)
- Meteorologia
- Alertas e notificações

Plataforma de desenvolvimento: computador (Windows). Plataforma final: Raspberry Pi.

## Telas

Telas em 1024×600, o tamanho da tela de 7" da estação, capturadas em 23/12/2026. As de propagação e satélites mostram dados reais. As que trazem a faixa **DEMONSTRAÇÃO** usam dados simulados e indicativos fictícios, para não expor nenhum radioamador. A estação PY2TESTE, em Salvador, é só um exemplo.

<table>
  <tr>
    <td width="50%"><img src="docs/telas/menu.png" alt="Menu principal com os módulos" width="100%"><br><sub>Menu principal</sub></td>
    <td width="50%"><img src="docs/telas/painel.png" alt="Painel da estação em modo demonstração" width="100%"><br><sub>Painel da estação (demonstração)</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/telas/propagacao.png" alt="Índices solares e escalas do NOAA" width="100%"><br><sub>Propagação: índices e escalas do NOAA</sub></td>
    <td width="50%"><img src="docs/telas/historico.png" alt="Gráficos de 24 horas de Kp, raios X, vento solar e SFI" width="100%"><br><sub>Histórico de 24 horas</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/telas/bandas.png" alt="Condição das bandas de HF de dia e à noite" width="100%"><br><sub>Condição das bandas e absorção em HF</sub></td>
    <td width="50%"><img src="docs/telas/mapa.png" alt="Mapa com dia, noite, linha cinza e balizas" width="100%"><br><sub>Linha cinza e balizas NCDXF/IARU</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/telas/satelites.png" alt="Próximas passagens de satélites com frequências" width="100%"><br><sub>Satélites: passagens e frequências</sub></td>
    <td width="50%"><img src="docs/telas/satelites-mapa.png" alt="Mapa com a trajetória dos satélites" width="100%"><br><sub>Satélites no mapa</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/telas/dx-monitor.png" alt="Lista de spots do DX Cluster em modo demonstração" width="100%"><br><sub>DX Monitor (demonstração)</sub></td>
    <td width="50%"><img src="docs/telas/hotspot.png" alt="Painel do hotspot MMDVM duplex em modo demonstração" width="100%"><br><sub>Hotspot MMDVM duplex (demonstração)</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/telas/hotspot-transmissao.png" alt="Transmissão do hotspot bloqueada em modo demonstração" width="100%"><br><sub>TX do hotspot começa bloqueado (demonstração)</sub></td>
    <td width="50%"><img src="docs/telas/redes-digitais.png" alt="Últimos ouvidos da BrandMeister em modo demonstração" width="100%"><br><sub>Redes digitais (demonstração)</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/telas/aprs-mapa.png" alt="Mapa de estações APRS em modo demonstração" width="100%"><br><sub>APRS, só recepção (demonstração)</sub></td>
    <td width="50%"><img src="docs/telas/meteorologia.png" alt="Tempo local, previsão e avisos em modo demonstração" width="100%"><br><sub>Meteorologia e proteção da estação (demonstração)</sub></td>
  </tr>
</table>

## Tecnologias

- **Backend:** Python 3.11 ou superior, FastAPI, WebSocket, SQLite com SQLAlchemy e Alembic, Pytest.
- **Frontend:** Svelte 5 com Vite e TypeScript, compilado para arquivos estáticos servidos pelo backend.
- **Hotspot:** MMDVMHost e gateways, como processos separados. O controle CAT de transceptor ficou fora do escopo (ADR 0002).

As decisões de arquitetura estão em [docs/adr](docs/adr).

## Instalação rápida (Windows)

Pré-requisitos: [Python 3.11 ou superior](https://www.python.org/downloads/) (com o "py launcher"), [Node.js LTS](https://nodejs.org) e [Git](https://git-scm.com). O Node.js só é usado para compilar a interface; o Raspberry Pi recebe a interface já compilada.

No PowerShell, dentro da pasta do projeto:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\windows\hamstation.ps1 -AbrirNavegador
```

Na primeira vez o script cria o ambiente Python (`.venv`), instala tudo, compila a interface, cria o `.env` e inicia o servidor. O painel abre em http://127.0.0.1:8000 e a documentação da API fica em http://127.0.0.1:8000/docs. Para parar, use Ctrl+C.

O `-ExecutionPolicy Bypass` vale só para essa execução e não altera nenhuma configuração do Windows.

| Comando | O que faz |
| --- | --- |
| `... hamstation.ps1 -Acao preparar` | instala ou atualiza dependências e compila a interface (rode depois de cada `git pull`) |
| `... hamstation.ps1 -Acao testar` | roda o lint e todos os testes |
| `... hamstation.ps1 -Acao iniciar` | só inicia o servidor |
| `... hamstation.ps1` | prepara e inicia |

### Primeira configuração

Uma instalação nova não vem com o cadastro de ninguém. Na primeira vez que o painel abre **na tela da própria estação**, o assistente pede o operador, o indicativo e a classe, a cidade (com busca que preenche estado, fuso e grid locator), o DMR ID (opcional) e o administrador. Pela rede, a página só explica que a configuração é feita na estação. Depois, o administrador edita o cadastro em Configurações ([ADR 0008](docs/adr/0008-primeira-configuracao.md)).

## Raspberry Pi OS / Linux

```bash
bash deploy/linux/hamstation.sh            # prepara e inicia
bash deploy/linux/hamstation.sh preparar   # só prepara
bash deploy/linux/hamstation.sh testar     # lint e testes
bash deploy/linux/hamstation.sh iniciar    # só inicia
```

Pré-requisitos: `sudo apt install python3 python3-venv git`. Se o Node.js 22.12 ou superior não estiver instalado, o script usa a interface já compilada em `frontend/dist` (compile no PC e copie a pasta).

### Instalação definitiva no Raspberry Pi

Para a estação ligar sozinha com o painel em tela cheia na tela de 7" ([ADR 0010](docs/adr/0010-instalacao-no-raspberry-pi.md)), com o usuário da área de trabalho:

```bash
sudo apt install -y git python3-venv chromium curl
sudo bash deploy/linux/instalar.sh             # instala ou atualiza
sudo bash deploy/linux/instalar.sh --remover   # remove (dados e ajustes ficam)
```

O instalador cria o serviço `hamstation-hub` (usuário próprio `hamstation`, dados em `/var/lib/hamstation-hub`, ajustes em `/etc/hamstation-hub/hamstation-hub.env`), põe os logs na memória para poupar o microSD, instala as regras do brilho e da parada rápida (abaixo) e configura o quiosque: depois de `sudo reboot`, o painel abre sozinho, sem cursor e com teclado na tela. Use `--sem-quiosque` para não abrir na tela. O Hub fica servido direto, sem proxy na frente: um proxy na mesma máquina faria a rede inteira parecer a tela da estação, e por isso o Hub recusa as exceções da tela quando o pedido chega por um. O roteiro de testes no Pi está em [docs/hardware/roteiro-testes-fase7a.md](docs/hardware/roteiro-testes-fase7a.md).

As duas regras abaixo são para quem roda pelo `hamstation.sh`; o instalador já cuida delas.

**Brilho da tela de 7":** para a estação ajustar a luz de fundo da tela DSI sem rodar como root, instale uma vez a regra do udev:

```bash
sudo cp deploy/linux/99-hamstation-brilho.rules /etc/udev/rules.d/
sudo usermod -aG video "$USER"
sudo reboot
```

Sem a regra (ou no PC), a interface escurece a imagem por software.

**Hotspot MMDVM (parada rápida e iniciar):** o painel para e inicia só o MMDVMHost, pelo `sudo`, com uma regra que não autoriza mais nada. Instale uma vez, trocando `hamstation` pelo usuário que roda o HamStation Hub:

```bash
sudo install -m 0440 deploy/linux/99-hamstation-hotspot.sudoers /etc/sudoers.d/
sudo visudo -c
```

O TX do hotspot começa **bloqueado**. Com o administrador criado na primeira configuração, confira a tabela de canais e libere o TX em Hotspot → Transmissão, escolhendo um canal do plano da Anatel: IVG no simplex, repetidora no duplex (Ato 926/2024; [ADR 0007](docs/adr/0007-canalizacao-anatel-e-regras-de-repetidora.md)). No duplex, o painel confere as regras de repetidora do Ato 3448/2026 no arquivo do MMDVMHost. O roteiro para testar com a placa está em [docs/hardware/roteiro-testes-fase6.md](docs/hardware/roteiro-testes-fase6.md).

**Painel pela rede:** com `HAMSTATION_HOST=0.0.0.0`, outros computadores da casa veem o painel, mas só mudam ajustes (brilho, preferências, alertas) depois de entrar com um usuário operador. Na tela da própria estação, os ajustes continuam sem senha. Se abrir o painel por um nome próprio (e não pelo IP ou por `raspberrypi.local`), acrescente esse nome em `HAMSTATION_HOSTS_PERMITIDOS` (ADR 0006).

## Desenvolvimento

- Interface com recarga automática: com o servidor rodando, execute `npm run dev` dentro de `frontend`; o painel fica em http://localhost:5173. O Vite repassa a API e o `/ws` ao backend, e as proteções do ADR 0006 continuam valendo (conferido em 22/12/2026). Para outro endereço do backend, use `HAMSTATION_BACKEND`.
- Configuração local: o `.env` (criado a partir do `.env.example`) nunca vai para o Git. O banco (`data/hamstation.db`) é criado e atualizado sozinho, a auditoria guarda cada registro por 365 dias (`HAMSTATION_AUDITORIA_DIAS`, ADR 0009), e o cadastro da estação fica em `data/estacao.json` (criado pelo assistente de primeira configuração; apague-o para ver o assistente de novo).
- Testes de ponta a ponta da interface (dentro de `frontend`, com o build pronto): `npx playwright install chromium` e depois `npx playwright test`, definindo `HAMSTATION_PYTHON` com o caminho do Python do `.venv`.

## Licença

Distribuído sob a licença GNU General Public License v3.0 ou posterior (GPL-3.0-or-later). Veja o arquivo [LICENSE](LICENSE). Créditos em [NOTICE](NOTICE) e componentes de terceiros em [THIRD_PARTY_LICENSES](THIRD_PARTY_LICENSES).

## Autoria

Colaboradores do HamStation Hub.

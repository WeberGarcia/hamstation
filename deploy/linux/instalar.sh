#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# HamStation Hub: instalação no Raspberry Pi OS (Fase 7a, R1; ADR 0010).
#
#   sudo bash deploy/linux/instalar.sh                 instala ou atualiza
#   sudo bash deploy/linux/instalar.sh --sem-quiosque  sem abrir na tela de 7"
#   sudo bash deploy/linux/instalar.sh --remover       remove (os dados ficam)
#
# O que faz:
#   * cria o usuário de sistema "hamstation" (sem login), no grupo "video" (brilho);
#   * instala o programa em /opt/hamstation-hub (ambiente virtual próprio);
#   * dados em /var/lib/hamstation-hub; ajustes em /etc/hamstation-hub;
#   * logs na memória (/run/hamstation-hub e journal volátil), para poupar o microSD;
#   * serviço systemd "hamstation-hub", que sobe sozinho com o Pi;
#   * regra do sudo só para a parada rápida do MMDVMHost, e regra udev do brilho;
#   * quiosque: o painel abre em tela cheia na sessão gráfica (labwc).
#
# Não mexe na configuração do MMDVMHost (ADR 0005) nem libera transmissão:
# o TX do hotspot continua bloqueado até o administrador liberar na tela.
#
# Opções:
#   --sem-quiosque           não configura a abertura automática na tela
#   --usuario-quiosque NOME  usuário da sessão gráfica (padrão: quem chamou o sudo)
#   --remover                remove serviço, programa e regras; mantém dados e ajustes
#   --raiz DIR --simular     só gera os arquivos dentro de DIR (testes do CI)
set -euo pipefail

FONTE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEPLOY="$FONTE/deploy/linux"
USUARIO="hamstation"
SERVICO="hamstation-hub"

QUIOSQUE=1
USUARIO_QUIOSQUE="${SUDO_USER:-}"
REMOVER=0
SIMULAR=0
RAIZ=""

etapa() { printf '\n\033[36m==> %s\033[0m\n' "$1"; }
aviso() { printf '\033[33mAviso: %s\033[0m\n' "$1" >&2; }
erro() { printf '\033[31mErro: %s\033[0m\n' "$1" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        --sem-quiosque) QUIOSQUE=0 ;;
        --usuario-quiosque) USUARIO_QUIOSQUE="${2:-}"; shift ;;
        --remover) REMOVER=1 ;;
        --raiz) RAIZ="${2:-}"; shift ;;
        --simular) SIMULAR=1 ;;
        -h|--help) sed -n '3,30p' "$0"; exit 0 ;;
        *) erro "opção desconhecida: $1 (veja --help)" ;;
    esac
    shift
done

if [ "$SIMULAR" = 1 ]; then
    [ -n "$RAIZ" ] || erro "--simular pede --raiz DIR"
    RAIZ="$(mkdir -p "$RAIZ" && cd "$RAIZ" && pwd)"
elif [ -n "$RAIZ" ]; then
    erro "--raiz só vale com --simular"
fi

OPT="$RAIZ/opt/hamstation-hub"
ETC="$RAIZ/etc/hamstation-hub"
DADOS="$RAIZ/var/lib/hamstation-hub"
UNIDADE="$RAIZ/etc/systemd/system/$SERVICO.service"
SUDOERS="$RAIZ/etc/sudoers.d/99-hamstation-hotspot"
UDEV="$RAIZ/etc/udev/rules.d/99-hamstation-brilho.rules"
JOURNAL="$RAIZ/etc/systemd/journald.conf.d/hamstation-hub.conf"

# Comandos que mudam o sistema: no modo simulado, só são mostrados.
sistema() {
    if [ "$SIMULAR" = 1 ]; then
        echo "[simulado] $*"
    else
        "$@"
    fi
}

versao_minima() {  # versao_minima "3.11.2" "3.11.0"
    [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]
}

casa_do_usuario() {
    getent passwd "$1" | cut -d: -f6
}

AUTOSTART_INICIO="# >>> HamStation Hub (quiosque) >>>"
AUTOSTART_FIM="# <<< HamStation Hub (quiosque) <<<"

tirar_bloco_quiosque() {  # tirar_bloco_quiosque ARQUIVO
    [ -f "$1" ] || return 0
    sed -i "/^$AUTOSTART_INICIO\$/,/^$AUTOSTART_FIM\$/d" "$1"
    # Um autostart vazio do usuário esconderia o do sistema (painel, área de trabalho).
    if ! grep -q '[^[:space:]]' "$1"; then rm -f "$1"; fi
}

remover() {
    etapa "Removendo o HamStation Hub (dados e ajustes ficam)"
    sistema systemctl disable --now "$SERVICO.service" || true
    rm -f "$UNIDADE" "$SUDOERS" "$UDEV" "$JOURNAL"
    rm -rf "$OPT"
    sistema systemctl daemon-reload || true
    if [ -n "$USUARIO_QUIOSQUE" ] && [ "$USUARIO_QUIOSQUE" != root ]; then
        local casa
        casa="$(casa_do_usuario "$USUARIO_QUIOSQUE" || true)"
        [ -n "$casa" ] && tirar_bloco_quiosque "$RAIZ$casa/.config/labwc/autostart"
    fi
    echo "Os dados continuam em ${DADOS#"$RAIZ"} e os ajustes em ${ETC#"$RAIZ"}."
    echo "Para apagar também: sudo rm -rf /var/lib/hamstation-hub /etc/hamstation-hub && sudo userdel $USUARIO"
}

verificar() {
    etapa "Verificando o sistema"
    [ "$(uname -s)" = Linux ] || erro "este instalador é para o Raspberry Pi OS (Linux)"
    if [ "$SIMULAR" = 0 ]; then
        [ "$(id -u)" = 0 ] || erro "rode com sudo: sudo bash deploy/linux/instalar.sh"
        command -v systemctl >/dev/null || erro "systemd não encontrado"
    fi
    command -v python3 >/dev/null || erro "instale o Python 3.11 ou superior (sudo apt install python3 python3-venv)"
    local vpy
    vpy="$(python3 -c 'import platform; print(platform.python_version())')"
    versao_minima "$vpy" "3.11.0" || erro "é preciso Python 3.11 ou superior; encontrado: $vpy"
    echo "Python: $vpy"
    if [ "$SIMULAR" = 0 ]; then
        python3 -c 'import venv, ensurepip' 2>/dev/null || erro "falta o venv (sudo apt install python3-venv)"
    fi

    if [ ! -f "$FONTE/frontend/dist/index.html" ]; then
        if command -v node >/dev/null && versao_minima "$(node --version | tr -d v)" "22.12.0"; then
            etapa "Compilando a interface (Node.js $(node --version))"
            (cd "$FONTE/frontend" && npm ci --no-audit --no-fund && npm run build)
        else
            erro "a interface não está compilada. No PC, rode 'npm run build' em frontend e copie a pasta frontend/dist para cá (ou instale o Node.js 22.12+)."
        fi
    fi

    if [ "$QUIOSQUE" = 1 ]; then
        [ -n "$USUARIO_QUIOSQUE" ] && [ "$USUARIO_QUIOSQUE" != root ] \
            || erro "não sei de quem é a sessão gráfica: use --usuario-quiosque NOME (ou --sem-quiosque)"
        getent passwd "$USUARIO_QUIOSQUE" >/dev/null || erro "usuário '$USUARIO_QUIOSQUE' não existe"
        if [ "$SIMULAR" = 0 ] && ! command -v chromium >/dev/null && ! command -v chromium-browser >/dev/null; then
            aviso "Chromium não encontrado; o quiosque fica configurado, mas só abre depois de: sudo apt install chromium"
        fi
    fi
}

criar_usuario() {
    etapa "Usuário de serviço '$USUARIO'"
    if getent passwd "$USUARIO" >/dev/null; then
        echo "Já existe."
    else
        sistema useradd --system --user-group --home-dir /var/lib/hamstation-hub \
            --no-create-home --shell /usr/sbin/nologin "$USUARIO"
    fi
    # Grupo "video": brilho da tela DSI (regra udev 99-hamstation-brilho.rules).
    if getent group video >/dev/null; then
        sistema usermod -aG video "$USUARIO"
    fi
}

instalar_programa() {
    etapa "Programa em ${OPT#"$RAIZ"}"
    mkdir -p "$OPT/bin"
    if [ "$SIMULAR" = 0 ]; then
        # Ambiente novo a cada instalação: nada de pacotes velhos misturados.
        # Ele é criado já no lugar final (os scripts do venv guardam o caminho);
        # o anterior fica guardado e volta se a instalação falhar.
        rm -rf "$OPT/venv.anterior"
        [ -d "$OPT/venv" ] && mv "$OPT/venv" "$OPT/venv.anterior"
        if python3 -m venv "$OPT/venv" \
            && "$OPT/venv/bin/python" -m pip install --quiet --upgrade pip \
            && "$OPT/venv/bin/python" -m pip install --quiet "$FONTE"; then
            # Instalação normal (não editável): o serviço não depende desta pasta.
            rm -rf "$OPT/venv.anterior"
        else
            rm -rf "$OPT/venv"
            [ -d "$OPT/venv.anterior" ] && mv "$OPT/venv.anterior" "$OPT/venv"
            erro "não foi possível instalar o programa (pip); a versão anterior foi mantida"
        fi
        [ -x "$OPT/venv/bin/hamstation" ] || erro "o comando hamstation não foi instalado"
    else
        echo "[simulado] python3 -m venv $OPT/venv && pip install $FONTE"
    fi
    rm -rf "$OPT/frontend"
    cp -r "$FONTE/frontend/dist" "$OPT/frontend"
    install -m 0755 "$DEPLOY/quiosque.sh" "$OPT/bin/quiosque.sh"
    sistema chown -R root:root "$OPT"
}

instalar_ajustes() {
    etapa "Ajustes em ${ETC#"$RAIZ"}"
    mkdir -p "$ETC" "$DADOS"
    local arquivo="$ETC/hamstation-hub.env"
    if [ -f "$arquivo" ]; then
        echo "Mantido o arquivo existente: ${arquivo#"$RAIZ"}"
    else
        cat > "$arquivo" <<'AJUSTES'
# HamStation Hub: ajustes do serviço (lido pelo systemd).
# Depois de mudar: sudo systemctl restart hamstation-hub
# Este arquivo pode guardar senhas de fontes de dados: só root e o serviço leem.
# Os caminhos de dados, logs e interface ficam fixos no serviço; não os repita aqui.

# Por padrão o painel só atende a própria estação (tela de 7").
# Para abrir à rede local, troque por 0.0.0.0 conscientemente (seção 21; ADR 0006).
HAMSTATION_HOST=127.0.0.1
HAMSTATION_PORT=8000
HAMSTATION_LOG_LEVEL=INFO
HAMSTATION_DEMO=false
AJUSTES
    fi
    chmod 0640 "$arquivo"
    sistema chown root:"$USUARIO" "$ETC" "$arquivo"
    chmod 0750 "$ETC"
    chmod 0750 "$DADOS"
    sistema chown "$USUARIO":"$USUARIO" "$DADOS"
}

instalar_regras() {
    etapa "Regras do sudo (parada rápida), do brilho e do journal"
    mkdir -p "$(dirname "$SUDOERS")" "$(dirname "$UDEV")" "$(dirname "$JOURNAL")"
    # A regra é conferida antes de entrar no lugar: um sudoers quebrado trava o sudo.
    local tmp
    tmp="$(mktemp)"
    cp "$DEPLOY/99-hamstation-hotspot.sudoers" "$tmp"
    if command -v visudo >/dev/null; then
        visudo -cqf "$tmp" || { rm -f "$tmp"; erro "a regra do sudo não passou no visudo"; }
    elif [ "$SIMULAR" = 0 ]; then
        rm -f "$tmp"
        erro "visudo não encontrado (sudo apt install sudo)"
    fi
    install -m 0440 "$tmp" "$SUDOERS"
    rm -f "$tmp"
    install -m 0644 "$DEPLOY/99-hamstation-brilho.rules" "$UDEV"
    install -m 0644 "$DEPLOY/journald-hamstation-hub.conf" "$JOURNAL"
    sistema udevadm control --reload-rules
    sistema udevadm trigger --subsystem-match=backlight
    sistema systemctl restart systemd-journald
}

instalar_servico() {
    etapa "Serviço systemd '$SERVICO'"
    mkdir -p "$(dirname "$UNIDADE")"
    install -m 0644 "$DEPLOY/hamstation-hub.service" "$UNIDADE"
    sistema systemctl daemon-reload
    sistema systemctl enable "$SERVICO.service"
    sistema systemctl restart "$SERVICO.service"
}

instalar_quiosque() {
    [ "$QUIOSQUE" = 1 ] || return 0
    etapa "Quiosque na tela de 7\" (sessão de '$USUARIO_QUIOSQUE')"
    local casa autostart grupo
    casa="$(casa_do_usuario "$USUARIO_QUIOSQUE")"
    autostart="$RAIZ$casa/.config/labwc/autostart"
    mkdir -p "$(dirname "$autostart")"
    tirar_bloco_quiosque "$autostart"
    # lwrespawn (Raspberry Pi OS) reabre o navegador se ele fechar.
    local reabrir=""
    if [ -x /usr/bin/lwrespawn ]; then reabrir="/usr/bin/lwrespawn "; fi
    {
        echo "$AUTOSTART_INICIO"
        echo "${reabrir}/opt/hamstation-hub/bin/quiosque.sh &"
        echo "$AUTOSTART_FIM"
    } >> "$autostart"
    grupo="$(id -gn "$USUARIO_QUIOSQUE" 2>/dev/null || echo "$USUARIO_QUIOSQUE")"
    sistema chown -R "$USUARIO_QUIOSQUE":"$grupo" "$RAIZ$casa/.config/labwc"
    if command -v raspi-config >/dev/null; then
        # Entrar direto na área de trabalho e não apagar a tela: o próprio painel
        # tem descanso de tela, e a parada rápida precisa estar sempre à vista.
        sistema raspi-config nonint do_boot_behaviour B4
        sistema raspi-config nonint do_blanking 1
    else
        aviso "raspi-config não encontrado: ligue o login automático na área de trabalho à mão"
    fi
}

conferir() {
    [ "$SIMULAR" = 0 ] || return 0
    etapa "Conferindo o serviço"
    local porta
    porta="$(sed -n 's/^HAMSTATION_PORT=\([0-9]\{1,5\}\)$/\1/p' "$ETC/hamstation-hub.env" | tail -n1)"
    porta="${porta:-8000}"
    for _ in $(seq 1 60); do
        if python3 - "$porta" <<'PY' 2>/dev/null
import sys, urllib.request
urllib.request.urlopen(f"http://127.0.0.1:{sys.argv[1]}/api/v1/health", timeout=2)
PY
        then
            printf '\n\033[32mPronto. O HamStation Hub responde em http://127.0.0.1:%s\033[0m\n' "$porta"
            [ "$QUIOSQUE" = 1 ] && echo "Reinicie o Pi (sudo reboot) para o painel abrir na tela de 7\"."
            echo "O TX do hotspot continua bloqueado até o administrador liberar."
            return 0
        fi
        sleep 1
    done
    systemctl --no-pager status "$SERVICO.service" || true
    erro "o serviço não respondeu em 60 s; veja: journalctl -u $SERVICO"
}

if [ "$REMOVER" = 1 ]; then
    remover
    exit 0
fi

verificar
criar_usuario
instalar_programa
instalar_ajustes
instalar_regras
instalar_servico
instalar_quiosque
conferir

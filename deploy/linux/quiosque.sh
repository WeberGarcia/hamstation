#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# HamStation Hub: abre o painel em tela cheia na tela de 7" (Fase 7a, R1).
# Chamado pelo início automático da sessão gráfica (labwc). Espera o serviço
# responder e abre o Chromium em modo quiosque. O "?quiosque=1" liga o teclado
# na tela e esconde o cursor; não muda nenhuma permissão.
set -u

PORTA="${HAMSTATION_PORT:-8000}"
if [ -r /etc/hamstation-hub/hamstation-hub.env ]; then
    p="$(sed -n 's/^HAMSTATION_PORT=\([0-9]\{1,5\}\)$/\1/p' /etc/hamstation-hub/hamstation-hub.env | tail -n1)"
    [ -n "$p" ] && PORTA="$p"
fi
URL="http://127.0.0.1:${PORTA}/?quiosque=1"

# Até 2 minutos para o serviço subir (o primeiro início cria o banco).
for _ in $(seq 1 120); do
    if command -v curl >/dev/null && curl -fsS -o /dev/null "http://127.0.0.1:${PORTA}/api/v1/health"; then
        break
    fi
    sleep 1
done

NAVEGADOR="$(command -v chromium || command -v chromium-browser || true)"
if [ -z "$NAVEGADOR" ]; then
    echo "HamStation Hub: Chromium não encontrado (sudo apt install chromium)" >&2
    exit 1
fi

exec "$NAVEGADOR" "$URL" \
    --kiosk \
    --noerrdialogs \
    --disable-infobars \
    --no-first-run \
    --disable-session-crashed-bubble \
    --disable-features=Translate \
    --password-store=basic \
    --overscroll-history-navigation=0 \
    --disable-pinch \
    --check-for-update-interval=31536000

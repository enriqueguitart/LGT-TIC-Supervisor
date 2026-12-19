#!/usr/bin/env bash
#
# LagaliaTIC - Instal·lació offline i activació d'una release.
# Ús: deploy-release.sh <versió> [--activate]

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
REMOTE="root@192.168.10.120"
BASE="/opt/lagaliatic"
VERSION="${1:-}"
OPTION="${2:-}"

if [[ $# -lt 1 || $# -gt 2 ||
      ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-rc\.[0-9]+)?$ ||
      ( -n "$OPTION" && "$OPTION" != "--activate" ) ]]; then
    echo "Ús: $0 <versió> [--activate]"
    exit 1
fi

PACKAGE="lagaliatic-${VERSION}.tar.gz"

if [[ "$OPTION" != "--activate" ]]; then
    echo "=== VERIFICACIÓ LOCAL ==="
    (
        cd "$ROOT/releases"
        sha256sum -c "$PACKAGE.sha256"
    )

    echo "=== TRANSFERÈNCIA ==="
    scp "$ROOT/releases/$PACKAGE" "$ROOT/releases/$PACKAGE.sha256" \
        "$REMOTE:$BASE/packages/"
fi

ssh "$REMOTE" bash -s -- "$VERSION" "$OPTION" <<'REMOTE_SCRIPT'
set -euo pipefail

VERSION="$1"
OPTION="${2:-}"

BASE="/opt/lagaliatic"
# Reutilitzem l'intèrpret existent, sense modificar LagaliaNET.
PYTHON="/opt/lagalianet/python/cpython-3.14-linux-x86_64-gnu/bin/python3.14"
RELEASE="$BASE/releases/$VERSION"
PACKAGE="lagaliatic-${VERSION}.tar.gz"
SUPERVISOR="lgt-tic-supervisor"
SERVICE="$SUPERVISOR.service"
CONFIG="/etc/lagaliatic/supervisor"
VENV="$RELEASE/supervisor/.venv"

cd "$BASE"

validate_release() {
    echo "=== VALIDACIÓ DEL PAQUET INSTAL·LAT ==="
    uv pip check --python "$VENV/bin/python"
    test -x "$VENV/bin/lgt-tic-supervisor"
    runuser -u "$SUPERVISOR" -- env -u PYTHONPATH "$VENV/bin/python" -c \
        'from importlib.metadata import version; import lgt_tic_supervisor.main; print("LGT-TIC-Supervisor:", version("lgt-tic-supervisor"))'
}

validate_config() {
    echo "=== VALIDACIÓ DE LA CONFIGURACIÓ EXTERNA ==="
    runuser -u "$SUPERVISOR" -- env -u PYTHONPATH \
        LGT_TIC_SUPERVISOR_ENV_FILE="$CONFIG/credentials.env" \
        LGT_TIC_SUPERVISOR_CONFIG_DIR="$CONFIG/conf" \
        MQTT_HOST=192.168.10.20 MQTT_PORT=1883 \
        MQTT_TOPIC_BASE=lagaliatic/dev/supervisio \
        MQTT_CLIENT_ID=lgt-tic-supervisor-dev MQTT_DISCOVERY_ENABLED=false \
        "$VENV/bin/python" - <<'PY'
import os
from lgt_tic_supervisor.configuration.environment import carregar_entorn
from lgt_tic_supervisor.configuration.paths import obtenir_directori_config
from lgt_tic_supervisor.configuration.connections import obtenir_mqtt_publicacio
from lgt_tic_supervisor.configuration.mqtt import (
    validar_broker_discovery, obtenir_topic_base, obtenir_client_id,
    discovery_habilitat,
)
from lgt_tic_supervisor.core.services import obtenir_serveis
from lgt_tic_supervisor.main import carregar_configuracions

env_file = carregar_entorn()
if not env_file.is_file() or not os.access(env_file, os.R_OK):
    raise SystemExit("ERROR: Fitxer d'entorn no accessible")
config = obtenir_mqtt_publicacio()
validar_broker_discovery(config.host, config.port)
obtenir_topic_base()
obtenir_client_id()
if discovery_habilitat():
    raise SystemExit("ERROR: Discovery ha d'estar desactivat")
serveis = obtenir_serveis()
configuracions = carregar_configuracions(
    serveis, obtenir_directori_config() / "serveis"
)
if len(configuracions) != len(serveis):
    raise SystemExit("ERROR: Configuració incompleta")
print(f"Configuracions vàlides: {len(configuracions)}/{len(serveis)}")
print(f"Broker de publicació: {config.host}:{config.port}")
PY
}

if [[ "$(readlink current || true)" == "releases/$VERSION" ]]; then
    echo "La release $VERSION ja està activa"
    exit 0
fi

if [[ "$OPTION" != "--activate" ]]; then
    echo "=== VERIFICACIÓ REMOTA ==="
    (
        cd "$BASE/packages"
        sha256sum -c "$PACKAGE.sha256"
    )

    if [[ -d "$RELEASE" ]]; then
        echo "La release $VERSION ja està instal·lada"
        validate_release
        exit 0
    fi

    echo "=== INSTAL·LACIÓ OFFLINE ==="
    mkdir "$RELEASE"
    trap 'rm -rf -- "$RELEASE"' EXIT

    tar -xzf "$BASE/packages/$PACKAGE" -C "$RELEASE"
    wheel=("$RELEASE"/wheels/lgt_tic_supervisor-*.whl)
    if [[ ${#wheel[@]} -ne 1 || ! -f "${wheel[0]}" ]]; then
        echo "ERROR: Wheel del Supervisor incorrecte"
        exit 1
    fi

    uv venv --offline --python "$PYTHON" "$VENV"
    uv pip install --offline --no-index --find-links "$RELEASE/wheels" \
        --python "$VENV/bin/python" --require-hashes \
        -r "$RELEASE/requirements/supervisor.txt"
    uv pip install --offline --no-index --no-deps \
        --python "$VENV/bin/python" "${wheel[0]}"

    validate_release
    trap - EXIT
    echo "Instal·lació CORRECTA: $VERSION"
    echo "La release activa no s'ha modificat"
    exit 0
fi

if [[ ! -d "$RELEASE" ]]; then
    echo "ERROR: La release $VERSION no està instal·lada"
    exit 1
fi

validate_release
validate_config
systemctl cat "$SERVICE" >/dev/null

OLD=""
if [[ -L current ]]; then
    OLD="$(readlink current)"
    if [[ ! "$OLD" =~ ^releases/[0-9]+\.[0-9]+\.[0-9]+(-rc\.[0-9]+)?$ ||
          ! -d "$BASE/$OLD" ]]; then
        echo "ERROR: Release activa incorrecta"
        exit 1
    fi
elif [[ -e current ]]; then
    echo "ERROR: current no és un enllaç simbòlic"
    exit 1
fi

if [[ -e previous && ! -L previous ]]; then
    echo "ERROR: previous no és un enllaç simbòlic"
    exit 1
fi

echo "=== ACTIVACIÓ ==="
echo "Anterior: ${OLD:-cap (primera instal·lació)}"
echo "Nova: releases/$VERSION"

systemctl stop "$SERVICE"
ln -sfn "releases/$VERSION" current

if systemctl start "$SERVICE" &&
   sleep 5 &&
   systemctl is-active --quiet "$SERVICE"; then
    if [[ -n "$OLD" ]]; then
        ln -sfn "$OLD" previous
    fi
    echo "Activació CORRECTA: $VERSION"
else
    echo "ERROR: Activació fallida"
    systemctl stop "$SERVICE"
    if [[ -n "$OLD" ]]; then
        ln -sfn "$OLD" current
        systemctl start "$SERVICE"
        echo "Release anterior recuperada: $OLD"
    else
        rm current
        echo "Primera activació cancel·lada; servei aturat"
    fi
    exit 1
fi

echo "=== SERVEI ==="
systemctl is-active "$SERVICE"
REMOTE_SCRIPT

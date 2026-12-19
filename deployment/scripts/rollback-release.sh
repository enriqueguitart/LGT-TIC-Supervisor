#!/usr/bin/env bash
#
# LagaliaTIC - Recuperació de la release anterior

set -euo pipefail

SCRIPTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMOTE="root@192.168.10.120"

PREVIOUS="$(ssh "$REMOTE" 'readlink /opt/lagaliatic/previous || true')"
if [[ ! "$PREVIOUS" =~ ^releases/[0-9]+\.[0-9]+\.[0-9]+(-rc\.[0-9]+)?$ ]]; then
    echo "ERROR: No hi ha una release anterior vàlida"
    exit 1
fi

VERSION="${PREVIOUS#releases/}"
echo "=== ROLLBACK A $VERSION ==="
exec "$SCRIPTS/deploy-release.sh" "$VERSION" --activate

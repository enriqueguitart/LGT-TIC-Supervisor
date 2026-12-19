#!/usr/bin/env bash
#
# LagaliaTIC - Construcció d'una release instal·lable offline.
# Ús: build-release.sh <versió>

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
VERSION="${1:-}"
PYTHON="3.14.10"
RELEASES="$ROOT/releases"

if [[ $# -ne 1 || ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-rc\.[0-9]+)?$ ]]; then
    echo "Ús: $0 <versió>"
    exit 1
fi

PACKAGE="lagaliatic-${VERSION}.tar.gz"
mkdir -p "$RELEASES"

if [[ -e "$RELEASES/$PACKAGE" || -e "$RELEASES/$PACKAGE.sha256" ]]; then
    echo "ERROR: La release $VERSION ja existeix"
    exit 1
fi

echo "=== VALIDACIÓ DEL REPOSITORI ==="
if [[ -n "$(git -C "$ROOT" status --porcelain)" ]]; then
    echo "ERROR: Repositori amb canvis pendents"
    exit 1
fi

BUILD="$(mktemp -d)"
trap 'rm -rf -- "$BUILD"' EXIT
mkdir -p "$BUILD/wheels" "$BUILD/requirements"

echo "=== CONSTRUCCIÓ DEL WHEEL ==="
(
    cd "$ROOT/software"
    uv lock --check
    uv build --wheel --python "$PYTHON" --out-dir "$BUILD/wheels"
    uv export --locked --no-dev --no-emit-project --format requirements-txt \
        > "$BUILD/requirements/supervisor.txt"
)

echo "=== WHEELS DE LES DEPENDÈNCIES ==="
# CPython 3.14, Linux amd64. Evitem wheels específics de Fedora o sdists.
uv tool run --python "$PYTHON" --from pip pip download \
    --only-binary=:all: \
    --platform manylinux_2_17_x86_64 \
    --platform manylinux2014_x86_64 \
    --platform manylinux_2_28_x86_64 \
    --platform manylinux_2_34_x86_64 \
    --platform manylinux_2_36_x86_64 \
    --implementation cp --python-version 3.14 --abi cp314 \
    --require-hashes \
    --dest "$BUILD/wheels" \
    -r "$BUILD/requirements/supervisor.txt"

wheel=("$BUILD"/wheels/lgt_tic_supervisor-*.whl)
if [[ ${#wheel[@]} -ne 1 || ! -f "${wheel[0]}" ]]; then
    echo "ERROR: Wheel del Supervisor incorrecte"
    exit 1
fi

echo "=== VALIDACIÓ OFFLINE DEL WHEEL ==="
uv venv --offline --python "$PYTHON" "$BUILD/validation"
uv pip install --offline --no-index --find-links "$BUILD/wheels" \
    --python "$BUILD/validation/bin/python" --require-hashes \
    -r "$BUILD/requirements/supervisor.txt"
uv pip install --offline --no-index --no-deps \
    --python "$BUILD/validation/bin/python" "${wheel[0]}"
uv pip check --python "$BUILD/validation/bin/python"
(
    cd "$BUILD"
    test -x validation/bin/lgt-tic-supervisor
    env -u PYTHONPATH validation/bin/python -c \
        'from importlib.metadata import version; import lgt_tic_supervisor.main; print("LGT-TIC-Supervisor:", version("lgt-tic-supervisor")); print(lgt_tic_supervisor.main.__file__)'
)

echo "=== GENERACIÓ DEL MANIFEST ==="
python3 - "$ROOT" "$BUILD" "$VERSION" "$PYTHON" "${wheel[0]}" <<'PY'
import hashlib
import subprocess
import sys
import zipfile

from datetime import datetime, timezone
from email.parser import BytesParser
from pathlib import Path

root, build = map(Path, sys.argv[1:3])
version, python_version = sys.argv[3:5]
wheel = Path(sys.argv[5])

with zipfile.ZipFile(wheel) as archive:
    metadata_file = next(
        item for item in archive.namelist()
        if item.endswith(".dist-info/METADATA")
    )
    metadata = BytesParser().parsebytes(archive.read(metadata_file))

if metadata["Name"] != "lgt-tic-supervisor":
    raise SystemExit("ERROR: Nom del paquet incorrecte")

commit = subprocess.check_output(
    ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
).strip()

lines = [
    "project: LagaliaTIC",
    f'version: "{version}"',
    f'python: "{python_version}"',
    f'created_at: "{datetime.now(timezone.utc).isoformat()}"',
    "components:",
    "  lgt-tic-supervisor:",
    f'    version: "{metadata["Version"]}"',
    f'    commit: "{commit}"',
    f'    wheel: "wheels/{wheel.name}"',
    f'    sha256: "{hashlib.sha256(wheel.read_bytes()).hexdigest()}"',
]
(build / "manifest.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
PY

echo "=== EMPAQUETAMENT ==="
tar -czf "$BUILD/$PACKAGE" -C "$BUILD" manifest.yaml wheels requirements
(
    cd "$BUILD"
    sha256sum "$PACKAGE" > "$PACKAGE.sha256"
    sha256sum -c "$PACKAGE.sha256"
)
mv "$BUILD/$PACKAGE" "$BUILD/$PACKAGE.sha256" "$RELEASES/"

echo "=== RELEASE GENERADA ==="
ls -lh "$RELEASES/$PACKAGE" "$RELEASES/$PACKAGE.sha256"
echo "Construcció CORRECTA: $VERSION"

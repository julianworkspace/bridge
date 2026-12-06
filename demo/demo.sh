#!/usr/bin/env bash
set -euo pipefail
ROOT="$(mktemp -d)"
trap 'rm -rf "$ROOT"' EXIT
mkdir -p "$ROOT/source" "$ROOT/destination"
printf 'hello\n' > "$ROOT/source/hello.txt"
printf 'world\n' > "$ROOT/source/world.txt"
printf 'third file\n' > "$ROOT/source/third.txt"
transferbridge pack "$ROOT/source" --note 'Demo transfer' -o "$ROOT/capsule.zip"
transferbridge receive --secret demo-secret --dest "$ROOT/destination" --port 8765 &
SERVER=$!
trap 'kill "$SERVER" 2>/dev/null || true; rm -rf "$ROOT"' EXIT
sleep 1
transferbridge send --to http://127.0.0.1:8765 --secret demo-secret "$ROOT/capsule.zip"
python3 - <<'PY' "$ROOT/capsule.zip"
from pathlib import Path
import sys
import zipfile
source = Path(sys.argv[1])
tampered = source.with_name('tampered.zip')
with zipfile.ZipFile(source) as old, zipfile.ZipFile(tampered, 'w') as new:
    for info in old.infolist():
        data = old.read(info.filename)
        if info.filename == 'files/hello.txt':
            data = b'jello\n'
        new.writestr(info, data)
source.write_bytes(tampered.read_bytes())
tampered.unlink()
PY
printf '\nTamper test (expected failure):\n'
transferbridge send --to http://127.0.0.1:8765 --secret demo-secret "$ROOT/capsule.zip" || true
kill "$SERVER"

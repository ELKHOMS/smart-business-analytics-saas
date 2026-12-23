#!/usr/bin/env bash
# Build the static "browser demo" of Smart Business Analytics into browser-demo/dist.
# The React app is built with VITE_BROWSER_DEMO=1 and the real backend (backend/app),
# a synthetic demo database and a few pure-Python wheels are copied next to it.
# Pyodide itself loads from the jsDelivr CDN (set VITE_PYODIDE_URL to self-host it).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
out="$here/dist"

(cd "$repo/frontend" && VITE_BROWSER_DEMO=1 npx vite build --outDir "$out" --emptyOutDir)

mkdir -p "$out/py/wheels"
python3 "$here/build_db.py" "$out/py/saas.db"
(cd "$repo/backend" && rm -f "$out/py/app.zip" && zip -qr "$out/py/app.zip" app -x '*__pycache__*')
cp "$here/bridge.py" "$out/py/bridge.py"
pip download --quiet --no-deps --only-binary=:all: --python-version 3.14 --platform any \
  -r "$here/requirements-wheels.txt" -d "$out/py/wheels"
python3 - "$out/py" <<'PY'
import json, os, sys
d = sys.argv[1]
wheels = sorted(f for f in os.listdir(os.path.join(d, "wheels")) if f.endswith(".whl"))
json.dump({"wheels": wheels}, open(os.path.join(d, "manifest.json"), "w"), indent=1)
PY
# Cloudflare Pages: long cache for hashed assets, and a 404 fallback to the SPA.
cat > "$out/_headers" <<'H'
/assets/*
  Cache-Control: public, max-age=31536000, immutable
H
du -sh "$out"

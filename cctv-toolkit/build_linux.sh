#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt "pyinstaller>=6.0"

pyinstaller --noconfirm --clean cctv-toolkit.spec

echo
echo "Build complete: dist/CCTV-Toolkit"

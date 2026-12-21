#!/usr/bin/env bash
# Start PolarPrism on Linux from a clean checkout.
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
. .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -e .
exec python main.py "$@"

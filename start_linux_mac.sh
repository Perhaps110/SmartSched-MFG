#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "[SmartSched] Creating virtual environment..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

echo "[SmartSched] Installing the project and dependencies..."
python -m pip install --upgrade pip
python -m pip install -e .

echo "[SmartSched] Starting Streamlit..."
python -m streamlit run app.py

#!/bin/bash
set -e
cd -- "$(dirname -- "$0")"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"

if ! .venv/bin/python -c 'import sys' >/dev/null 2>&1; then
    python3 -m venv .venv
fi

if ! .venv/bin/python -c 'from PyQt5.QtWidgets import QApplication; from keyring.backends.macOS import Keyring' >/dev/null 2>&1; then
    echo 'Installing desktop pet dependencies...'
    .venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
fi

export PYTHONPATH="$PWD/src"
exec .venv/bin/python -m elyms_desktop_pet

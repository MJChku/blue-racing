#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -d .venv ]; then
    if [ ! -x .venv/bin/python ]; then
        echo 'The existing .venv cannot start. Restore its Python interpreter or rebuild the environment. Keep weights and .cache.' >&2
        exit 1
    fi
    python=.venv/bin/python
else
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Install Python 3.12 and follow the Mac setup in README.md." >&2
        exit 1
    fi
    python=python3
fi
exec "$python" -B race_launch.py

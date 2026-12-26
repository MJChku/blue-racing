#!/bin/zsh
set -eu
cd "${0:A:h}"
exec .venv/bin/python direct.py --interactive --size 7b --choose-size

#!/bin/zsh
set -eu
cd "${0:A:h}"
if curl -fsS http://127.0.0.1:8081/v1/models 2>/dev/null | grep -q loop-qwen35-2b; then
  open http://127.0.0.1:8081/
  exit 0
fi
( for i in {1..60}; do
    if curl -fsS http://127.0.0.1:8081/v1/models 2>/dev/null | grep -q loop-qwen35-2b; then
      open http://127.0.0.1:8081/
      exit 0
    fi
    sleep 1
  done ) &
exec .venv/bin/python -B race_server.py

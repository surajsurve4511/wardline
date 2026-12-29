#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
PY=python3
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; fi
if ! "$PY" -c 'import httpx,lxml,pydantic;assert pydantic.VERSION.startswith("2.")' 2>/dev/null; then
    if command -v uv >/dev/null; then
        uv venv .venv
        uv pip install --python .venv/bin/python -r requirements.txt
    else
        python3 -m venv .venv
        .venv/bin/python -m pip install -r requirements.txt
    fi
    PY=.venv/bin/python
fi
export OLLAMA_HOST=127.0.0.1:11434
if command -v ollama >/dev/null && ! ollama list >/dev/null 2>&1; then
    ollama serve >ollama.log 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    for _ in {1..10}; do
        if ollama list >/dev/null 2>&1; then break; fi
        sleep 1
    done
fi
"$PY" app.py

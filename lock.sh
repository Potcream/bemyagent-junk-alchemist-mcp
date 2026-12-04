#!/usr/bin/env bash
# Linux(python:3.12-slim, x86_64) 기준으로 mcp 의존성 휠을 받아 해시 고정 requirements.lock 을 만든다.
set -euo pipefail
OUT="$(cd "$(dirname "$0")" && pwd)/requirements.lock"
D="$(mktemp -d)"
python3 -m pip download -q "mcp==1.30.0" -d "$D" --only-binary=:all: \
  --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 \
  --platform manylinux_2_28_x86_64 --platform manylinux_2_34_x86_64 \
  --python-version 3.12 --implementation cp
{
  echo "# 자동 생성: lock.sh (mcp==1.30.0, Linux x86_64, CPython 3.12). pip install --require-hashes -r requirements.lock"
  for f in "$D"/*.whl; do
    b="$(basename "$f")"
    name="$(echo "$b" | cut -d- -f1 | tr '_' '-' | tr 'A-Z' 'a-z')"
    ver="$(echo "$b" | cut -d- -f2)"
    h="$(sha256sum "$f" | cut -d' ' -f1)"
    echo "${name}==${ver} --hash=sha256:${h}"
  done | sort
} > "$OUT"
ls "$D"
echo "wrote $OUT"

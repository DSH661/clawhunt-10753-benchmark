#!/usr/bin/env bash
# Harbor reference-solution entry point for #10753「星港行情走势数据看板」.
# Applies solution/reference-solution.patch (starter -> reference) to the task workspace.
# NOTE: not executed on the authoring host (no Docker/bash toolchain used there); syntax-checked with bash -n.
# Native verified alternative: copy solution/reference/ over the workspace (see task/docs/repro.md).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_ROOT="$(cd "$HERE/.." && pwd)"
TARGET="${TARGET:-/workspace}"
PATCH="$HERE/reference-solution.patch"

if [ ! -f "$PATCH" ]; then
  echo "missing patch: $PATCH" >&2
  exit 1
fi

cd "$TARGET"
if command -v git >/dev/null 2>&1; then
  git -c core.autocrlf=false apply --whitespace=nowarn --unsafe-paths "$PATCH" 2>/dev/null || git apply --whitespace=nowarn "$PATCH"
elif command -v patch >/dev/null 2>&1; then
  patch -p1 --batch < "$PATCH"
else
  echo "neither git nor patch available" >&2
  exit 1
fi

echo "星港行情走势数据看板 reference solution applied to $TARGET"
echo "Run: python -m http.server 8080  (then open http://127.0.0.1:8080/)"

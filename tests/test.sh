#!/usr/bin/env bash
# Harbor verification entry point for #10753「星港行情走势数据看板」.
# Runs the independent verifier (52 checks: V12/F14/Q20/S6) against the candidate workspace.
# Default target: /workspace (Harbor agent workspace). Exit code 0 = PASS (52/52), 1 = FAIL.
# NOTE: not executed on the authoring host (no Docker/bash toolchain used there); syntax-checked with bash -n.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_ROOT="$(cd "$HERE/.." && pwd)"
TARGET="${TARGET:-/workspace}"
OUT="${OUT:-/tmp/10753-verifier-report.json}"
EVIDENCE="${EVIDENCE:-/tmp/10753-evidence}"

export PYTHONUTF8=1
if [ -z "${CHROME_PATH:-}" ] && [ -x /usr/bin/chromium ]; then
  export CHROME_PATH=/usr/bin/chromium
fi

python -X utf8 "$PKG_ROOT/verifier/run_verifier.py" --target "$TARGET" --out "$OUT" --evidence "$EVIDENCE"
echo "verifier report: $OUT"

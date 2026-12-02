#!/usr/bin/env bash
set -euo pipefail

BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${OUT_DIR:-${HOME}/local_tools/stage/displacement_waves}"
FRAME="${FRAME:-1}"
RES="${RES:-2048}"
WARP="${WARP:-0.62}"
FREQ="${FREQ:-26}"

mkdir -p "$OUT_DIR"

exec "$BLENDER" -b --python "${ROOT}/export_displacement.py" -- \
  --render \
  --frame "$FRAME" \
  --res "$RES" \
  --warp "$WARP" \
  --freq "$FREQ" \
  --output "${OUT_DIR}/wave_disp_$(printf '%04d' "$FRAME").png" \
  --save-blend "${OUT_DIR}/wave_displacement.blend"

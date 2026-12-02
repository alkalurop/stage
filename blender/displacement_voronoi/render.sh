#!/usr/bin/env bash
# Export one Voronoi-style displacement still (PNG, linear B&W).
set -euo pipefail

BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
OUT_DIR="${OUT_DIR:-${HOME}/local_tools/stage/displacement_voronoi}"
FRAME="${FRAME:-1}"
RES="${RES:-2048}"

mkdir -p "$OUT_DIR"

exec "$BLENDER" -b --python "${ROOT}/export_displacement.py" -- \
  --render \
  --frame "$FRAME" \
  --res "$RES" \
  --output "${OUT_DIR}/voronoi_disp_$(printf '%04d' "$FRAME").png" \
  --save-blend "${OUT_DIR}/voronoi_displacement.blend"

#!/usr/bin/env bash
set -euo pipefail

SCENE_DIR="${1:-outputs/hitsz_main_building_colmap}"
OUTPUT_DIR="${2:-outputs/ns_hitsz_main_building}"

ns-train splatfacto \
  --data "${SCENE_DIR}" \
  --output-dir "${OUTPUT_DIR}"

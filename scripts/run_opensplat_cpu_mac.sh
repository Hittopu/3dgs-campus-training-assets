#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OPEN_SPLAT="${ROOT_DIR}/repos/OpenSplat/build_cpu/opensplat"
HC_ENV="/opt/anaconda3/envs/hc3dgs_mac"
TORCH_LIB="${HC_ENV}/lib/python3.11/site-packages/torch/lib"

if [[ $# -lt 1 ]]; then
  echo "Usage:"
  echo "  $0 SCENE_DIR [opensplat args...]"
  echo
  echo "Default args when omitted:"
  echo "  --cpu -n 2000 -o SCENE_DIR/opensplat_demo_cpu.splat"
  exit 1
fi

SCENE_DIR="$1"
shift

if [[ ! -x "${OPEN_SPLAT}" ]]; then
  echo "Missing OpenSplat CPU binary: ${OPEN_SPLAT}"
  echo "Build it first with docs/MAC_3DGS_DEMO_PIPELINE.md."
  exit 1
fi

export KMP_DUPLICATE_LIB_OK="${KMP_DUPLICATE_LIB_OK:-TRUE}"
export DYLD_LIBRARY_PATH="${TORCH_LIB}:${HC_ENV}/lib:${DYLD_LIBRARY_PATH:-}"

if [[ $# -eq 0 ]]; then
  exec "${OPEN_SPLAT}" "${SCENE_DIR}" --cpu -n 2000 -o "${SCENE_DIR%/}/opensplat_demo_cpu.splat"
else
  exec "${OPEN_SPLAT}" "${SCENE_DIR}" "$@"
fi

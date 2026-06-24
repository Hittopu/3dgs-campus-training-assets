#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [[ $# -lt 2 ]]; then
  cat <<'USAGE'
Usage:
  scripts/run_mac_3dgs_capture_pipeline.sh INPUT OUTPUT_SCENE [options]

INPUT can be a video file or an image directory.

Options:
  --fps N             Frame extraction fps for video input. Default: 2
  --max-width N       Max extracted image width/height box. Default: 1600
  --matcher NAME      auto, sequential, or exhaustive. Default: auto
  --camera-model M    COLMAP camera model. Default: SIMPLE_RADIAL
  --smoke-iters N     OpenSplat CPU smoke-test iterations. Default: 50
  --no-smoke          Only prepare/validate COLMAP scene.
  --copy-images       Copy image directory input instead of symlinking.

Examples:
  scripts/run_mac_3dgs_capture_pipeline.sh main_building.mp4 datasets/hitsz_self_capture/main_building_v1
  scripts/run_mac_3dgs_capture_pipeline.sh ./photos datasets/hitsz_self_capture/main_building_v1 --matcher exhaustive --copy-images
USAGE
  exit 1
fi

INPUT="$1"
OUTPUT_SCENE="$2"
shift 2

FPS="2"
MAX_WIDTH="1600"
MATCHER="auto"
CAMERA_MODEL="SIMPLE_RADIAL"
SMOKE_ITERS="50"
COPY_IMAGES="0"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --fps)
      FPS="$2"; shift 2 ;;
    --max-width)
      MAX_WIDTH="$2"; shift 2 ;;
    --matcher)
      MATCHER="$2"; shift 2 ;;
    --camera-model)
      CAMERA_MODEL="$2"; shift 2 ;;
    --smoke-iters)
      SMOKE_ITERS="$2"; shift 2 ;;
    --no-smoke)
      SMOKE_ITERS="0"; shift ;;
    --copy-images)
      COPY_IMAGES="1"; shift ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1 ;;
  esac
done

cd "${ROOT_DIR}"

PREPARE_ARGS=(
  "${INPUT}"
  "${OUTPUT_SCENE}"
  --fps "${FPS}"
  --max-width "${MAX_WIDTH}"
  --matcher "${MATCHER}"
  --camera-model "${CAMERA_MODEL}"
  --conda-env hc3dgs_mac
  --overwrite
)

if [[ "${COPY_IMAGES}" == "1" ]]; then
  PREPARE_ARGS+=(--copy-images)
fi

echo "[prepare] ${OUTPUT_SCENE}"
"${ROOT_DIR}/scripts/prepare_3dgs_scene.py" "${PREPARE_ARGS[@]}"

REPORT="${OUTPUT_SCENE%/}/scene_report.md"
if [[ -f "${REPORT}" ]]; then
  echo
  echo "[report]"
  sed -n '1,80p' "${REPORT}"
fi

if [[ "${SMOKE_ITERS}" != "0" ]]; then
  echo
  echo "[opensplat smoke] ${SMOKE_ITERS} iterations"
  "${ROOT_DIR}/scripts/run_opensplat_cpu_mac.sh" \
    "${OUTPUT_SCENE}" \
    --cpu \
    -n "${SMOKE_ITERS}" \
    -o "${OUTPUT_SCENE%/}/opensplat_smoke_cpu_${SMOKE_ITERS}iter.splat"
fi

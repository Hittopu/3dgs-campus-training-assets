# Mac 3DGS Demo Pipeline

This note records the local Mac pipeline for the HITsz main-building 3DGS demo.

## Project Choice

Use **OpenSplat** as the Mac baseline:

- Repository: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/repos/OpenSplat`
- Why: it accepts COLMAP projects, supports Apple Metal/MPS, and exports `.ply` / `.splat` files for common 3DGS viewers.
- Current local status:
  - COLMAP CPU works in conda env `hc3dgs_mac`.
  - OpenSplat CPU build works at `repos/OpenSplat/build_cpu/opensplat`.
  - OpenSplat MPS configure works, but MPS build needs full Xcode because the `metal` command is missing from CommandLineTools.

## Current Public-Video Candidates

Public HITsz images/videos are useful for slides, but current COLMAP evidence says they are not enough for a reliable 3DGS training scene.

| Candidate | Frames | Best registered images | Best sparse points | Verdict |
|---|---:|---:|---:|---|
| `candidate_01_spring_main_plaza_000_020` | 60 | 31 | 991 | not enough |
| `candidate_02_spring_gate_walk_260_310` | 150 | 5 | 10 | not enough |
| `candidate_03_flying_gate_main_200_245` | 135 | 14 | 1313 | not enough |
| `candidate_04_2019hsbcfsl_opening_dense` | 100 | 2 | 6 | not enough |

An additional coarse scan of six official videos is in:

- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/hit_sz_main_building_web_refs/video_scan_more`

Those videos contain useful slide frames, but no obvious continuous main-building capture segment. They are mostly interviews, activity clips, indoor architecture content, story shorts, or animation.

Detailed reports:

- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/hitsz_public_video_3dgs_candidates/candidate_01_spring_main_plaza_000_020/scene_report.md`
- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/hitsz_public_video_3dgs_candidates/candidate_02_spring_gate_walk_260_310/scene_report.md`
- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/hitsz_public_video_3dgs_candidates/candidate_03_flying_gate_main_200_245/scene_report.md`
- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/hitsz_public_video_3dgs_candidates/candidate_04_2019hsbcfsl_opening_dense/scene_report.md`

Curated PPT assets are in:

- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/hit_sz_main_building_public_asset_pack`
- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/hit_sz_main_building_public_asset_pack/hit_sz_public_asset_contact_sheet.jpg`

## Public Dataset Attempts

These are real public 3D reconstruction datasets checked as possible fallback training data.

| Dataset | Source | Size | Current result |
|---|---|---:|---|
| COLMAP South Building | `https://github.com/colmap/colmap/releases/download/3.11.1/south-building.zip` | 399MB | verified: 128 images, 128 registered cameras, 61,514 sparse points, OpenSplat CPU export works |
| T&T database package | `https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/datasets/input/tandt_db.zip` | 651MB | direct download probe was too slow locally |
| MipNeRF360 v2 | `http://storage.googleapis.com/gresearch/refraw360/360_v2.zip` | 11.6GB | too large for a lightweight Mac demo |

South Building is the verified real public fallback: it has 128 real building photos and matches our campus-building demo story. For the class demo, however, a self-shot HITsz video is still the cleanest route if the final demo must specifically show the HITsz main building.

Verified local files:

- Dataset: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/south-building`
- Downloaded zip: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/downloads/south-building.zip`
- Scene report: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/south-building/scene_report.md`
- Contact sheet: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/south-building/south_building_contact_sheet.jpg`
- OpenSplat smoke output: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/south-building/opensplat_south_building_smoke_5iter.splat`
- OpenSplat 100-iteration CPU output: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/south-building/opensplat_south_building_cpu_100iter.splat`
- Validation renders: `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/real_public_colmap/south-building/opensplat_val_100iter`

Re-run the verified short training/export:

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs

mkdir -p datasets/real_public_colmap/south-building/opensplat_val_100iter

./scripts/run_opensplat_cpu_mac.sh \
  datasets/real_public_colmap/south-building \
  --cpu \
  -n 100 \
  --val \
  --val-render datasets/real_public_colmap/south-building/opensplat_val_100iter \
  -o datasets/real_public_colmap/south-building/opensplat_south_building_cpu_100iter.splat
```

## Capture Target

For the actual demo, capture a continuous self-shot sequence around the main building.

Good target:

- 2-4 minute continuous video, 4K or 1080p, 30 fps.
- Extract 2 fps, giving roughly 240-480 frames.
- COLMAP should register at least 60 images and 5k points for a small demo; 120+ registered images and 10k+ points is the stronger target.
- Keep 70-85% overlap between nearby frames.
- Move slowly in a loop or arc, avoid sudden turns, zooming, and hard cuts.
- Keep the building large in the frame, but include enough textured ground/walls/signage for feature matching.
- Avoid large sky-only regions, glass reflections, crowds, moving cars, and fast exposure changes.

Photo alternative:

- 180-350 photos.
- Step every 0.5-1.5 meters.
- Shoot a wide loop plus a few closer passes for the entrance/signage.
- Keep exposure/focus stable when possible.

## Prepare COLMAP Scene

From a self-shot video:

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs
conda activate hc3dgs_mac

./scripts/prepare_3dgs_scene.py \
  /path/to/main_building_video.mp4 \
  datasets/hitsz_self_capture/main_building_v1 \
  --fps 2 \
  --max-width 1600 \
  --matcher sequential \
  --overwrite
```

From a photo folder:

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs
conda activate hc3dgs_mac

./scripts/prepare_3dgs_scene.py \
  /path/to/main_building_photos \
  datasets/hitsz_self_capture/main_building_v1 \
  --matcher exhaustive \
  --copy-images \
  --overwrite
```

The script writes `scene_report.md`. Use that report before training:

- `strong`: train it.
- `usable`: good enough for a small class demo.
- `weak`: may show holes/noise.
- `not enough`: reshoot or choose a more continuous segment.

## One-Command Capture Pipeline

For convenience, use the wrapper below. It accepts either a video file or an image directory, runs COLMAP preparation, writes `scene_report.md`, and then runs a short OpenSplat CPU smoke test by default.

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs

./scripts/run_mac_3dgs_capture_pipeline.sh \
  /path/to/main_building_video.mp4 \
  datasets/hitsz_self_capture/main_building_v1 \
  --fps 2 \
  --max-width 1600 \
  --matcher sequential \
  --smoke-iters 50
```

For a photo directory:

```bash
./scripts/run_mac_3dgs_capture_pipeline.sh \
  /path/to/main_building_photos \
  datasets/hitsz_self_capture/main_building_v1 \
  --matcher exhaustive \
  --copy-images \
  --smoke-iters 50
```

The wrapper was smoke-tested on the synthetic fallback images. It produced:

- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/synthetic_nerfstudio_campus_pipeline_smoke/scene_report.md`
- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/synthetic_nerfstudio_campus_pipeline_smoke/opensplat_smoke_cpu_5iter.splat`

That synthetic image-only COLMAP run is not a strong scene by itself: 23 registered images and 942 sparse points. Its purpose is to verify the local automation path, not to replace a real capture.

## Train With Current CPU Build

The CPU build is verified but slow. Use it for smoke tests or very short demos:

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs

./scripts/run_opensplat_cpu_mac.sh \
  datasets/hitsz_self_capture/main_building_v1 \
  --cpu \
  -n 2000 \
  -o datasets/hitsz_self_capture/main_building_v1/opensplat_demo_cpu.splat
```

Smoke test already passed on the weak public candidate:

```bash
./scripts/run_opensplat_cpu_mac.sh \
  datasets/hitsz_public_video_3dgs_candidates/candidate_01_spring_main_plaza_000_020 \
  --cpu \
  -n 1 \
  -o datasets/hitsz_public_video_3dgs_candidates/candidate_01_spring_main_plaza_000_020/opensplat_smoke_cpu_1iter.ply
```

The same CPU path has also been verified on the strong South Building fallback:

```bash
./scripts/run_opensplat_cpu_mac.sh \
  datasets/real_public_colmap/south-building \
  --cpu \
  -n 100 \
  --val \
  --val-render datasets/real_public_colmap/south-building/opensplat_val_100iter \
  -o datasets/real_public_colmap/south-building/opensplat_south_building_cpu_100iter.splat
```

This produced `opensplat_south_building_cpu_100iter.splat` and validation renders at steps 10 through 100. The final validation loss reported by OpenSplat for `P1180145.JPG` was `0.248527`.

## Verified Fallback Dataset

Because public HITsz footage is not continuous enough for a reliable reconstruction, there is now a controlled fallback nerfstudio-style dataset:

- `/Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/datasets/synthetic_nerfstudio_campus`
- 64 generated views at 512 x 288.
- 29160 initial colored points.
- Input overview: `synthetic_views_contact.jpg`.
- Verified OpenSplat output: `opensplat_synthetic_cpu_300iter.splat` at about 911KB.

This dataset is only for proving the local 3DGS training/export path. It should not be presented as a real HITsz reconstruction.

Regenerate it with:

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs
conda activate hc3dgs_mac

./scripts/generate_synthetic_nerfstudio_scene.py \
  datasets/synthetic_nerfstudio_campus \
  --num-views 64 \
  --width 512 \
  --height 288 \
  --overwrite
```

Train/export it with:

```bash
./scripts/run_opensplat_cpu_mac.sh \
  datasets/synthetic_nerfstudio_campus \
  --cpu \
  -n 300 \
  -o datasets/synthetic_nerfstudio_campus/opensplat_synthetic_cpu_300iter.splat
```

## Enable MPS Build Later

The MPS CMake configure step already succeeds, but build fails with:

```text
xcrun: error: unable to find utility "metal", not a developer tool or in PATH
```

Install full Xcode, then switch developer tools:

```bash
sudo xcode-select --switch /Applications/Xcode.app/Contents/Developer
```

Then rebuild:

```bash
cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs

cmake --build repos/OpenSplat/build -j $(sysctl -n hw.logicalcpu)
```

For runtime, use the same library environment as the CPU wrapper:

```bash
export KMP_DUPLICATE_LIB_OK=TRUE
export DYLD_LIBRARY_PATH=/opt/anaconda3/envs/hc3dgs_mac/lib/python3.11/site-packages/torch/lib:/opt/anaconda3/envs/hc3dgs_mac/lib:${DYLD_LIBRARY_PATH:-}
```

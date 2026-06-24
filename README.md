# Campus 3DGS Training Assets

This repository contains the image collections and helper scripts used for the
course demo "3D Gaussian Splatting from phone capture to browser asset".

## Contents

| Path | Content |
| --- | --- |
| `data/hitsz_main_building/images/` | 288 selected frames for HITSZ main building reconstruction |
| `data/rocket/images/` | 56 selected frames for the campus rocket reconstruction |
| `scripts/prepare_3dgs_scene.py` | Prepare images and run COLMAP SfM |
| `scripts/run_mac_3dgs_capture_pipeline.sh` | Convenience pipeline wrapper for macOS |
| `scripts/ply_to_splat.py` | Convert INRIA/Nerfstudio-style `.ply` Gaussian output to `.splat` |
| `docs/MAC_3DGS_DEMO_PIPELINE.md` | Detailed local notes from the demo pipeline |

The original phone videos, large COLMAP caches, model checkpoints, and rendered
intermediate outputs are intentionally not included.

## Quick Start

Create a scene directory from an image folder and run COLMAP:

```bash
python scripts/prepare_3dgs_scene.py \
  data/hitsz_main_building/images \
  outputs/hitsz_main_building_colmap \
  --input-type photos \
  --copy-mode copy \
  --matcher exhaustive
```

For the rocket frames:

```bash
python scripts/prepare_3dgs_scene.py \
  data/rocket/images \
  outputs/rocket_colmap \
  --input-type photos \
  --copy-mode copy \
  --matcher exhaustive
```

After COLMAP, train with your preferred 3DGS implementation, for example
Nerfstudio `splatfacto` or OpenSplat. A typical Nerfstudio command is:

```bash
ns-train splatfacto \
  --data outputs/hitsz_main_building_colmap \
  --output-dir outputs/ns_hitsz_main_building
```

Export to `.ply`, then convert to `.splat` when needed:

```bash
python scripts/ply_to_splat.py \
  path/to/point_cloud.ply \
  outputs/hitsz_main_building.splat \
  --nerfstudio-web
```

## Notes

- The HITSZ main building frames are a compact GitHub-friendly subset, not the
  largest internal training set.
- The rocket frames are a lightweight public demo subset.
- GitHub cannot preview `.splat` binary files directly, but a web viewer such as
  `mkkellogg/GaussianSplats3D` can load them.

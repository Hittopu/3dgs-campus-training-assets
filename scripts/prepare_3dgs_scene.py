#!/usr/bin/env python3
"""Prepare a COLMAP scene for OpenSplat/3DGS training on macOS.

The script accepts either a video file or a directory of images, creates a
COLMAP-style workspace, runs sparse reconstruction, and writes a short report
that says whether the scene is likely strong enough for a 3DGS demo.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"}


@dataclass
class ModelStats:
    path: Path
    registered_images: int | None
    points: int | None
    text: str


def run(cmd: list[str], *, cwd: Path | None = None, capture: bool = False) -> str:
    printable = " ".join(cmd)
    print(f"\n[run] {printable}", flush=True)
    if capture:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        if proc.stdout:
            print(proc.stdout, end="")
        if proc.returncode != 0:
            raise RuntimeError(f"command failed with exit code {proc.returncode}: {printable}")
        return proc.stdout
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=True)
    return ""


def colmap_cmd(args: argparse.Namespace, *parts: str) -> list[str]:
    if args.colmap_bin:
        return [args.colmap_bin, *parts]
    if args.conda_env:
        return ["conda", "run", "-n", args.conda_env, "colmap", *parts]
    return ["colmap", *parts]


def require_tool(name: str) -> None:
    if shutil.which(name) is None:
        raise SystemExit(f"Missing required tool: {name}")


def clean_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def extract_video_frames(src: Path, images_dir: Path, fps: float, max_width: int) -> None:
    require_tool("ffmpeg")
    clean_dir(images_dir)
    vf = f"fps={fps},scale={max_width}:{max_width}:force_original_aspect_ratio=decrease"
    run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "warning",
            "-y",
            "-i",
            str(src),
            "-vf",
            vf,
            "-q:v",
            "2",
            str(images_dir / "%05d.jpg"),
        ]
    )


def link_image_dir(src_dir: Path, images_dir: Path, copy_images: bool) -> None:
    clean_dir(images_dir)
    images = sorted(p for p in src_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not images:
        raise SystemExit(f"No images found in {src_dir}")
    for idx, src in enumerate(images, start=1):
        dst = images_dir / f"{idx:05d}{src.suffix.lower()}"
        if copy_images:
            shutil.copy2(src, dst)
        else:
            os.symlink(src.resolve(), dst)


def count_images(images_dir: Path) -> int:
    return sum(1 for p in images_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)


def run_colmap(args: argparse.Namespace, scene_dir: Path, images_dir: Path) -> None:
    database = scene_dir / "database.db"
    sparse_dir = scene_dir / "sparse"
    if database.exists():
        database.unlink()
    clean_dir(sparse_dir)

    run(
        colmap_cmd(
            args,
            "feature_extractor",
            "--database_path",
            str(database),
            "--image_path",
            str(images_dir),
            "--ImageReader.camera_model",
            args.camera_model,
            "--ImageReader.single_camera",
            "1" if args.single_camera else "0",
            "--SiftExtraction.use_gpu",
            "0",
        )
    )

    matcher = args.matcher
    if matcher == "auto":
        matcher = "sequential" if args.input.suffix.lower() in VIDEO_EXTS else "exhaustive"

    if matcher == "sequential":
        run(
            colmap_cmd(
                args,
                "sequential_matcher",
                "--database_path",
                str(database),
                "--SiftMatching.use_gpu",
                "0",
                "--SequentialMatching.overlap",
                str(args.sequential_overlap),
            )
        )
    else:
        run(
            colmap_cmd(
                args,
                "exhaustive_matcher",
                "--database_path",
                str(database),
                "--SiftMatching.use_gpu",
                "0",
            )
        )

    run(
        colmap_cmd(
            args,
            "mapper",
            "--database_path",
            str(database),
            "--image_path",
            str(images_dir),
            "--output_path",
            str(sparse_dir),
        )
    )


def parse_int(pattern: str, text: str) -> int | None:
    match = re.search(pattern, text)
    return int(match.group(1)) if match else None


def analyze_models(args: argparse.Namespace, scene_dir: Path) -> list[ModelStats]:
    sparse_dir = scene_dir / "sparse"
    model_dirs = sorted(p for p in sparse_dir.iterdir() if p.is_dir())
    stats: list[ModelStats] = []
    for model_dir in model_dirs:
        text = run(colmap_cmd(args, "model_analyzer", "--path", str(model_dir)), capture=True)
        stats.append(
            ModelStats(
                path=model_dir,
                registered_images=parse_int(r"Registered images:\s+(\d+)", text),
                points=parse_int(r"Points:\s+(\d+)", text),
                text=text,
            )
        )
    return stats


def quality_label(registered: int, points: int) -> str:
    if registered >= 120 and points >= 10000:
        return "strong: good candidate for a convincing 3DGS demo"
    if registered >= 60 and points >= 5000:
        return "usable: likely enough for a small 3DGS demo"
    if registered >= 30 and points >= 2000:
        return "weak: may train, but expect holes/noise"
    return "not enough: recapture or choose a more continuous sequence"


def write_report(args: argparse.Namespace, scene_dir: Path, image_count: int, stats: list[ModelStats]) -> None:
    report = scene_dir / "scene_report.md"
    best = max(
        stats,
        key=lambda s: ((s.registered_images or 0), (s.points or 0)),
        default=None,
    )
    lines = [
        "# 3DGS Scene Preparation Report",
        "",
        f"- Input: `{args.input}`",
        f"- Scene directory: `{scene_dir}`",
        f"- Extracted/linked images: `{image_count}`",
        f"- Matcher: `{args.matcher}`",
        f"- Camera model: `{args.camera_model}`",
        "",
        "## COLMAP Models",
        "",
        "| Model | Registered images | Points | Verdict |",
        "|---|---:|---:|---|",
    ]
    for stat in stats:
        registered = stat.registered_images or 0
        points = stat.points or 0
        verdict = quality_label(registered, points)
        lines.append(f"| `{stat.path.name}` | {registered} | {points} | {verdict} |")

    if best:
        registered = best.registered_images or 0
        points = best.points or 0
        lines.extend(
            [
                "",
                "## Best Model",
                "",
                f"- Path: `{best.path}`",
                f"- Registered images: `{registered}`",
                f"- Sparse points: `{points}`",
                f"- Verdict: **{quality_label(registered, points)}**",
                "",
                "## OpenSplat Command",
                "",
                "After OpenSplat is built, run:",
                "",
                "```bash",
                "cd /Users/zhuangzhuangjia/Documents/HC_for/HC_for_3dgs/repos/OpenSplat/build",
                f"./opensplat {scene_dir} -n 2000 -o {scene_dir / 'opensplat_demo.splat'}",
                "```",
            ]
        )
    else:
        lines.extend(["", "No COLMAP sparse model was created."])

    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n[report] {report}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Video file or image directory")
    parser.add_argument("output", type=Path, help="Output COLMAP scene directory")
    parser.add_argument("--fps", type=float, default=2.0, help="Frame extraction rate for video input")
    parser.add_argument("--max-width", type=int, default=1600, help="Max frame width/height box for extracted video frames")
    parser.add_argument("--matcher", choices=["auto", "sequential", "exhaustive"], default="auto")
    parser.add_argument("--sequential-overlap", type=int, default=10)
    parser.add_argument("--camera-model", default="SIMPLE_RADIAL")
    parser.add_argument("--single-camera", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--copy-images", action="store_true", help="Copy images instead of symlinking when input is a directory")
    parser.add_argument("--conda-env", default="hc3dgs_mac", help="Conda env containing COLMAP; use empty string to call colmap directly")
    parser.add_argument("--colmap-bin", default="", help="Explicit COLMAP binary path")
    parser.add_argument("--skip-colmap", action="store_true", help="Only prepare images and report existing sparse models")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing output images/sparse/database")
    args = parser.parse_args()
    args.input = args.input.expanduser().resolve()
    args.output = args.output.expanduser().resolve()
    if args.conda_env == "":
        args.conda_env = None
    if args.colmap_bin == "":
        args.colmap_bin = None
    return args


def main() -> int:
    args = parse_args()
    if not args.input.exists():
        raise SystemExit(f"Input does not exist: {args.input}")
    scene_dir = args.output
    images_dir = scene_dir / "images"
    scene_dir.mkdir(parents=True, exist_ok=True)

    if images_dir.exists() and any(images_dir.iterdir()) and not args.overwrite and not args.skip_colmap:
        raise SystemExit(f"{images_dir} already exists; pass --overwrite to replace it")

    if not args.skip_colmap:
        suffix = args.input.suffix.lower()
        if args.input.is_file() and suffix in VIDEO_EXTS:
            extract_video_frames(args.input, images_dir, args.fps, args.max_width)
        elif args.input.is_dir():
            if args.input == images_dir.resolve():
                raise SystemExit(
                    "Input image directory is the same as the output images directory; "
                    "choose a different output scene directory to avoid deleting source images."
                )
            link_image_dir(args.input, images_dir, args.copy_images)
        else:
            raise SystemExit("Input must be a video file or an image directory")

        image_count = count_images(images_dir)
        if image_count < 40:
            print(f"[warn] Only {image_count} frames/images. For 3DGS, aim for 120-400.")
        run_colmap(args, scene_dir, images_dir)
    else:
        image_count = count_images(images_dir) if images_dir.exists() else 0

    stats = analyze_models(args, scene_dir)
    write_report(args, scene_dir, image_count, stats)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"[error] command failed: {exc}", file=sys.stderr)
        raise SystemExit(exc.returncode)

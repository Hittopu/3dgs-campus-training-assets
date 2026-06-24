#!/usr/bin/env python3
"""Convert a 3D Gaussian PLY checkpoint/export to the common .splat format."""

from __future__ import annotations

import argparse
import struct
from pathlib import Path

import numpy as np


SH_C0 = 0.28209479177387814

PLY_DTYPES = {
    "char": "i1",
    "int8": "i1",
    "uchar": "u1",
    "uint8": "u1",
    "short": "<i2",
    "int16": "<i2",
    "ushort": "<u2",
    "uint16": "<u2",
    "int": "<i4",
    "int32": "<i4",
    "uint": "<u4",
    "uint32": "<u4",
    "float": "<f4",
    "float32": "<f4",
    "double": "<f8",
    "float64": "<f8",
}


def parse_header(path: Path):
    header = []
    with path.open("rb") as f:
        while True:
            line = f.readline()
            if not line:
                raise ValueError("Unexpected EOF while reading PLY header")
            header.append(line.decode("ascii").rstrip("\n"))
            if line.strip() == b"end_header":
                break
        offset = f.tell()

    fmt = None
    vertex_count = None
    in_vertex = False
    props: list[tuple[str, str]] = []
    for line in header:
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "format":
            fmt = parts[1]
        elif parts[:2] == ["element", "vertex"]:
            vertex_count = int(parts[2])
            in_vertex = True
        elif parts[0] == "element":
            in_vertex = False
        elif in_vertex and parts[0] == "property":
            if parts[1] == "list":
                raise ValueError("List properties in vertex elements are not supported")
            props.append((parts[2], parts[1]))

    if fmt is None or vertex_count is None:
        raise ValueError("PLY header is missing format or vertex count")
    if fmt not in {"binary_little_endian", "ascii"}:
        raise ValueError(f"Unsupported PLY format: {fmt}")
    return fmt, vertex_count, props, offset


def load_vertex(path: Path) -> np.ndarray:
    fmt, vertex_count, props, offset = parse_header(path)
    names = [name for name, _ in props]
    dtype = np.dtype([(name, PLY_DTYPES[typ]) for name, typ in props])
    with path.open("rb") as f:
        f.seek(offset)
        if fmt == "binary_little_endian":
            vertex = np.fromfile(f, dtype=dtype, count=vertex_count)
        else:
            data = np.loadtxt(f, dtype=np.float32, max_rows=vertex_count)
            vertex = np.empty(vertex_count, dtype=dtype)
            for i, name in enumerate(names):
                vertex[name] = data[:, i]
    return vertex


def require(vertex: np.ndarray, fields: list[str]) -> np.ndarray:
    missing = [name for name in fields if name not in vertex.dtype.names]
    if missing:
        raise ValueError(f"PLY is missing required fields: {', '.join(missing)}")
    return np.stack([vertex[name].astype(np.float32) for name in fields], axis=1)


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def quat_multiply(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aw, ax, ay, az = a.T
    bw, bx, by, bz = b.T
    return np.stack(
        [
            aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
        ],
        axis=1,
    )


def apply_nerfstudio_web_transform(xyz: np.ndarray, rot: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Map nerfstudio's z-up-ish export to common y-up web .splat viewers."""
    transformed_xyz = np.stack([xyz[:, 0], xyz[:, 2], -xyz[:, 1]], axis=1)
    q = np.array([np.sqrt(0.5), -np.sqrt(0.5), 0.0, 0.0], dtype=np.float32)
    transformed_rot = quat_multiply(np.broadcast_to(q, rot.shape), rot)
    return transformed_xyz, transformed_rot


def convert(
    input_ply: Path,
    output_splat: Path,
    sort: bool = True,
    nerfstudio_web: bool = False,
    max_scale: float | None = None,
    max_abs_coord: float | None = None,
) -> None:
    vertex = load_vertex(input_ply)
    xyz = require(vertex, ["x", "y", "z"])
    scale = np.exp(require(vertex, ["scale_0", "scale_1", "scale_2"]))
    f_dc = require(vertex, ["f_dc_0", "f_dc_1", "f_dc_2"])
    rot = require(vertex, ["rot_0", "rot_1", "rot_2", "rot_3"])
    opacity = vertex["opacity"].astype(np.float32) if "opacity" in vertex.dtype.names else np.ones(len(vertex), dtype=np.float32)

    if nerfstudio_web:
        xyz, rot = apply_nerfstudio_web_transform(xyz, rot)

    alpha = sigmoid(opacity)
    rgb = np.clip(0.5 + SH_C0 * f_dc, 0.0, 1.0)
    rgba = np.concatenate([rgb, alpha[:, None]], axis=1)
    rgba_u8 = np.clip(np.round(rgba * 255.0), 0, 255).astype(np.uint8)

    rot_norm = np.linalg.norm(rot, axis=1, keepdims=True)
    rot = rot / np.maximum(rot_norm, 1e-8)
    rot_u8 = np.clip(np.round(rot * 128.0 + 128.0), 0, 255).astype(np.uint8)

    keep = np.ones(len(vertex), dtype=bool)
    if max_scale is not None:
        keep &= np.max(scale, axis=1) <= max_scale
    if max_abs_coord is not None:
        keep &= np.max(np.abs(xyz), axis=1) <= max_abs_coord

    xyz = xyz[keep]
    scale = scale[keep]
    rgba_u8 = rgba_u8[keep]
    rot_u8 = rot_u8[keep]
    alpha = alpha[keep]

    order = np.arange(len(xyz))
    if sort:
        importance = alpha * np.prod(scale, axis=1)
        order = np.argsort(importance)[::-1]

    output_splat.parent.mkdir(parents=True, exist_ok=True)
    with output_splat.open("wb") as f:
        for i in order:
            f.write(struct.pack("<3f", *xyz[i]))
            f.write(struct.pack("<3f", *scale[i]))
            f.write(rgba_u8[i].tobytes())
            f.write(rot_u8[i].tobytes())

    expected = len(xyz) * 32
    actual = output_splat.stat().st_size
    if actual != expected:
        raise RuntimeError(f"Unexpected .splat size: {actual} bytes, expected {expected}")
    print(f"wrote {output_splat} ({len(xyz)} splats, {actual / (1024 * 1024):.2f} MiB)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_ply", type=Path)
    parser.add_argument("output_splat", type=Path)
    parser.add_argument("--no-sort", action="store_true")
    parser.add_argument("--nerfstudio-web", action="store_true", help="Convert nerfstudio export coordinates to y-up web viewer coordinates.")
    parser.add_argument("--max-scale", type=float, default=None, help="Drop splats whose largest scale exceeds this value.")
    parser.add_argument("--max-abs-coord", type=float, default=None, help="Drop splats with any transformed coordinate outside +/- this value.")
    args = parser.parse_args()
    convert(
        args.input_ply,
        args.output_splat,
        sort=not args.no_sort,
        nerfstudio_web=args.nerfstudio_web,
        max_scale=args.max_scale,
        max_abs_coord=args.max_abs_coord,
    )


if __name__ == "__main__":
    main()

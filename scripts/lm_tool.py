#!/usr/bin/env python
"""Landmarking CLI over leapsim.landmarking (SPEC 3c). Run with .venv/bin/python.

Coordinates everywhere: (x, y, z) in mm, x = column * voxel, y = row * voxel,
z = slice * voxel, indices in the ORIGINAL full-resolution stack.

Subcommands: overview, rotated, crop, mark, tomm, save, overlay.
Each prints the paths it wrote.
"""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path

import numpy as np

from leapsim import landmarking as lm
from leapsim.measure import load_landmarks, segment_lengths_m, voxel_size_mm

REPO = Path(__file__).resolve().parents[1]


def _points(args):
    pts = {l: getattr(args, l, None) for l in lm.LABELS}
    return {k: tuple(v) for k, v in pts.items() if v is not None}


def _load(args):
    """Whole scan downsampled, or a crop when --center is given."""
    t0 = time.time()
    if getattr(args, "center", None) is not None:
        size = args.size if len(args.size) == 3 else args.size[0]
        vol, origin, eff = lm.crop_subvolume(args.scan, args.center, size, args.voxel)
    else:
        vol, _, eff = lm.load_downsampled(args.scan, args.voxel)
        origin = (0.0, 0.0, 0.0)
    nz, ny, nx = vol.shape
    print(f"loaded {args.scan.name}: shape (z, y, x) = {vol.shape}, dtype {vol.dtype}, "
          f"{vol.nbytes / 1e6:.1f} MB, eff voxel {eff:.5f} mm, origin (x, y, z) = "
          f"({origin[0]:.3f}, {origin[1]:.3f}, {origin[2]:.3f}) mm, "
          f"extent x {nx * eff:.1f} y {ny * eff:.1f} z {nz * eff:.1f} mm, {time.time() - t0:.1f} s")
    return vol, origin, eff


def _render(args, kind):
    vol, origin, eff = _load(args)
    deg = getattr(args, "deg", 0) or 0
    axis = getattr(args, "axis", None)
    tag = args.tag or kind + (f"_rot{deg:g}{axis}" if deg else "")
    prefix = args.out_dir / f"{args.scan.name}_{tag}"
    air = args.air
    if air is None and getattr(args, "center", None) is not None:
        # a crop may contain no air at all, so take the air threshold from a
        # coarse read of the whole scan (every 8th slice and pixel)
        coarse, _, _ = lm.load_downsampled(args.scan, 8 * voxel_size_mm(args.scan))
        air = lm.air_threshold(coarse)
        del coarse
    paths = lm.render_mips(vol, eff, origin, prefix, rot_deg=deg, rot_axis=axis,
                           points=_points(args), title=f"{args.scan.name} {kind}",
                           threshold=args.threshold, mode=args.mode, invert=args.invert,
                           window=args.window, window_pct=args.window_pct, air=air)
    with open(f"{prefix}_view.json") as f:
        meta = json.load(f)
    pct = meta["body_percentiles_raw"]
    print(f"mode {args.mode}{' inverted' if args.invert else ''}; air threshold "
          f"{meta['air_threshold']:.0f} raw; intensity inside the body mask (raw grey units): "
          + (", ".join(f"p{k} {v:.0f}" for k, v in pct.items()) if pct else "empty mask"))
    print("display window (raw grey units): "
          + ", ".join(f"{n} {w[0]:.0f} to {w[1]:.0f}" for n, w in meta["window_raw"].items()))
    if meta["slice_pos_mm"]:
        print("slice positions (mm): " + ", ".join(f"{n} at {v:.3f}" for n, v in meta["slice_pos_mm"].items()))
    if deg:
        c = lm.volume_center_mm(vol, eff, origin)
        print(f"rotation: {deg:g} deg about {axis} through center "
              f"{c[0]:.4f} {c[1]:.4f} {c[2]:.4f} mm (use with 'tomm')")
    for p in paths:
        print(p)
    print(f"{prefix}_view.json")


def cmd_tomm(args):
    p = lm.rotated_to_mm(args.point, args.deg, args.axis, args.center)
    print(f"{p[0]:.4f} {p[1]:.4f} {p[2]:.4f}")


def cmd_save(args):
    pts = _points(args)
    missing = [l for l in lm.LABELS if l not in pts]
    if missing:
        sys.exit(f"refusing to save: missing point(s) {missing}; all four are required")
    meta = {
        "placed_by": "AI model from CT projections",
        "round": args.round,
        "side": args.side,
        "date": datetime.date.today().isoformat(),
        "scan": args.scan.name,
        "voxel_mm": voxel_size_mm(args.scan),
    }
    path = args.out_dir / f"{args.scan.name}_r{args.round}.mrk.json"
    if path.exists() and not args.overwrite:
        sys.exit(f"refusing to overwrite {path}; pass --overwrite")
    lm.write_mrk_json(path, pts, meta)
    L = segment_lengths_m(load_landmarks(path))
    print(path)
    print(f"L1 {L[0] * 1000:.2f} mm, L2 {L[1] * 1000:.2f} mm, L3 {L[2] * 1000:.2f} mm")


def cmd_overlay(args):
    name = args.scan.name
    r1 = args.r1 or args.landmarks_dir / f"{name}_r1.mrk.json"
    r2 = args.r2 or args.landmarks_dir / f"{name}_r2.mrk.json"
    p1 = load_landmarks(r1) if Path(r1).exists() else None
    p2 = load_landmarks(r2) if Path(r2).exists() else None
    if p1 is None and p2 is None:
        sys.exit(f"no landmark files found: {r1}, {r2}")
    out = args.out_dir / (f"{name}.png" if args.leg_margin is None else f"{name}_leg.png")
    print(lm.render_overlay(args.scan, p1, p2, out, target_voxel_mm=args.voxel,
                            threshold=args.threshold, leg_margin_mm=args.leg_margin,
                            mode=args.mode, window=args.window, invert=args.invert,
                            joint_box_mm=args.joint_box, joint_voxel_mm=args.joint_voxel))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, voxel_default=None, out_default=None):
        p.add_argument("scan", type=Path, help="scan folder, e.g. data/scans/MMUR_7019")
        p.add_argument("--out-dir", type=Path, required=out_default is None, default=out_default)
        p.add_argument("--voxel", type=float, required=voxel_default is None, default=voxel_default,
                       help="target effective voxel in mm")
        p.add_argument("--threshold", type=float, default=None, help="bone threshold override")
        p.add_argument("--tag", default=None, help="output filename tag (default: derived)")

    def modes(p):
        p.add_argument("--mode", choices=lm.MODES, default="mip",
                       help="mip: bone threshold + maximum intensity (default); raw-mip: maximum, "
                            "no threshold; minip: minimum inside the body mask (dark bone in "
                            "stained scans); mean: average; slice: central slice along each axis. "
                            "Slab thickness = the crop --size along the viewing axis")
        p.add_argument("--invert", action="store_true", help="flip the grey scale for display")
        p.add_argument("--window", type=float, nargs=2, metavar=("LOW", "HIGH"), default=None,
                       help="display window in RAW grey units (see the printed percentiles)")
        p.add_argument("--window-pct", action="store_true",
                       help="read --window LOW HIGH as percentiles (0-100) of the voxels inside "
                            "the body mask instead of raw units")
        p.add_argument("--air", type=float, default=None,
                       help="air/background threshold override for the body mask (raw units; "
                            "default: Otsu on the whole scan). Lower it when dark marrow that "
                            "touches the crop edge is being masked out in minip")

    def pts(p):
        for l in lm.LABELS:
            p.add_argument(f"--{l}", type=float, nargs=3, metavar=("X", "Y", "Z"), default=None,
                           help=f"{l} in mm, fixed convention")

    def rot(p, required=False):
        p.add_argument("--deg" if required else "--rot", dest="deg", type=float,
                       required=required, default=0.0, help="rotation in degrees")
        p.add_argument("--axis", choices="xyz", required=required, default="z" if not required else None)

    def crop(p, required):
        p.add_argument("--center", type=float, nargs=3, metavar=("X", "Y", "Z"), required=required)
        p.add_argument("--size", type=float, nargs="+", required=required, default=None,
                       help="box width in mm: one value or three (x y z)")

    p = sub.add_parser("overview", help="axis-aligned MIPs of the whole scan")
    common(p); modes(p)
    p.set_defaults(func=lambda a: _render(a, "overview"))

    p = sub.add_parser("rotated", help="MIPs of the whole scan rotated --deg about --axis")
    common(p); modes(p); rot(p, required=True)
    p.set_defaults(func=lambda a: _render(a, "rotated"))

    p = sub.add_parser("crop", help="MIPs of a finer sub-volume around --center")
    common(p); modes(p); crop(p, True); rot(p)
    p.set_defaults(func=lambda a: _render(a, "crop"))

    p = sub.add_parser("mark", help="re-render any view with candidate points drawn")
    common(p); modes(p); crop(p, False); rot(p); pts(p)
    p.set_defaults(func=lambda a: _render(a, "mark"))

    p = sub.add_parser("tomm", help="rotated-view position (x' y' z') -> fixed-convention mm")
    p.add_argument("--deg", type=float, required=True)
    p.add_argument("--axis", choices="xyz", required=True)
    p.add_argument("--center", type=float, nargs=3, required=True, help="rotation centre from the image title")
    p.add_argument("--point", type=float, nargs=3, required=True)
    p.set_defaults(func=cmd_tomm)

    p = sub.add_parser("save", help="write <scan>_r<round>.mrk.json (needs all four points)")
    p.add_argument("scan", type=Path)
    p.add_argument("--out-dir", type=Path, default=REPO / "data" / "landmarks")
    p.add_argument("--round", type=int, choices=(1, 2), required=True)
    p.add_argument("--side", default="unknown", help="left, right or unknown")
    p.add_argument("--overwrite", action="store_true")
    pts(p)
    p.set_defaults(func=cmd_save)

    p = sub.add_parser("overlay", help="review image with r1 and r2 points on the skeleton")
    common(p, voxel_default=0.3, out_default=REPO / "results" / "landmark_review")
    p.add_argument("--landmarks-dir", type=Path, default=REPO / "data" / "landmarks")
    p.add_argument("--r1", type=Path, default=None)
    p.add_argument("--r2", type=Path, default=None)
    p.add_argument("--leg-margin", type=float, default=None,
                   help="mm; draw only the box around the points plus this margin, to NAME_leg.png")
    p.add_argument("--mode", choices=lm.MODES, default="mip",
                   help="mip: bone-threshold skeleton (default); mean or slice for a stained scan")
    p.add_argument("--window", type=float, nargs=2, metavar=("LOW", "HIGH"), default=None,
                   help="display window in RAW grey units for every panel (default: automatic)")
    p.add_argument("--invert", action="store_true", help="flip the grey scale for display")
    p.add_argument("--joint-box", type=float, default=None,
                   help="mm; add one row per landmark of single slices through it, cube of this width")
    p.add_argument("--joint-voxel", type=float, default=None,
                   help="mm; voxel for the --joint-box slices (default: --voxel)")
    p.set_defaults(func=cmd_overlay)

    args = ap.parse_args(argv)
    if hasattr(args, "size") and args.center is not None and args.size is None:
        ap.error("--center needs --size")
    if getattr(args, "size", None) is not None and len(args.size) not in (1, 3):
        ap.error("--size takes one value or three")
    args.func(args)


if __name__ == "__main__":
    main()

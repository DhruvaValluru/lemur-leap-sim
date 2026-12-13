"""Landmarking tools for the CT stacks (SPEC sections 3b, 3c). M2.

This is the ONLY module in the package that reads TIFF slices, and it
only ever reads them downsampled (every Nth slice, every Nth pixel) or
cropped. Never load a full stack at full resolution.

COORDINATE CONVENTION (fixed for every tool and both rounds)
A point is (x, y, z) in mm with
    x = column index * voxel
    y = row index    * voxel
    z = slice index  * voxel
where the indices are in the ORIGINAL full-resolution stack, voxel is
voxel_size_mm(scan_dir), and the slice index is the 0-based position of
the slice in the list sorted by the number in the filename (so a stack
whose filenames start at 10000 still has its first slice at z = 0).

Volumes are numpy arrays indexed [slice, row, column] = [z, y, x].
origin_mm is the (x, y, z) mm position of vol[0, 0, 0].

Rotated views: the volume is rotated by rot_deg about rot_axis (right
handed, in x, y, z mm coordinates) through center_mm. A point p in the
fixed convention appears in the rotated views at
    p' = R (p - center) + center          (mm_to_rotated)
and the axes of rotated images are labelled x', y', z'. Use
rotated_to_mm to convert a position read from rotated views back.
"""
import json
import re
from pathlib import Path

import numpy as np
from scipy import ndimage

from leapsim.measure import voxel_size_mm

CONVENTION = "x=col*voxel, y=row*voxel, z=slice*voxel (mm, original full-res indices)"
LABELS = ("hip", "knee", "ankle", "mt4")
MAX_BYTES = 1.5e9
_NUM = re.compile(r"(\d+)\.tiff?$", re.IGNORECASE)
# view name -> (projection axis in the [z, y, x] array, horizontal axis, vertical axis)
VIEWS = {"xy": (0, "x", "y"), "xz": (1, "x", "z"), "yz": (2, "y", "z")}
_AX = {"x": 0, "y": 1, "z": 2}


# ---------------------------------------------------------------- reading
def list_slices(scan_dir):
    """TIFF slice paths under 'Media */' (or one subfolder deeper), sorted by
    the numeric slice index at the end of the filename. len() is the count."""
    scan_dir = Path(scan_dir)
    paths = []
    for media in sorted(scan_dir.glob("Media *")):
        if not media.is_dir():
            continue
        for pat in ("*.tif", "*.tiff", "*/*.tif", "*/*.tiff"):
            paths.extend(media.glob(pat))
    paths = [p for p in paths if not p.name.startswith(".")]
    if not paths:
        raise FileNotFoundError(f"no TIFF slices under {scan_dir}/Media */")
    keyed = []
    for p in paths:
        m = _NUM.search(p.name)
        if not m:
            raise ValueError(f"no slice number in filename {p}")
        keyed.append((int(m.group(1)), p.name, p))
    keyed.sort()
    nums = [k[0] for k in keyed]
    if len(set(nums)) != len(nums):
        raise ValueError(f"duplicate slice numbers under {scan_dir}")
    return [k[2] for k in keyed]


def _read(path):
    from PIL import Image

    with Image.open(path) as im:
        a = np.asarray(im)
    if a.ndim != 2:
        raise ValueError(f"{path}: expected a 2D greyscale slice, got shape {a.shape}")
    if a.dtype not in (np.uint8, np.uint16):
        a = np.clip(a, 0, 65535).astype(np.uint16)
    return a


def _check_size(n_slices, n_rows, n_cols, itemsize):
    nbytes = float(n_slices) * n_rows * n_cols * itemsize
    if nbytes > MAX_BYTES:
        raise MemoryError(
            f"refusing to load {n_slices}x{n_rows}x{n_cols} voxels "
            f"({nbytes / 1e9:.2f} GB > {MAX_BYTES / 1e9:.1f} GB); use a coarser voxel or a crop"
        )


def load_downsampled(scan_dir, target_voxel_mm):
    """Read every Nth slice and every Nth pixel.

    Returns (vol[z, y, x], step N, effective voxel in mm). vol[k, j, i] is the
    original voxel (slice k*N, row j*N, column i*N), so origin_mm = (0, 0, 0).
    """
    voxel = voxel_size_mm(scan_dir)
    step = max(1, int(round(target_voxel_mm / voxel)))
    paths = list_slices(scan_dir)[::step]
    first = _read(paths[0])[::step, ::step]
    _check_size(len(paths), first.shape[0], first.shape[1], first.dtype.itemsize)
    vol = np.empty((len(paths),) + first.shape, dtype=first.dtype)
    vol[0] = first
    for k, p in enumerate(paths[1:], start=1):
        vol[k] = _read(p)[::step, ::step]
    return vol, step, voxel * step


def crop_subvolume(scan_dir, center_mm, size_mm, target_voxel_mm):
    """Read only a box around center_mm (x, y, z) at a finer step.

    size_mm is the full box width (one number or (sx, sy, sz)).
    Returns (vol[z, y, x], origin_mm (x, y, z) of vol[0, 0, 0], effective voxel mm).
    """
    voxel = voxel_size_mm(scan_dir)
    step = max(1, int(round(target_voxel_mm / voxel)))
    paths = list_slices(scan_dir)
    with_shape = _read(paths[0]).shape
    full = (with_shape[1], with_shape[0], len(paths))  # nx, ny, nz
    c = np.asarray(center_mm, dtype=float)
    s = np.broadcast_to(np.asarray(size_mm, dtype=float), (3,))
    lo = np.floor((c - s / 2) / voxel).astype(int)
    hi = np.ceil((c + s / 2) / voxel).astype(int) + 1
    lo = np.clip(lo, 0, None)
    hi = np.minimum(hi, full)
    if np.any(hi <= lo):
        raise ValueError(f"crop box centre {c} size {s} mm is outside the scan {scan_dir}")
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    sel = paths[z0:z1:step]
    first = _read(sel[0])[y0:y1:step, x0:x1:step]
    _check_size(len(sel), first.shape[0], first.shape[1], first.dtype.itemsize)
    vol = np.empty((len(sel),) + first.shape, dtype=first.dtype)
    vol[0] = first
    for k, p in enumerate(sel[1:], start=1):
        vol[k] = _read(p)[y0:y1:step, x0:x1:step]
    origin = (x0 * voxel, y0 * voxel, z0 * voxel)
    return vol, origin, voxel * step


# ---------------------------------------------------------------- threshold
def bone_threshold(vol, override=None):
    """Otsu threshold on the nonzero voxels, applied twice (air | tissue, then
    tissue | bone). Pass override to use a fixed value instead."""
    if override is not None:
        return float(override)
    vals = vol[vol > 0]
    thr = 0.0
    for _ in range(2):
        if vals.size < 2 or vals.min() == vals.max():
            break
        thr = _otsu(vals)
        vals = vals[vals > thr]
    return float(thr)


def _otsu(vals):
    hist, edges = np.histogram(vals, bins=256)
    mid = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist).astype(float)
    w1 = w0[-1] - w0
    s0 = np.cumsum(hist * mid)
    m0 = s0 / np.maximum(w0, 1)
    m1 = (s0[-1] - s0) / np.maximum(w1, 1)
    between = w0 * w1 * (m0 - m1) ** 2
    return float(edges[int(np.argmax(between)) + 1])


# ---------------------------------------------------------------- geometry
def _rot_matrix(rot_deg, rot_axis):
    t = np.deg2rad(rot_deg)
    c, s = np.cos(t), np.sin(t)
    if rot_axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if rot_axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    if rot_axis == "z":
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    raise ValueError(f"rot_axis must be 'x', 'y' or 'z', got {rot_axis!r}")


def mm_to_rotated(p_mm, rot_deg, rot_axis, center_mm):
    """Fixed-convention mm point(s) -> position in the rotated views (mm)."""
    p = np.asarray(p_mm, dtype=float)
    c = np.asarray(center_mm, dtype=float)
    return (p - c) @ _rot_matrix(rot_deg, rot_axis).T + c


def rotated_to_mm(p_rot, rot_deg, rot_axis, center_mm):
    """Position read from rotated views (x', y', z' mm) -> fixed-convention mm."""
    p = np.asarray(p_rot, dtype=float)
    c = np.asarray(center_mm, dtype=float)
    return (p - c) @ _rot_matrix(rot_deg, rot_axis) + c


def volume_center_mm(vol, eff_voxel_mm, origin_mm=(0.0, 0.0, 0.0)):
    """(x, y, z) mm of the centre of the volume; the default rotation centre."""
    nz, ny, nx = vol.shape
    return np.asarray(origin_mm, dtype=float) + (np.array([nx, ny, nz]) - 1) / 2.0 * eff_voxel_mm


def rotate_volume(vol, eff_voxel_mm, origin_mm, rot_deg, rot_axis, center_mm=None):
    """Resample vol into the rotated frame. Returns (vol', origin' mm, center mm).

    vol'[k, j, i] sits at rotated-frame position origin' + (i, j, k) * eff.
    """
    origin = np.asarray(origin_mm, dtype=float)
    if center_mm is None:
        center_mm = volume_center_mm(vol, eff_voxel_mm, origin)
    c = np.asarray(center_mm, dtype=float)
    R = _rot_matrix(rot_deg, rot_axis)
    nz, ny, nx = vol.shape
    corners = np.array(
        [[i, j, k] for i in (0, nx - 1) for j in (0, ny - 1) for k in (0, nz - 1)], dtype=float
    ) * eff_voxel_mm + origin
    rc = mm_to_rotated(corners, rot_deg, rot_axis, c)
    new_origin = rc.min(axis=0)
    shape_xyz = np.ceil((rc.max(axis=0) - new_origin) / eff_voxel_mm).astype(int) + 1
    _check_size(shape_xyz[2], shape_xyz[1], shape_xyz[0], vol.dtype.itemsize)
    # input index (xyz) = R^T o + (R^T (origin' - c) + c - origin) / eff
    m_xyz = R.T
    off_xyz = (R.T @ (new_origin - c) + c - origin) / eff_voxel_mm
    out = ndimage.affine_transform(
        vol,
        m_xyz[::-1, ::-1],
        offset=off_xyz[::-1],
        output_shape=tuple(int(n) for n in shape_xyz[::-1]),
        order=1,
        mode="constant",
        cval=0,
    )
    return out, new_origin, c


def mip_views(vol, eff_voxel_mm, origin_mm=(0.0, 0.0, 0.0), threshold=None):
    """Three orthogonal maximum intensity projections of the thresholded volume.

    Returns {view: {"img", "h", "v", "h0", "v0"}} where img[row, col] is at
    h = h0 + col * eff (mm) and v = v0 + row * eff (mm) on the named axes.
    """
    thr = bone_threshold(vol, threshold)
    out = {}
    for name, (axis, h, v) in VIEWS.items():
        img = vol.max(axis=axis)
        img = np.where(img >= thr, img, 0)
        out[name] = {
            "img": img,
            "h": h,
            "v": v,
            "h0": float(origin_mm[_AX[h]]),
            "v0": float(origin_mm[_AX[v]]),
        }
    return out


def pixel_to_mm(view, row, col, eff_voxel_mm):
    """(h mm, v mm) of a pixel in one mip_views() entry."""
    return view["h0"] + col * eff_voxel_mm, view["v0"] + row * eff_voxel_mm


# ---------------------------------------------------------------- drawing
def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def _nice_step(span):
    for s in (1, 2, 5, 10, 20, 50):
        if span / s <= 14:
            return s
    return 100


def _draw_view(ax, view, eff, prime, point_sets):
    from matplotlib.ticker import MultipleLocator

    img = view["img"]
    nr, nc = img.shape
    ext = [
        view["h0"] - eff / 2,
        view["h0"] + (nc - 0.5) * eff,
        view["v0"] + (nr - 0.5) * eff,
        view["v0"] - eff / 2,
    ]
    nz = img[img > 0]
    vmax = float(np.percentile(nz, 99.5)) if nz.size else 1.0
    vmin = float(nz.min()) * 0.8 if nz.size else 0.0
    ax.imshow(img, cmap="gray", extent=ext, origin="upper", vmin=vmin, vmax=max(vmax, vmin + 1),
              interpolation="nearest", aspect="equal")
    major = _nice_step(max(nc, nr) * eff)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(MultipleLocator(major))
        axis.set_minor_locator(MultipleLocator(major / 5))
    ax.grid(True, which="major", color="cyan", alpha=0.35, linewidth=0.5)
    ax.grid(True, which="minor", color="cyan", alpha=0.12, linewidth=0.3)
    ax.tick_params(labelsize=7, top=True, right=True, labeltop=True, labelright=True)
    ax.set_xlabel(f"{view['h']}{prime} (mm)")
    ax.set_ylabel(f"{view['v']}{prime} (mm)")
    hi, vi = _AX[view["h"]], _AX[view["v"]]
    for pts, marker, color, tag in point_sets:
        if not pts:
            continue
        seq = [l for l in LABELS if l in pts]
        hs = [pts[l][hi] for l in seq]
        vs = [pts[l][vi] for l in seq]
        ax.plot(hs, vs, "-", color=color, linewidth=1.0, alpha=0.9)
        ax.plot(hs, vs, marker, color=color, markersize=7, markerfacecolor="none",
                markeredgewidth=1.3, label=tag)
        for l, hh, vv in zip(seq, hs, vs):
            ax.annotate(f"{l}{tag}", (hh, vv), xytext=(5, -5), textcoords="offset points",
                        color=color, fontsize=7)
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])


def _figsize(img, max_in=16.0, min_in=5.0):
    nr, nc = img.shape
    scale = max_in / max(nr, nc)
    w, h = nc * scale, nr * scale
    return max(w, min_in) + 1.2, max(h, min_in) + 1.6


def _as_points(points):
    if not points:
        return {}
    return {k: np.asarray(v, dtype=float) for k, v in points.items() if v is not None}


def render_mips(vol, eff_voxel_mm, origin_mm, out_prefix, rot_deg=0, rot_axis=None,
                points=None, title="", threshold=None, center_mm=None):
    """Save three orthogonal bone MIPs as <out_prefix>_{xy,xz,yz}.png.

    Ticks and grid are absolute mm. With rot_deg != 0 the volume is rotated
    about rot_axis through center_mm (default: volume centre) first, the axes
    are labelled x', y', z' and the title and a <out_prefix>_view.json sidecar
    carry rot_deg, rot_axis and center_mm for rotated_to_mm. points is
    {label: (x, y, z) mm in the fixed convention}; they are drawn with the
    segment lines. Returns the list of PNG paths.
    """
    plt = _plt()
    out_prefix = str(out_prefix)
    Path(out_prefix).parent.mkdir(parents=True, exist_ok=True)
    thr = bone_threshold(vol, threshold)
    pts = _as_points(points)
    rotated = bool(rot_deg)
    if rotated:
        if rot_axis not in _AX:
            raise ValueError("rot_axis ('x', 'y' or 'z') is required when rot_deg != 0")
        vol, origin_mm, center = rotate_volume(vol, eff_voxel_mm, origin_mm, rot_deg, rot_axis, center_mm)
        pts = {k: mm_to_rotated(v, rot_deg, rot_axis, center) for k, v in pts.items()}
        rot_txt = (f"rot {rot_deg:g} deg about {rot_axis} through "
                   f"({center[0]:.3f}, {center[1]:.3f}, {center[2]:.3f}) mm; axes are x', y', z'")
    else:
        center = None
        rot_txt = "rot 0 deg (axis-aligned)"
    views = mip_views(vol, eff_voxel_mm, origin_mm, threshold=thr)
    paths = []
    for name, view in views.items():
        fig, ax = plt.subplots(figsize=_figsize(view["img"]))
        _draw_view(ax, view, eff_voxel_mm, "'" if rotated else "", [(pts, "o", "red", "")])
        ax.set_title(
            f"{title} | MIP {name} | eff voxel {eff_voxel_mm:.4f} mm | bone thr {thr:.0f}\n"
            f"{rot_txt}\n{CONVENTION}",
            fontsize=8,
        )
        path = f"{out_prefix}_{name}.png"
        fig.savefig(path, dpi=110, bbox_inches="tight")
        plt.close(fig)
        paths.append(path)
    meta = {
        "title": title,
        "convention": CONVENTION,
        "eff_voxel_mm": float(eff_voxel_mm),
        "origin_mm": [float(v) for v in origin_mm],
        "bone_threshold": thr,
        "rot_deg": float(rot_deg or 0),
        "rot_axis": rot_axis if rotated else None,
        "center_mm": [float(v) for v in center] if rotated else None,
        "pngs": paths,
    }
    with open(f"{out_prefix}_view.json", "w") as f:
        json.dump(meta, f, indent=1)
    return paths


def render_overlay(scan_dir, points_r1, points_r2, out_png, target_voxel_mm=0.3, threshold=None,
                   leg_margin_mm=None):
    """One PNG: skeleton MIP from two angles at right angles (projections along
    the two shortest volume axes) with both rounds' points and segment lines.
    Round 1 = red circles, round 2 = yellow crosses. Either round may be None.

    leg_margin_mm: when given, only the box around all the points plus this
    margin (mm) is read, and all three projections of that box are drawn, so
    bone outside the leg's box cannot hide the leg."""
    plt = _plt()
    scan_dir = Path(scan_dir)
    sets = [(_as_points(points_r1), "o", "red", " r1"), (_as_points(points_r2), "x", "yellow", " r2")]
    if leg_margin_mm is None:
        vol, _, eff = load_downsampled(scan_dir, target_voxel_mm)
        views = mip_views(vol, eff, (0.0, 0.0, 0.0), threshold=threshold)
        order = np.argsort(vol.shape)[:2]  # the two shortest array axes
        names = [n for n, (axis, _, _) in VIEWS.items() if axis in order]
    else:
        allp = np.array([p for pts, _, _, _ in sets for p in pts.values()])
        if allp.size == 0:
            raise ValueError("leg_margin_mm needs at least one landmark point")
        lo, hi = allp.min(axis=0) - leg_margin_mm, allp.max(axis=0) + leg_margin_mm
        vol, origin, eff = crop_subvolume(scan_dir, (lo + hi) / 2, hi - lo, target_voxel_mm)
        views = mip_views(vol, eff, origin, threshold=threshold)
        names = list(VIEWS)
    sizes = [_figsize(views[n]["img"], max_in=12.0) for n in names]
    fig, axes = plt.subplots(1, len(names),
                             figsize=(sum(s[0] for s in sizes), max(s[1] for s in sizes)),
                             gridspec_kw={"width_ratios": [s[0] for s in sizes]})
    for ax, n in zip(axes, names):
        _draw_view(ax, views[n], eff, "", sets)
        ax.set_title(f"MIP {n}", fontsize=9)
    fig.suptitle(
        f"{scan_dir.name} | eff voxel {eff:.4f} mm | r1 = red o, r2 = yellow x | "
        f"lines: hip-knee, knee-ankle, ankle-mt4\n{CONVENTION}",
        fontsize=9,
    )
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return str(out_png)


# ---------------------------------------------------------------- saving
def write_mrk_json(path, points_mm, meta):
    """Write the four landmarks as a 3D Slicer markups JSON file (mm).

    points_mm = {"hip": (x, y, z), "knee": ..., "ankle": ..., "mt4": ...}.
    meta (placed_by, round, side, date, ...) is stored in a description string.
    """
    missing = [l for l in LABELS if l not in points_mm or points_mm[l] is None]
    extra = [l for l in points_mm if l not in LABELS]
    if missing or extra:
        raise ValueError(f"need exactly {LABELS}; missing {missing}, unexpected {extra}")
    desc = "; ".join(f"{k}={v}" for k, v in (meta or {}).items())
    cps = []
    for i, label in enumerate(LABELS, start=1):
        pos = [float(v) for v in points_mm[label]]
        if len(pos) != 3 or not all(np.isfinite(pos)):
            raise ValueError(f"{label}: position must be three finite mm values, got {pos}")
        cps.append({
            "id": str(i),
            "label": label,
            "description": desc,
            "associatedNodeID": "",
            "position": pos,
            "orientation": [-1.0, -0.0, -0.0, -0.0, -1.0, -0.0, 0.0, 0.0, 1.0],
            "selected": True,
            "locked": False,
            "visibility": True,
            "positionStatus": "defined",
        })
    doc = {
        "@schema": "https://raw.githubusercontent.com/slicer/slicer/master/Modules/Loadable/Markups/Resources/Schema/markups-schema-v1.0.3.json#",
        "markups": [{
            "type": "Fiducial",
            "coordinateSystem": "LPS",
            "coordinateUnits": "mm",
            "locked": False,
            "fixedNumberOfControlPoints": False,
            "labelFormat": "%N-%d",
            "description": desc,
            "controlPoints": cps,
        }],
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(doc, f, indent=2)
    return str(path)

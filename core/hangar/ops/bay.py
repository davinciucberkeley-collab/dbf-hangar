"""U16.1 S3: put a library servo in a bay (a box cavity on the host) and pose it from its part frames."""
from __future__ import annotations

import copy
import itertools
from datetime import datetime, timezone
from typing import Literal

import numpy as np

from . import op, OpResult, OpInputError
from .edit import _plane, _text, _write_with_log
from .. import pdledit, yamlfast
from ..design import load_design
from .._lazy import trimesh
from ..geometry import component_parts, rotation_matrix

_ANGLES = (0, 90, 180, 270)


def _clean(x) -> float | int:
    v = round(float(x), 4)
    v = 0.0 if v == 0 else v
    return int(v) if v == int(v) else v


def _vec(raw: str | None, n: int, what: str) -> list[float]:
    try:
        v = [float(t) for t in str(raw).split(",")]
    except ValueError:
        v = []
    if len(v) != n:
        raise OpInputError(f"{what} must be {n} comma-separated numbers (got {raw!r})")
    return v


def _rotation(axis, normal, shaft) -> list[int]:
    """Ranking (D114): fewest non-zero angles, then least angle sum, then largest roll, pitch, yaw.
    Roll/pitch/yaw in {0,90,180,270} (R = Rz Ry Rx) sending the output axis and the mount normal to `shaft`."""
    best = None
    for rpy in itertools.product(_ANGLES, repeat=3):
        r = rotation_matrix(list(rpy))
        if np.allclose(r @ axis, shaft, atol=1e-9) and np.allclose(r @ normal, shaft, atol=1e-9):
            key = (sum(1 for a in rpy if a), sum(rpy), -rpy[0], -rpy[1], -rpy[2])
            if best is None or key < best[0]:
                best = (key, list(rpy))
    if best is None:
        raise OpInputError(f"no axis-aligned rotation puts the servo output axis along {list(shaft)}")
    return best[1]


def _vertical_hits(meshes: "list[trimesh.Trimesh]", x: float, y: float) -> list[float]:
    """z of every crossing of the vertical line through (x, y) with the triangles of `meshes`."""
    zs = []
    eps = 1e-9
    for m in meshes:
        tri = m.triangles
        a, b, c = tri[:, 0, :2], tri[:, 1, :2], tri[:, 2, :2]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = np.abs(d) > 1e-12
        d = np.where(ok, d, 1.0)
        px, py = x - c[:, 0], y - c[:, 1]
        l1 = ((b[:, 1] - c[:, 1]) * px + (c[:, 0] - b[:, 0]) * py) / d
        l2 = ((c[:, 1] - a[:, 1]) * px + (a[:, 0] - c[:, 0]) * py) / d
        l3 = 1 - l1 - l2
        hit = ok & (l1 >= -eps) & (l2 >= -eps) & (l3 >= -eps)
        zs += (l1[hit] * tri[hit, 0, 2] + l2[hit] * tri[hit, 1, 2] + l3[hit] * tri[hit, 2, 2]).tolist()
    return zs


def _bay_clearance() -> float:
    from ..gates.fidelity import resolve_threshold
    return float(resolve_threshold("gate-thresholds.yaml#bay_clearance_mm")["value"])


@op(name="design.place", summary="Put a library servo in a bay: pose it so its mount face sits on the host skin at X,Y (lower or upper face) with the output shaft along --shaft (default: the outward normal of the face), and cut a box bay (servo size plus --clearance, default gate-thresholds bay_clearance_mm) into the host in one atomic, logged edit; idempotent; the part needs `frames` in its part.yaml. Reports the output shaft frame, the removed volume and the part of the servo body inside the host.",
    mutates=True, render=lambda r: "\n".join(r.messages))
def place_op(path: str, component: str, *, host: str, at: str, face: Literal["lower", "upper"],
             shaft: str = None, clearance: float = None, why: str) -> OpResult:
    from ..checks import _overlap_volume
    from ..geom.library import load_part
    from ..geom.params import expression_errors
    from ..geom.resolve import regeneration_report
    plane = _plane(path)
    text = _text(plane)
    if not why.strip():
        raise OpInputError("why must not be empty")
    design = load_design(plane)
    try:
        comp, hostc = design.component(component), design.component(host)
    except KeyError as e:
        raise OpInputError(f"no component {e.args[0]!r}") from e
    g = comp.get("geometry") or {}
    if g.get("generator") != "library_part":
        raise OpInputError(f"{component}: must be a library_part component to be placed in a bay")
    pid = (g.get("params") or {}).get("part")
    part = load_part(pid)
    frames = part.get("frames")
    if not frames:
        raise OpInputError(f"{component}: library part {pid!r} has no frames (output, mount_face) in its part.yaml")
    if any(abs(v) > 1e-12 for v in (hostc.get("rotation_deg") or [0, 0, 0])):
        raise OpInputError(f"{host}: a host with rotation_deg is not supported (the bay is cut in the body frame)")
    x, y = _vec(at, 2, "--at")
    out_n = (0.0, 0.0, -1.0) if face == "lower" else (0.0, 0.0, 1.0)
    sh = np.array(_vec(shaft, 3, "--shaft") if shaft is not None else out_n)
    if int(np.sum(np.abs(sh) > 1e-12)) != 1 or abs(np.linalg.norm(sh) - 1.0) > 1e-9:
        raise OpInputError(f"--shaft must be an axis-aligned unit vector (got {sh.tolist()})")
    clr = _bay_clearance() if clearance is None else float(clearance)
    out_pt, out_ax = np.array(frames["output"]["point"], float), np.array(frames["output"]["axis"], float)
    mnt_pt, mnt_n = np.array(frames["mount_face"]["point"], float), np.array(frames["mount_face"]["normal"], float)
    rpy = _rotation(out_ax, mnt_n, sh)
    rot = rotation_matrix(rpy)

    uncut = copy.deepcopy(hostc)
    uncut.pop("cavities", None)
    host_parts = component_parts(uncut, design.base_dir)
    zs = _vertical_hits(host_parts, x, y)
    if not zs:
        raise OpInputError(f"no host surface at ({x:g}, {y:g}) on {host}")
    skin_z = min(zs) if face == "lower" else max(zs)
    position = np.array([x, y, skin_z]) - rot @ mnt_pt

    local = copy.deepcopy(comp)
    local["position"], local["rotation_deg"] = [0, 0, 0], [0, 0, 0]
    lb = np.vstack([p.bounds for p in component_parts(local, design.base_dir)])
    lo, hi = lb.min(axis=0), lb.max(axis=0)
    corners = np.array([[a, b, c] for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])])
    wc = corners @ rot.T + position
    bmin, bmax = wc.min(axis=0) - clr, wc.max(axis=0) + clr
    if face == "lower":
        bmin[2], bmax[2] = skin_z - 1.0, max(wc[:, 2].max(), skin_z) + clr
    else:
        bmin[2], bmax[2] = min(wc[:, 2].min(), skin_z) - clr, skin_z + 1.0
    hp = np.array(hostc.get("position") or [0, 0, 0], float)
    size, centre = bmax - bmin, (bmin + bmax) / 2 - hp
    desc = f"bay for {component}"
    cavity = {"geometry": {"box": {"size": [_clean(v) for v in size]}},
              "position": [_clean(v) for v in centre], "description": desc}
    pos_l, rot_l = [_clean(v) for v in position], [int(v) for v in rpy]

    # measurements on the geometry as it will be
    box = trimesh.creation.box(extents=size)
    box.apply_translation((bmin + bmax) / 2)
    removed = _overlap_volume([box], host_parts)
    posed = copy.deepcopy(comp)
    posed["position"], posed["rotation_deg"] = pos_l, rot_l
    body_vol = inside = 0.0
    for sp in component_parts(posed, design.base_dir):
        n_w = -(rot @ mnt_n)                       # points to the body side of the mount plane
        half = trimesh.creation.box(extents=[1e5, 1e5, 1e5])      # the half-space as a big box (no shapely/capping needed)
        half.apply_translation(rot @ mnt_pt + position + n_w * 5e4)
        sliced = trimesh.boolean.intersection([sp, half], engine="manifold")
        if sliced is not None and len(sliced.faces):
            body_vol += abs(sliced.volume)
            inside += _overlap_volume([sliced], host_parts)
    fraction = inside / body_vol if body_vol > 0 else 0.0

    # one atomic text edit: servo position and rotation, host cavity list
    before = yamlfast.safe_load(text)
    working, entries = text, []
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def put(key: str, new: list, *, omit_if_absent: bool = False):
        nonlocal working
        data = yamlfast.safe_load(working)
        if pdledit.exists(data, key):
            old = pdledit.get_value(data, key)
            if old == new:
                return
            working, old, _ = pdledit.replace_list(working, key, new)
            kind = "modify"
        else:
            if omit_if_absent:
                return
            old = None
            working = pdledit.add_value(working, key, new)
            kind = "add"
        entries.append({"date": stamp, "key": key, "old": old, "new": new, "why": why, "kind": kind})

    put(f"components[{component}].position", pos_l)
    put(f"components[{component}].rotation_deg", rot_l, omit_if_absent=rot_l == [0, 0, 0])
    raw_host = next(c for c in before["components"] if c.get("id") == host)
    cavs = copy.deepcopy(raw_host.get("cavities") or [])
    at_i = next((i for i, c in enumerate(cavs) if isinstance(c, dict) and c.get("description") == desc), None)
    if at_i is None:
        cavs.append(cavity)
    else:
        cavs[at_i] = cavity
    put(f"components[{host}].cavities", cavs)

    if not entries:
        return OpResult(True, _data(pos_l, rot_l, skin_z, rot, out_pt, out_ax, position, cavity, removed, fraction, False),
                        [f"{component}: already in its bay in {host}; unchanged"])
    fresh = [e for e in expression_errors(yamlfast.safe_load(working)) if e not in set(expression_errors(before))]
    if fresh:
        raise OpInputError("; ".join(f"{o}: {p}: {m}" for o, p, m in fresh))
    pdledit.check_schema(before, yamlfast.safe_load(working), f"components[{host}].cavities")
    regen = regeneration_report(text, working, plane)
    log = _write_with_log(plane, text, working, entries)
    d = _data(pos_l, rot_l, skin_z, rot, out_pt, out_ax, position, cavity, removed, fraction, True)
    op_ = d["output_point"]
    msgs = [f"{component}: position {pos_l}, rotation_deg {rot_l}; bay '{desc}' in {host} (removed {d['removed_mm3']} mm3)",
            f"output shaft at {op_} along {d['output_axis']}; {d['body_inside_fraction']:.3f} of the servo body is inside {host}"]
    if regen is not None and regen["failing"]:
        msgs += [f"still failing (not caused by this edit): {cid}: {m}" for cid, m in sorted(regen["failing"].items())]
    return OpResult(True, d, msgs, changed_files=[str(plane), str(log)])


def _data(pos_l, rot_l, skin_z, rot, out_pt, out_ax, position, cavity, removed, fraction, changed) -> dict:
    r4 = lambda v: [round(float(t), 4) + 0.0 for t in v]
    return {"position": r4(pos_l), "rotation_deg": list(rot_l), "skin_z": round(float(skin_z), 4),
            "output_point": r4(rot @ out_pt + position), "output_axis": r4(rot @ out_ax), "cavity": cavity,
            "removed_mm3": round(float(removed), 4), "body_inside_fraction": round(float(fraction), 4), "changed": changed}



# ---- design seat (T176 / D127) ----

def _surface_pts(meshes) -> "np.ndarray":
    """Surface sample plus vertices of every mesh (the sampling checks._min_distance uses)."""
    out = []
    for m in meshes:
        s = trimesh.sample.sample_surface(m, 400, seed=1)[0] if len(m.faces) else m.vertices
        out += [np.asarray(s), np.asarray(m.vertices)]
    return np.vstack(out)


def _ray_hits(points, meshes, d):
    """(t, hit location, origin index) of every ray from `points` along `d` that meets a face looking back at it."""
    ts, locs, idx = [], [], []
    dirs = np.tile(d, (len(points), 1))
    for m in meshes:
        loc, ir, tri = m.ray.intersects_location(points, dirs, multiple_hits=True)
        if not len(loc):
            continue
        t = (loc - points[ir]) @ d
        keep = ((m.face_normals[tri] @ d) < -1e-9) & (t >= -1e-6)
        ts.append(t[keep]); locs.append(loc[keep]); idx.append(ir[keep])
    if not ts:
        return np.zeros(0), np.zeros((0, 3)), np.zeros(0, dtype=int)
    return np.concatenate(ts), np.vstack(locs), np.concatenate(idx)


def _centre_pick(s) -> "np.ndarray":
    """The member of `s` nearest its mean; ties by (rounded distance, x, y, z)."""
    m = s.mean(axis=0)
    return min(s, key=lambda p: (round(float(np.linalg.norm(p - m)), 3), *np.round(p, 3).tolist()))


def _hull(pts: list) -> list:
    """Monotone-chain convex hull of 2D points (counter-clockwise, no repeated end point)."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    chains = []
    for seq in (pts, pts[::-1]):
        ch = []
        for q in seq:
            while len(ch) >= 2 and cr(ch[-2], ch[-1], q) <= 0:
                ch.pop()
            ch.append(q)
        chains.append(ch[:-1])
    return chains[0] + chains[1]


def _support_geometry(meshes, support, d) -> tuple:
    """(cg inside the support hull, distance of the cg from it in mm, width of the support strip in mm)."""
    c = sum(m.volume * m.center_mass for m in meshes) / sum(m.volume for m in meshes)
    u = np.cross(d, [1.0, 0, 0] if abs(d[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    to2 = lambda p: (round(float(p @ u), 9), round(float(p @ v), 9))
    if not len(support):
        return False, None, 0.0
    pts = [to2(p) for p in support]
    hull = _hull(pts)
    strip = 0.0
    if len(hull) >= 3:
        widths = []
        for a, b in zip(hull, hull[1:] + hull[:1]):
            ab = np.subtract(b, a); length = float(np.linalg.norm(ab))
            if length == 0:
                continue
            nrm = np.array([-ab[1], ab[0]]) / length
            proj = [float(np.dot(p, nrm)) for p in hull]
            widths.append(max(proj) - min(proj))
        strip = min(widths) if widths else 0.0
    c2 = to2(c)
    if len(hull) >= 3 and all((b[0] - a[0]) * (c2[1] - a[1]) - (b[1] - a[1]) * (c2[0] - a[0]) >= -1e-9
                              for a, b in zip(hull, hull[1:] + hull[:1])):
        return len(support) >= 3, 0.0, strip

    def seg(q, a, b):
        ab = np.subtract(b, a); n = float(ab @ ab)
        t = 0.0 if n == 0 else min(1.0, max(0.0, float((np.subtract(q, a)) @ ab) / n))
        return float(np.linalg.norm(np.subtract(q, np.add(a, t * ab))))
    ring = hull if len(hull) > 1 else hull * 2
    return False, min(seg(c2, a, b) for a, b in zip(ring, ring[1:] + ring[:1])), strip


def _cg_warning(component: str, host: str, data: dict) -> str:
    off = data["cg_offset_mm"]
    return (f"WARN cg_over_support: the centre of gravity of {component} lies "
            f"{'outside' if off is None else f'{off:.1f} mm outside'} its {data['support']['count']} support points "
            f"(support strip {data['support']['strip_mm']:.1f} mm wide, largest gap to {host} under the part "
            f"{data['footprint_gap_mm']:.1f} mm); it may not rest on {host}")


@op(name="design.seat", summary="Seat an internal part on a wall of a hollow host: move it along --along until it touches the host and write the contact point (0.5 mm into the host) as the joint location; --move none only sets the joint point from the closest contact pair. Reports the move, the contact support and a WARN when the part's centre of gravity lies outside its support. Idempotent; refuses when the part has no host surface in that direction. The data and the WARN give the support strip width (narrow side of the contact patch, normal to --dir), the CG distance outside the patch (cg_offset) and the largest gap between the part's bottom and the host under it (footprint_gap: the shim or tray height).",
    mutates=True, render=lambda r: "\n".join(r.messages))
def seat_op(path: str, component: str, *, host: str, along: str = "0,0,-1", move: Literal["part", "none"] = "part",
            joint: str = None, why: str) -> OpResult:
    from ..checks import _overlap_volume, _min_distance
    from ..design import load_standards
    from ..geom.params import expression_errors
    from ..geom.resolve import regeneration_report
    plane = _plane(path)
    text = _text(plane)
    if not why.strip():
        raise OpInputError("why must not be empty")
    design = load_design(plane)
    try:
        comp, hostc = design.component(component), design.component(host)
    except KeyError as e:
        raise OpInputError(f"no component {e.args[0]!r}") from e
    d = np.array(_vec(along, 3, "--along"), float)
    if float(np.linalg.norm(d)) < 1e-12:
        raise OpInputError("--along must not be zero")
    d = d / np.linalg.norm(d)
    cm = component_parts(comp, design.base_dir)
    hm = component_parts(hostc, design.base_dir)
    tol = load_standards()["geometry"]["attach_tolerance_mm"]["value"]
    before = yamlfast.safe_load(text)
    atts = [a for a in before.get("attachments") or [] if isinstance(a, dict)]
    if joint is not None:
        if not any(a.get("id") == joint for a in atts):
            raise OpInputError(f"no attachment {joint!r} (--joint)")
        jid = joint
    else:
        found = [a.get("id") for a in atts if {a.get("parent"), a.get("child")} == {host, component}]
        if len(found) > 1:
            raise OpInputError("several attachments join them; give --joint")
        if not found and move == "none":
            raise OpInputError(f"no attachment between {component} and {host}; give --joint")
        jid = found[0] if found else None

    old_pos = [_clean(v) for v in (comp.get("position") or [0, 0, 0])]
    new_pos, moved, cg = list(old_pos), 0.0, None
    cm_after = cm
    if move == "part":
        v = _overlap_volume(cm, hm)
        if v > 1.0:
            raise OpInputError(f"{component} overlaps {host} by {v:.0f} mm3; seat with --move none or move it clear first")
        cp, hp = _surface_pts(cm), _surface_pts(hm)
        tf, lf, _ = _ray_hits(cp, hm, d)
        tb, _, ib = _ray_hits(hp, cm, -d)
        if not len(tf) and not len(tb):
            raise OpInputError(f"no surface of {host} in direction {d.round(3).tolist()} from {component}")
        t_f = float(tf.min()) if len(tf) else np.inf
        t_b = float(tb.min()) if len(tb) else np.inf
        t = min(t_f, t_b)
        s = lf[tf <= t + 0.05] if t_f <= t_b else hp[ib[tb <= t + 0.05]]
        if t >= 0.01:
            moved = round(t, 4)
            new_pos = [_clean(old_pos[i] + t * d[i]) for i in range(3)]
            posed = copy.deepcopy(comp)
            posed["position"] = new_pos
            cm_after = component_parts(posed, design.base_dir)
        jpt = [_clean(x) for x in _centre_pick(s) + 0.5 * d]
    else:
        cp, hp = _surface_pts(cm), _surface_pts(hm)
        pool, depth = [], []
        for pts, meshes in ((cp, hm), (hp, cm)):
            sd = np.max([trimesh.proximity.signed_distance(m, pts) for m in meshes], axis=0)
            k = sd > 1e-6
            pool.append(pts[k]); depth.append(sd[k])
        pool, depth = np.vstack(pool), np.concatenate(depth)
        if len(pool):
            jpt = [_clean(x) for x in _centre_pick(pool[depth <= depth.min() + 0.5])]
        else:
            best = None
            for pts, meshes in ((cp, hm), (hp, cm)):
                for m in meshes:
                    cl, dist, _ = trimesh.proximity.closest_point(m, pts)
                    i = int(np.argmin(dist))
                    if best is None or dist[i] < best[0]:
                        best = (float(dist[i]), pts[i], cl[i])
            if best[0] > tol:
                raise OpInputError(f"{component} is {best[0]:.1f} mm from {host}, more than the attach tolerance; use --move part")
            jpt = [_clean(x) for x in (best[1] + best[2]) / 2]
    if jid is None:
        jpt = None

    # what the result looks like
    overlap_after = float(_overlap_volume(cm_after, hm))
    gap_after = 0.0 if overlap_after > 0 else float(_min_distance(cm_after, hm))
    ap = _surface_pts(cm_after)
    ta, _, ia = _ray_hits(ap, hm, d)
    sup = ap[np.unique(ia[ta <= tol])]
    span = (sup.max(axis=0) - sup.min(axis=0)) if len(sup) else np.zeros(3)
    cg_off = None
    _in, off, strip = _support_geometry(cm_after, sup, d)
    if move == "part":
        cg, cg_off = bool(_in), (None if off is None else round(float(off), 2))
    per_point = np.full(len(ap), np.inf)
    np.minimum.at(per_point, ia, ta)
    seen = np.isfinite(per_point)
    rise = (ap @ d).max() - ap @ d                 # how far each point sits above the part's lowest point
    foot_gap = float(max(0.0, (per_point[seen] - rise[seen]).max())) if seen.any() else 0.0

    # one atomic text edit: position and joint location
    working, entries = text, []
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def put(key: str, new: list):
        nonlocal working
        data = yamlfast.safe_load(working)
        if pdledit.exists(data, key):
            old = pdledit.get_value(data, key)
            if old == new:
                return
            working, old, _ = pdledit.replace_list(working, key, new)
            kind = "modify"
        else:
            old = None
            working = pdledit.add_value(working, key, new)
            kind = "add"
        entries.append({"date": stamp, "key": key, "old": old, "new": new, "why": why, "kind": kind})

    old_jpt = None
    if jid is not None:
        old_jpt = next(a for a in atts if a.get("id") == jid).get("location")
        old_jpt = [_clean(v) for v in old_jpt] if old_jpt is not None else None
    if move == "part":
        put(f"components[{component}].position", new_pos)
    if jid is not None:
        put(f"attachments[{jid}].location", jpt)
    changed = bool(entries)
    r4 = lambda v: [round(float(t), 4) + 0.0 for t in v]
    data = {"component": component, "host": host, "joint": jid, "dir": r4(d), "move": move,
            "old_position": r4(old_pos), "new_position": r4(new_pos), "moved_mm": round(moved, 4),
            "old_joint_point": None if old_jpt is None else r4(old_jpt), "joint_point": None if jpt is None else r4(jpt),
            "gap_after_mm": round(gap_after, 4), "overlap_after_mm3": round(overlap_after, 4),
            "support": {"count": int(len(sup)), "span_mm": [round(float(v), 2) for v in span], "strip_mm": round(float(strip), 2)},
            "footprint_gap_mm": round(foot_gap, 2), "cg_offset_mm": cg_off,
            "cg_over_support": cg, "changed": changed}
    if move == "none":
        first = f"{component}: joint {jid} at {data['joint_point']} (position unchanged)"
    else:
        first = f"{component}: moved {moved:g} mm along {data['dir']}, position {data['new_position']}"
        if jid is not None:
            first += f", joint {jid} at {data['joint_point']}"
    if not changed:
        first += "; unchanged"
        msgs = [first]
        if cg is False:
            msgs.append(_cg_warning(component, host, data))
        return OpResult(True, data, msgs)
    fresh = [e for e in expression_errors(yamlfast.safe_load(working)) if e not in set(expression_errors(before))]
    if fresh:
        raise OpInputError("; ".join(f"{o}: {p}: {m}" for o, p, m in fresh))
    pdledit.check_schema(before, yamlfast.safe_load(working), entries[0]["key"])
    regen = regeneration_report(text, working, plane)
    log = _write_with_log(plane, text, working, entries)
    msgs = [first]
    if cg is False:
        msgs.append(_cg_warning(component, host, data))
    if regen is not None and regen["failing"]:
        msgs += [f"still failing (not caused by this edit): {cid}: {m}" for cid, m in sorted(regen["failing"].items())]
    return OpResult(True, data, msgs, changed_files=[str(plane), str(log)])

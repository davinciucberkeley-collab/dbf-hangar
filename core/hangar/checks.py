"""Validation tiers. Each tier function returns a TierReport.

Tier 0  schema         the file matches schema/plane.schema.json
Tier 1  geometry       everything attached, nothing clips, prop discs clear
Tier 2  physics        static joint loads, hover moment balance (MuJoCo drop test: see sim.py)
Tier 3  aero           mass, wing loading, stall speed, static margin, hover T/W
Tier 4  manufacturing  methods/machines exist in standards/manufacturing.yaml
Tier 5  standards      regulatory and named-standard checklist
"""
from __future__ import annotations

import json
import math
import warnings
warnings.filterwarnings('ignore', category=RuntimeWarning, module='trimesh')
from collections import defaultdict, deque

import numpy as np
from ._lazy import trimesh
from jsonschema import Draft202012Validator

from .design import (Design, CheckResult, TierReport, Scorecard, SCHEMA_PATH, REPO_ROOT,
                     PASS, FAIL, WARN, SKIP, load_standards)
from .geometry import (component_parts, lifting_surface_properties, articulated_attachments, att_label,
                       downstream_ids, posed_component_parts, pose_transforms, pose_angles, is_point_mass,
                       lifting_surface_halves, rotation_matrix, strip_planform)
from .geom.planform import analytic_wing_area, counted_tail_ids, generated_planform
from .gates import gate, run_gates
from .gates.applicability import NEEDS, applicable, skip_row
from .gates.fidelity import resolve_threshold
from .mass import mass_properties
from .propulsion import pending_motors, thrust_n
from .migrate import KNOWN_VERSIONS

G = 9.80665
RHO_DEFAULT = 1.225  # ISA sea level, kg/m^3 (physical constant, matches the schema default)
STD = "design-standards.yaml#"


# ---------------------------------------------------------------- tier 0
def _below(design: Design, version: str) -> bool:
    """True when the file declares a known schema_version older than `version` (unknown values are the schema check's job)."""
    cur = design.data.get("schema_version", "0.1")   # a missing version counts as 0.1, as the old 0.3 gate did
    return cur in KNOWN_VERSIONS and KNOWN_VERSIONS.index(cur) < KNOWN_VERSIONS.index(version)


def _tier0_v13(design: Design) -> list[CheckResult]:
    """PDL 1.3 row (mechanisms[].kinematics); nothing at all for a design that does not use it."""
    src = design.raw if design.raw is not None else design.data
    mechs = [m for m in src.get("mechanisms", []) if isinstance(m, dict)]
    res: list[CheckResult] = []
    if any("kinematics" in m for m in mechs) and _below(design, "1.3"):
        res.append(CheckResult("T0.version", FAIL, 'mechanisms[].kinematics need schema_version "1.3"',
                               "schema/plane.schema.json"))
    arts = [a.get("articulation") for a in src.get("attachments", []) if isinstance(a, dict)]
    if any(isinstance(x, dict) and x.get("type") == "continuous" for x in arts) and _below(design, "1.3"):
        res.append(CheckResult("T0.version", FAIL, 'articulation.type continuous needs schema_version "1.3"',
                               "schema/plane.schema.json"))
    wiring = src.get("wiring") if isinstance(src.get("wiring"), dict) else {}
    harnesses = [h for h in wiring.get("harnesses", []) if isinstance(h, dict)]
    if any(k in h for h in harnesses for k in ("from_port", "to_port", "waypoints", "diameter_mm")) and _below(design, "1.3"):
        res.append(CheckResult("T0.version", FAIL,
                               'wiring.harnesses[] from_port, to_port, waypoints and diameter_mm need schema_version "1.3"',
                               "schema/plane.schema.json"))
    if "display" in design.data and _below(design, "1.3"):
        res.append(CheckResult("T0.version", FAIL, 'display needs schema_version "1.3"',
                               "schema/plane.schema.json"))
    return res


def _tier0_v12(design: Design) -> list[CheckResult]:
    """PDL 1.2 rows (parameters, generators, mass_model); nothing at all for a design that uses none of it."""
    src = design.raw if design.raw is not None else design.data
    comps = [c for c in src.get("components", []) if isinstance(c, dict)]
    gen_comps = [c for c in comps if isinstance(c.get("geometry"), dict) and "generator" in c["geometry"]]
    mm_comps = [c for c in comps if "mass_model" in c]
    has_params = "parameters" in src
    if not (gen_comps or mm_comps or has_params):
        return []
    sch = "schema/plane.schema.json"
    res: list[CheckResult] = []
    if _below(design, "1.2"):
        used = [n for n, u in (("generator geometry", bool(gen_comps)), ("parameters", has_params),
                               ("mass_model", bool(mm_comps))) if u]
        res.append(CheckResult("T0.version", FAIL, f"{' / '.join(used)} need schema_version \"1.2\"", sch))
    if has_params or gen_comps:
        from .geom.params import find_references, expression_errors, _is_num
        params = src.get("parameters") if isinstance(src.get("parameters"), dict) else {}
        refs = find_references(src)
        bad = [(cid, path, name) for cid, path, name in refs if name not in params]
        def who(owner):
            if owner.startswith("attachments["):
                aid = owner[len("attachments["):-1]
                return f"attachment {aid}", {"attachment": aid}
            return f"component {owner}", {"component": owner}

        for cid, path, name in bad:
            label, dat = who(cid)
            res.append(CheckResult("T0.parameters", FAIL,
                                   f"{label}: {path} references ${name}, which is not in parameters", sch, dat))
        nonnum = [(cid, path, name) for cid, path, name in refs if name in params and not _is_num(params[name])]
        for cid, path, name in nonnum:
            label, dat = who(cid)
            res.append(CheckResult("T0.parameters", FAIL,
                                   f"{label}: {path} references ${name}, whose value {params[name]!r} is not a number",
                                   sch, dat))
        exprs = expression_errors(src)
        for owner, path, msg in exprs:
            label, dat = who(owner)
            res.append(CheckResult("T0.parameters", FAIL, f"{label}: {path}: {msg}", sch, dat))
        if has_params and not bad and not nonnum and not exprs:
            res.append(CheckResult("T0.parameters", PASS, f"{len(params)} parameters, {len(refs)} references resolved", sch))
    from .geom import registry
    by_id = {c.get("id"): c for c in design.data.get("components", []) if isinstance(c, dict)}
    failed = False

    def fail(cid, msg):
        nonlocal failed
        failed = True
        res.append(CheckResult("T0.generator", FAIL, f"component {cid}: {msg}", sch, {"component": cid}))

    for c in gen_comps:
        cid = c.get("id")
        n0 = len(res)
        try:
            gen = registry.get(c["geometry"]["generator"])
        except KeyError as e:
            fail(cid, e.args[0])
            continue
        resolved = by_id.get(cid, c)
        for msg in registry.validate_params(gen, (resolved.get("geometry") or {}).get("params") or {}):
            fail(cid, msg)
        if "mass_model" not in c and "mass_g" not in c:
            fail(cid, "a generated component needs mass_model or mass_g")
        if len(res) == n0 and cid in design.resolve_errors:
            fail(cid, design.resolve_errors[cid])
        elif len(res) == n0 and "mass_model" not in c:      # never built by the resolver: build it here
            from .geom.kernel import GeometryError
            from .geom.resolve import generated_volumes
            try:
                generated_volumes(resolved, design.base_dir)
            except GeometryError as e:
                fail(cid, str(e).removeprefix(f"{cid}: "))
    for c in mm_comps:
        if c not in gen_comps:
            fail(c.get("id"), "mass_model needs a generator geometry (use mass_g for other geometry)")
    if gen_comps and not failed:
        res.append(CheckResult("T0.generator", PASS, f"{len(gen_comps)} generated component(s) build watertight", sch))
    return res


def tier0_schema(design: Design) -> TierReport:
    schema = json.loads(SCHEMA_PATH.read_text())
    # PDL 1.2: validate the file as written with its "$name" references resolved (design.data also carries generated mass_g)
    schema_data = design.data
    if design.raw is not None:
        from .geom.params import resolve_references
        schema_data = resolve_references(design.raw)
    errors = sorted(Draft202012Validator(schema).iter_errors(schema_data), key=lambda e: list(e.path))
    unknown = [e for e in errors if e.validator == "enum" and len(e.path) == 3
               and e.path[0] == "components" and isinstance(e.path[1], int) and e.path[2] == "type"]
    errors = [e for e in errors if e not in unknown]
    if errors:
        res = [CheckResult("T0.schema", FAIL, f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}",
                           "schema/plane.schema.json", {"paths": ["/".join(map(str, e.path)) or "<root>"]}) for e in errors[:20]]
    else:
        res = [CheckResult("T0.schema", PASS, f"matches schema v{design.data.get('schema_version', '0.1')}", "schema/plane.schema.json")]
    for e in unknown:
        cid = design.data["components"][e.path[1]].get("id", f"#{e.path[1]}")
        res.append(CheckResult("T0.component_type", SKIP,
                               f"component {cid}: type '{e.instance}' is not a known component type "
                               f"(known: {', '.join(sorted(e.validator_value))}); type-specific checks cannot run "
                               "for it and it is checked as a generic part",
                               "schema/plane.schema.json", {"component": cid}))
    uses_v02 = any(a.get("articulation") for a in design.data.get("attachments", [])) or \
        any(k in design.data.get("flight", {}) for k in ("hover_pose", "cruise_pose"))
    if uses_v02 and _below(design, "0.2"):
        res.append(CheckResult("T0.version", FAIL,
                               "articulation / flight.hover_pose / flight.cruise_pose need schema_version \"0.2\"",
                               "schema/plane.schema.json"))
    uses_v03 = any(c.get("cavities") for c in design.data.get("components", []))
    if uses_v03 and _below(design, "0.3"):
        res.append(CheckResult("T0.version", FAIL,
                               "cavities need schema_version \"0.3\" or later",
                               "schema/plane.schema.json"))
    uses_v04 = any("point_mass" in c.get("geometry", {}) for c in design.data.get("components", []))
    if uses_v04 and _below(design, "0.4"):
        res.append(CheckResult("T0.version", FAIL,
                               "point_mass geometry needs schema_version \"0.4\"",
                               "schema/plane.schema.json"))
    if any(a.get("kinematic_link") for a in design.data.get("attachments", [])) and _below(design, "0.4"):
        res.append(CheckResult("T0.version", FAIL,
                               "attachment kinematic_link needs schema_version \"0.4\"",
                               "schema/plane.schema.json"))
    uses_planform = [c["id"] for c in design.data.get("components", []) if "planform" in c]
    if uses_planform and _below(design, "0.4"):
        res.append(CheckResult("T0.version", FAIL,
                               "component planform needs schema_version \"0.4\"",
                               "schema/plane.schema.json"))
    if any("rating_basis" in a for a in design.data.get("attachments", [])) and _below(design, "0.4"):
        res.append(CheckResult("T0.version", FAIL,
                               "attachment rating_basis needs schema_version \"0.4\"",
                               "schema/plane.schema.json"))
    d = design.data
    v1 = [n for n, used in (("files", "files" in d), ("bom", "bom" in d), ("wiring", "wiring" in d),
                            ("mechanisms", "mechanisms" in d), ("transport", "transport" in d),
                            ("assembly", "assembly" in d),
                            ("components[].provenance", any("provenance" in c for c in d.get("components", []))),
                            ("attachments[].connection/seat", any("connection" in a or "seat" in a for a in d.get("attachments", []))),
                            ("requirements.transport_box_mm", "transport_box_mm" in d.get("requirements", {})),
                            ("mission", "mission" in d),
                            ("D21 fields (components[].battery, propulsion.max_current_a, propulsion.prop_diameter_mm, "
                             "flight.cruise_ld, flight.transition_speed_mps)",
                             any("battery" in c or any(k in c.get("propulsion", {}) for k in ("max_current_a", "prop_diameter_mm"))
                                 for c in d.get("components", []))
                             or any(k in d.get("flight", {}) for k in ("cruise_ld", "transition_speed_mps"))))
          if used]
    if v1 and _below(design, "1.0"):
        res.append(CheckResult("T0.version", FAIL, ", ".join(v1) + " need schema_version \"1.0\"",
                               "schema/plane.schema.json"))
    v11 = [k for k in ("spin", "torque_per_thrust_m", "torque_per_thrust_m_source")
           if any(k in c.get("propulsion", {}) for c in d.get("components", []))]
    if v11 and _below(design, "1.1"):
        res.append(CheckResult("T0.version", FAIL, ", ".join(f"propulsion.{k}" for k in v11) + " need schema_version \"1.1\"",
                               "schema/plane.schema.json"))
    res.extend(_tier0_v12(design))
    res.extend(_tier0_v13(design))
    both = [c["id"] for c in design.data.get("components", [])
            if "planform" in c and "lifting_surface" in c.get("geometry", {})]
    if both:
        res.append(CheckResult("T0.version", FAIL,
                               "planform is for components whose geometry is not a lifting_surface (would count the wing twice): "
                               + ", ".join(both), "schema/plane.schema.json"))
    ids = [c["id"] for c in design.components]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        res.append(CheckResult("T0.unique_ids", FAIL, f"duplicate component ids: {sorted(dupes)}",
                               "schema/plane.schema.json", {"parts": sorted(dupes)}))
    known = set(ids)
    bad = [a for a in design.data.get("attachments", []) if a["parent"] not in known or a["child"] not in known]
    if bad:
        res.append(CheckResult("T0.attachment_refs", FAIL,
                               "attachments reference unknown components: " +
                               ", ".join(f"{a['parent']}->{a['child']}" for a in bad),
                               "schema/plane.schema.json",
                               {"joint": [f"{a['parent']}->{a['child']}" for a in bad]}))
    if design.data.get("root") not in known:
        res.append(CheckResult("T0.root", FAIL, f"root '{design.data.get('root')}' is not a component",
                               "schema/plane.schema.json", {"parts": [str(design.data.get("root"))]}))
    if "mission" in d and not errors:
        m = d["mission"]
        res.append(CheckResult("T0.mission", PASS, f"mission: {m['name']} (profile {m['profile']})",
                               "schema/plane.schema.json"))
    for r in res:
        if r.check_id == "T0.version" and r.status == FAIL and "schema_version" in r.message and "migrate" not in r.message:
            r.message += " (run: plane design migrate <path> --write)"
    return TierReport(0, "schema", res)


# ---------------------------------------------------------------- tier 1
def _overlap_volume(a: list[trimesh.Trimesh], b: list[trimesh.Trimesh]) -> float:
    vol = 0.0
    for pa in a:
        for pb in b:
            lo = np.maximum(pa.bounds[0], pb.bounds[0])
            hi = np.minimum(pa.bounds[1], pb.bounds[1])
            if np.any(hi <= lo):
                continue
            try:
                inter = trimesh.boolean.intersection([pa, pb], engine="manifold")
                vol += abs(inter.volume) if inter is not None and len(inter.faces) else 0.0
            except Exception:
                vol += float(np.prod(hi - lo))  # conservative fallback
    return vol


def _min_distance(a: list[trimesh.Trimesh], b: list[trimesh.Trimesh], stop_at: float = -1.0) -> float:
    best = math.inf
    for pa in a:
        for pb in b:
            pts_a = trimesh.sample.sample_surface(pa, 400, seed=1)[0] if len(pa.faces) else pa.vertices
            pts_b = trimesh.sample.sample_surface(pb, 400, seed=1)[0] if len(pb.faces) else pb.vertices
            pts_a = np.vstack([pts_a, pa.vertices])
            pts_b = np.vstack([pts_b, pb.vertices])
            best = min(best, float(np.min(np.abs(trimesh.proximity.signed_distance(pb, pts_a)))))
            if best <= stop_at:
                return best
            best = min(best, float(np.min(np.abs(trimesh.proximity.signed_distance(pa, pts_b)))))
            if best <= stop_at:
                return best
    return best


def _point_distance(parts: list[trimesh.Trimesh], p) -> float:
    """0 if p is inside any part, else distance to the nearest surface."""
    best = math.inf
    for m in parts:
        sd = float(trimesh.proximity.signed_distance(m, np.array([p]))[0])  # >0 inside
        best = min(best, 0.0 if sd >= 0 else -sd)
    return best


class _PairCache:
    """Overlap volume and gap for component pairs. A pair that does not move relative to itself between two
    articulated configurations (both parts carry the same transform, e.g. both static) has exactly the result it
    had in the first configuration, so only pairs with relative motion are recomputed in a pose."""

    def __init__(self):
        self.ov: dict[tuple[str, str], float] = {}
        self.dist: dict[tuple[str, str], float] = {}
        self.loc: dict[str, CheckResult] = {}

    @staticmethod
    def _key(a: str, b: str) -> tuple[str, str]:
        return (a, b) if a <= b else (b, a)

    def overlap(self, meshes, tf, a: str, b: str) -> float:
        static = bool(np.allclose(tf[a], tf[b]))
        key = self._key(a, b)
        if static and key in self.ov:
            return self.ov[key]
        v = _overlap_volume(meshes[a], meshes[b])
        if static:
            self.ov[key] = v
        return v

    def gap(self, meshes, tf, a: str, b: str, stop_at: float = -1.0) -> float:
        static = bool(np.allclose(tf[a], tf[b]))
        key = self._key(a, b)
        if static and key in self.dist:
            return self.dist[key]
        v = _min_distance(meshes[a], meshes[b], stop_at)
        if static:
            self.dist[key] = v
        return v


def _broad_phase(meshes: dict[str, list[trimesh.Trimesh]]) -> list[tuple[str, str]]:
    """Pairs of components whose axis-aligned boxes overlap (sort and sweep along x). Only these can clip: the exact
    boolean intersection runs on them and on nothing else (104 parts = 5356 pairs, a few hundred candidates)."""
    ids = [i for i in meshes if meshes[i]]
    lo = {i: np.min([p.bounds[0] for p in meshes[i]], axis=0) for i in ids}
    hi = {i: np.max([p.bounds[1] for p in meshes[i]], axis=0) for i in ids}
    order = sorted(ids, key=lambda i: lo[i][0])
    active: list[str] = []
    pairs = []
    for b in order:
        active = [a for a in active if hi[a][0] > lo[b][0]]
        for a in active:
            if np.all(lo[a] < hi[b]) and np.all(lo[b] < hi[a]):
                pairs.append((a, b))
        active.append(b)
    return pairs


def _fmt_deg(x: float) -> str:
    return f"{x:g}\u00b0"


def _configurations(design: Design, sweep_step_deg: float) -> list[tuple[str, dict[str, float]]]:
    """Extra articulated configurations (beyond 0 deg everywhere) tier 1 must check, deduplicated.
    Each named pose: all joints at that pose if every joint defines it, else each defining joint swept alone.
    Then both range endpoints of each joint, swept alone with the others at 0.
    Then every sweep_step_deg step across each joint's range (min, min+step, ... max), others at 0."""
    joints = [a for a in articulated_attachments(design) if a["articulation"].get("type") != "continuous"]
    if not joints:
        return []
    if sweep_step_deg <= 0:
        raise ValueError("articulation_sweep_step_deg must be positive")
    labels = [att_label(a) for a in joints]
    seen = {tuple(0.0 for _ in joints)}
    out: list[tuple[str, dict[str, float]]] = []

    def add(name: str, ang: dict[str, float]):
        key = tuple(float(ang.get(l, 0.0)) for l in labels)
        if key in seen:
            return
        seen.add(key)
        out.append((name, {l: float(ang.get(l, 0.0)) for l in labels}))

    names = []
    for a in joints:
        for n in a["articulation"].get("poses", {}):
            if n not in names:
                names.append(n)
    for n in names:
        if all(n in a["articulation"].get("poses", {}) for a in joints):
            ang = {att_label(a): a["articulation"]["poses"][n] for a in joints}
            vals = sorted(set(ang.values()))
            shown = _fmt_deg(vals[0]) if len(vals) == 1 else ", ".join(f"{l} {_fmt_deg(v)}" for l, v in ang.items())
            add(f"pose {n} ({shown})", ang)
        else:
            for a in joints:
                if n in a["articulation"].get("poses", {}):
                    v = a["articulation"]["poses"][n]
                    add(f"pose {n} ({att_label(a)} {_fmt_deg(v)})", {att_label(a): v})
    for a in joints:
        lo, hi = a["articulation"]["range_deg"]
        add(f"range min of {att_label(a)} ({_fmt_deg(lo)})", {att_label(a): lo})
        add(f"range max of {att_label(a)} ({_fmt_deg(hi)})", {att_label(a): hi})
    for a in joints:
        label = att_label(a)
        lo, hi = a["articulation"]["range_deg"]
        steps = []
        k = 0
        while lo + k * sweep_step_deg <= hi + 1e-9:
            steps.append(lo + k * sweep_step_deg)
            k += 1
        if not steps or abs(steps[-1] - hi) > 1e-9:
            steps.append(hi)
        for v in steps:
            add(f"sweep {label} {_fmt_deg(v)}", {label: v})
    return out


def _articulation_checks(design: Design, std: dict, meshes: dict) -> list[CheckResult]:
    tol = std["geometry"]["attach_tolerance_mm"]["value"]
    res: list[CheckResult] = []
    for a in articulated_attachments(design):
        label, art = att_label(a), a["articulation"]
        continuous = art.get("type") == "continuous"
        problems = []
        if not continuous:
            lo, hi = art["range_deg"]
            if lo > hi:
                problems.append(f"range_deg [{lo}, {hi}] is reversed")
        if float(np.linalg.norm(art["axis"])) < 1e-9:
            problems.append("axis is the zero vector")
        for n, ang in ({} if continuous else art.get("poses", {})).items():
            if not lo <= ang <= hi:
                problems.append(f"pose {n} ({_fmt_deg(ang)}) is outside range [{_fmt_deg(lo)}, {_fmt_deg(hi)}]")
        if a["parent"] in downstream_ids(design, a):
            problems.append("joint lies in a loop of attachments, so the child side is not separable")
        dp = _point_distance(meshes[a["parent"]], art["pivot"])
        dc = _point_distance(meshes[a["child"]], art["pivot"])
        if max(dp, dc) > tol:
            problems.append(f"pivot is {dp:.1f} mm from {a['parent']} and {dc:.1f} mm from {a['child']} at 0\u00b0 (tolerance {tol} mm)")
        if problems:
            res.append(CheckResult("T1.articulation", FAIL, f"{label}: " + "; ".join(problems), STD + "attach_tolerance_mm",
                                   {"joint": label}))
        elif continuous:
            res.append(CheckResult("T1.articulation", PASS, f"{label}: continuous, pivot on both parts",
                                   STD + "attach_tolerance_mm"))
        else:
            res.append(CheckResult("T1.articulation", PASS,
                                   f"{label}: revolute, range [{_fmt_deg(lo)}, {_fmt_deg(hi)}], poses "
                                   f"{ {k: _fmt_deg(v) for k, v in art.get('poses', {}).items()} }, pivot on both parts",
                                   STD + "attach_tolerance_mm"))
    flight = design.data.get("flight", {})
    known = {n for a in articulated_attachments(design) for n in a["articulation"].get("poses", {})}
    for key in ("hover_pose", "cruise_pose"):
        if key in flight and flight[key] not in known:
            res.append(CheckResult("T1.articulation", FAIL, f"flight.{key} '{flight[key]}' is not a pose of any articulated joint",
                                   "schema/plane.schema.json", {"pose": str(flight[key])}))
    return res


PROP_CHAIN_METHODS = ("bolted", "press-fit")   # joints an adapter may use between motor and propeller
PROP_CHAIN_TYPES = ("other", "structure")      # component types an adapter may be


def _motor_prop_path(design: Design, motor: str, atts: list[dict], max_intermediate: int) -> list[str] | None:
    """Component ids from `motor` to a propeller: a direct attachment (any method), or a chain through at most
    `max_intermediate` parts (standards prop_chain_max_intermediate_parts) of type other/structure where every joint is bolted or press-fit.
    None if there is no such path. Breadth-first, so the shortest chain is reported."""
    nbrs = defaultdict(list)
    for a in atts:
        nbrs[a["parent"]].append((a["child"], a["method"]))
        nbrs[a["child"]].append((a["parent"], a["method"]))
    queue = deque([([motor], [])])
    while queue:
        path, methods = queue.popleft()
        for nxt, method in nbrs[path[-1]]:
            if nxt in path:
                continue
            new_path, new_methods = path + [nxt], methods + [method]
            if design.component(nxt)["type"] == "propeller":
                if len(new_path) == 2 or all(m in PROP_CHAIN_METHODS for m in new_methods):
                    return new_path
                continue
            if (design.component(nxt)["type"] in PROP_CHAIN_TYPES and method in PROP_CHAIN_METHODS
                    and len(new_path) - 1 <= max_intermediate):
                queue.append((new_path, new_methods))
    return None


def _kinematic_link_row(unchecked: list[tuple[str, str]]) -> CheckResult:
    ids = sorted({i for pair in unchecked for i in pair})
    shown = ", ".join(ids[:6]) + (", …" if len(ids) > 6 else "")
    return CheckResult("T1.kinematic_link", SKIP,
                       f"{len(unchecked)} pair(s) not checked — linkage path not modelled: {shown}",
                       "schema/plane.schema.json",
                       {"unchecked_pairs": [f"{a_} & {b_}" for a_, b_ in unchecked], "parts": ids})


def _contact_and_clash_checks(design: Design, std: dict, meshes: dict, tf: dict, atts: list[dict],
                              cache: _PairCache | None = None, only: set[str] | None = None,
                              posed_rods: frozenset = frozenset(), skip_pair=None) -> list[CheckResult]:
    """Attachment contact / overlap / containment, motor-prop pairing and interference for ONE configuration.
    `meshes` holds solid components only (point masses, schema 0.4, are absent); `cache` shares results between
    configurations (see _PairCache)."""
    cache = cache or _PairCache()
    tf = {**{cid: np.eye(4) for cid in meshes}, **tf}
    g = std["geometry"]
    tol = g["attach_tolerance_mm"]["value"]
    max_int = g["interference_max_mm3"]["value"]
    max_frac = g["glued_overlap_max_fraction"]["value"]
    chain_max = g["prop_chain_max_intermediate_parts"]["value"]
    embed_frac = g["embed_max_fraction_of_child"]["value"]
    contain_min = g["containment_min_fraction"]["value"]
    res: list[CheckResult] = []
    adj = defaultdict(set)
    for a in atts:
        adj[a["parent"]].add(a["child"]); adj[a["child"]].add(a["parent"])

    # each attachment: parts actually touch, joint point on both, overlap sane
    attached_pairs = set()
    for a in atts:
        p, c = a["parent"], a["child"]
        attached_pairs.add(frozenset((p, c)))
        if only is not None and p not in only and c not in only:
            continue
        if skip_pair and skip_pair(p, c):
            continue
        label = a.get("id") or f"{p}->{c}"
        ptype, ctype = design.component(p)["type"], design.component(c)["type"]
        embed = a.get("embed_ok", False)
        if p not in meshes or c not in meshes:  # an end is a point mass: no extent to touch or overlap
            res.append(CheckResult("T1.attachment", PASS, f"{label}: {a['method']} joint to a point mass "
                                   f"({p if p not in meshes else c}): no contact or location check",
                                   STD + "attach_tolerance_mm"))
            continue
        if embed and "propeller" in (ptype, ctype):
            res.append(CheckResult("T1.attachment_overlap", FAIL,
                                   f"{label}: a propeller can never be an embed_ok joint (its swept disc must not pass into a part)",
                                   STD + "embed_max_fraction_of_child", {"joint": label}))
            continue
        ov = cache.overlap(meshes, tf, p, c)
        if ov <= 0:
            d = cache.gap(meshes, tf, p, c, tol)
            if d > tol:
                res.append(CheckResult("T1.attachment_contact", FAIL,
                                       f"{label}: parts are {d:.1f} mm apart (tolerance {tol} mm)",
                                       STD + "attach_tolerance_mm", {"gap_mm": round(d, 2), "joint": label}))
                continue
        elif embed:
            child_vol = sum(x.volume for x in meshes[c])
            frac = ov / child_vol if child_vol else 1.0
            # Over the limit is allowed only if the child is geometrically inside the parent (a bay);
            # a part poking through its parent never is. `type` is never consulted.
            if frac > embed_frac and frac < contain_min:
                res.append(CheckResult("T1.attachment_overlap", FAIL,
                                       f"{label}: embed_ok joint overlaps {frac:.0%} of the child {c} "
                                       f"(limit {embed_frac:.0%} unless the child is >= {contain_min:.0%} inside the parent)",
                                       STD + "embed_max_fraction_of_child", {"overlap_fraction_of_child": round(frac, 3), "joint": label}))
                continue
        else:
            smaller = min(sum(x.volume for x in meshes[p]), sum(x.volume for x in meshes[c]))
            frac = ov / smaller if smaller else 0
            if frac > max_frac:
                res.append(CheckResult("T1.attachment_overlap", FAIL,
                                       f"{label}: parts overlap {frac:.0%} of the smaller part; set embed_ok if intended",
                                       STD + "glued_overlap_max_fraction", {"overlap_fraction": round(frac, 3), "joint": label}))
                continue
        loc = a.get("location")
        if loc is None:
            res.append(CheckResult("T1.attachment_location", FAIL, f"{label}: no joint location given",
                                   "schema/plane.schema.json", {"joint": label}))
            continue
        # a non-articulated joint whose two ends carry the same transform has the static result: reuse it
        same_motion = (not a.get("articulation")) and bool(np.allclose(tf[p], tf[c]))
        if same_motion and label in cache.loc:
            res.append(cache.loc[label])
            continue
        if a.get("articulation"):
            loc = a["articulation"]["pivot"]  # the pivot is the one point that does not move with the joint
        elif not np.allclose(tf[c], np.eye(4)):
            loc = (tf[c] @ np.append(np.array(loc, dtype=float), 1.0))[:3]
        dp, dc = _point_distance(meshes[p], loc), _point_distance(meshes[c], loc)
        if max(dp, dc) > tol:
            r = CheckResult("T1.attachment_location", FAIL,
                            f"{label}: joint point is {dp:.1f} mm from {p} and {dc:.1f} mm from {c}",
                            STD + "attach_tolerance_mm", {"joint": label})
        else:
            r = CheckResult("T1.attachment", PASS, f"{label}: {a['method']} joint OK",
                            STD + "attach_tolerance_mm")
        if same_motion:
            cache.loc[label] = r
        res.append(r)

    # every motor must drive an attached propeller (so a mislabelled prop leaves its motor prop-less)
    for comp in ([] if only is not None else design.components):
        if "propulsion" not in comp:
            continue
        path = _motor_prop_path(design, comp["id"], atts, chain_max)
        if path is None:
            res.append(CheckResult("T1.motor_has_prop", FAIL,
                                   f"{comp['id']}: has a propulsion block but no propeller attached directly or through "
                                   f"up to {chain_max} bolted or press-fit other/structure parts",
                                   STD + "prop_chain_max_intermediate_parts", {"component": comp["id"]}))
        elif len(path) == 2:
            res.append(CheckResult("T1.motor_has_prop", PASS, f"{comp['id']}: drives an attached propeller",
                                   STD + "prop_chain_max_intermediate_parts"))
        else:
            res.append(CheckResult("T1.motor_has_prop", PASS,
                                   f"{' -> '.join(path)}: drives its propeller through an adapter chain",
                                   STD + "prop_chain_max_intermediate_parts", {"path": path}))

    # interference between non-attached parts (broad phase first: only boxes that overlap get the exact boolean)
    # kinematic_link children are moved by a linkage the schema does not model: a pair of one such child and a
    # part moved by this configuration is not checked here, and is reported once as a WARN (never silently dropped);
    # a child posed by the four-bar solve (posed_rods) is checked like any other part
    linked = {a["child"] for a in atts if a.get("kinematic_link")} - set(posed_rods)
    moved = {cid for cid in meshes if not np.allclose(tf[cid], np.eye(4))}
    unchecked = []
    clashes = []
    for a_, b_ in _broad_phase(meshes):
        if frozenset((a_, b_)) in attached_pairs:
            continue
        if only is not None and a_ not in only and b_ not in only:
            continue
        if skip_pair and skip_pair(a_, b_):
            continue
        if (a_ in linked and b_ in moved) or (b_ in linked and a_ in moved):
            unchecked.append((a_, b_))
            continue
        v = cache.overlap(meshes, tf, a_, b_)
        if v > max_int:
            clashes.append((a_, b_, v))
    clashes.sort()
    for a_, b_, v in clashes:
        kind = "prop strike" if "propeller" in (design.component(a_)["type"], design.component(b_)["type"]) else "clipping"
        res.append(CheckResult("T1.interference", FAIL, f"{kind}: {a_} and {b_} overlap {v:.0f} mm^3",
                               STD + "interference_max_mm3", {"pair": [a_, b_], "volume_mm3": round(v, 1)}))
    if not clashes:
        res.append(CheckResult("T1.interference", PASS, "no clipping between unattached parts",
                               STD + "interference_max_mm3"))
    if unchecked:
        res.append(_kinematic_link_row(unchecked))
    return res


def _inside(parts: list[trimesh.Trimesh], p) -> bool:
    """True if p lies strictly inside one of the parts (a point on the surface does not count)."""
    return any(float(trimesh.proximity.signed_distance(m, np.array([p]))[0]) > 1e-6 for m in parts)


def _point_mass_checks(design: Design, std: dict, meshes: dict, atts: list[dict]) -> list[CheckResult]:
    """Schema 0.4 point_mass placement.
    Strict (default): (i) at its position (+cg_offset) it lies inside, or within attach_tolerance_mm of, a part it is
    attached to that has geometry.
    Distributed (distributed: true, type other only, with a reason): (i) it lies inside the envelope (convex hull of all
    non-propeller geometry), within attach_tolerance_mm, and its mass is capped per item and in total.
    Both: (ii) it is not inside any propeller's geometry (the prop disc).
    Static configuration only: a point mass on an articulated part is not posed."""
    tol = std["geometry"]["attach_tolerance_mm"]["value"]
    lim_each = std["geometry"]["distributed_mass_max_fraction_each"]["value"]
    lim_total = std["geometry"]["distributed_mass_max_fraction_total"]["value"]
    total_g = sum(c["mass_g"] for c in design.components)
    props = [c["id"] for c in design.components if c["type"] == "propeller" and c["id"] in meshes]
    res: list[CheckResult] = []
    envelope = None  # convex hull of all non-propeller geometry, built once if a distributed mass needs it
    dist_g = 0.0
    dist_ids: list[str] = []
    for pm in design.components:
        if not is_point_mass(pm):
            continue
        cid = pm["id"]
        p = np.array(pm["position"], dtype=float) + np.array(pm.get("cg_offset", [0, 0, 0]), dtype=float)
        at = f"({p[0]:.1f}, {p[1]:.1f}, {p[2]:.1f}) mm"
        distributed = bool(pm["geometry"]["point_mass"].get("distributed", False))
        problems: list[str] = []
        extra: list[CheckResult] = []
        hosts = sorted({a["child"] if a["parent"] == cid else a["parent"] for a in atts if cid in (a["parent"], a["child"])}
                       & set(meshes))
        if distributed:
            dist_g += pm["mass_g"]
            dist_ids.append(cid)
            if pm["type"] != "other":
                extra.append(CheckResult("T1.point_mass_location", FAIL,
                                         f"{cid}: distributed point masses are only for type other (lumped hardware, harness); "
                                         f"{pm['type']} parts must be modelled with geometry",
                                         STD + "distributed_mass_max_fraction_each", {"component": cid}))
            share = pm["mass_g"] / total_g
            if share > lim_each:
                extra.append(CheckResult("T1.point_mass_location", FAIL,
                                         f"{cid}: {pm['mass_g']:.1f} g is {share:.1%} of the {total_g:.0f} g aircraft; "
                                         f"a distributed point mass may carry at most {lim_each:.0%}",
                                         STD + "distributed_mass_max_fraction_each", {"component": cid}))
            if envelope is None:
                pts = np.vstack([m.vertices for k in meshes if k not in props for m in meshes[k]])
                envelope = [trimesh.convex.convex_hull(pts)]
            d = _point_distance(envelope, p)
            if d > tol:
                problems.append(f"{cid} at {at} lies outside the aircraft's envelope by {d:.1f} mm "
                                f"(distributed mass must lie inside the convex hull of the geometry; tolerance {tol} mm)")
        elif not hosts:
            problems.append(f"{cid} at {at} has no attached part with geometry to sit on")
        else:
            d = min(_point_distance(meshes[h], p) for h in hosts)
            if d > tol:
                problems.append(f"{cid} at {at} is {d:.1f} mm from every part it is attached to "
                                f"({', '.join(hosts)}; tolerance {tol} mm)")
        for pid in props:
            if _inside(meshes[pid], p):
                problems.append(f"{cid} at {at} lies inside the prop disc of {pid}")
        if problems:
            res += [CheckResult("T1.point_mass_location", FAIL, m, STD + "attach_tolerance_mm", {"component": cid})
                    for m in problems]
        elif distributed:
            res.append(CheckResult("T1.point_mass_location", PASS,
                                   f"{cid} at {at}: distributed mass inside the aircraft's envelope, outside every prop disc",
                                   STD + "attach_tolerance_mm"))
        else:
            res.append(CheckResult("T1.point_mass_location", PASS,
                                   f"{cid} at {at}: on or within {tol} mm of an attached part, outside every prop disc",
                                   STD + "attach_tolerance_mm"))
        res += extra
    if dist_g / total_g > lim_total:
        res.append(CheckResult("T1.point_mass_location", FAIL,
                               f"distributed point masses together carry {dist_g:.1f} g ({dist_g / total_g:.1%} of the "
                               f"{total_g:.0f} g aircraft); the limit is {lim_total:.0%}",
                               STD + "distributed_mass_max_fraction_total", {"parts": dist_ids}))
    return res


def _pocket_checks(design: Design, std: dict, meshes: dict, cache: _PairCache) -> list[CheckResult]:
    """T1.pocket: a part a wing_panel is cut for (or attached to) must not sit in the wing's uncut core."""
    from .geom.resolve import is_generated
    limit = std["geometry"]["interference_max_mm3"]["value"]
    tf = {cid: np.eye(4) for cid in meshes}
    atts = design.data.get("attachments", [])
    out: list[CheckResult] = []
    for w in design.components:
        wid = w["id"]
        g = w.get("geometry")
        if not is_generated(w) or g["generator"] != "wing_panel" or wid not in meshes:
            continue
        cut_files = (g.get("params") or {}).get("cut_files") or []
        if not cut_files:
            continue
        linked = {a["child"] if a["parent"] == wid else a["parent"] for a in atts if wid in (a["parent"], a["child"])}
        fails = []
        for c in sorted(design.components, key=lambda x: x["id"]):
            cid = c["id"]
            if cid == wid or cid not in meshes or is_generated(c):
                continue
            mg = c.get("geometry")
            listed = isinstance(mg, dict) and isinstance(mg.get("mesh"), dict) and mg["mesh"].get("file") in cut_files
            if not listed and cid not in linked:
                continue
            v = cache.overlap(meshes, tf, wid, cid)
            if v > limit:
                msg = (f"{cid}: {v:.0f} mm^3 of it sits in uncut core of {wid}; its pocket is not cut where the part is now"
                       if listed else
                       f"{cid}: {v:.0f} mm^3 of it sits in uncut core of {wid}; it is attached to {wid} but its mesh file "
                       f"is not in {wid}'s cut_files")
                fails.append(CheckResult("T1.pocket", FAIL, msg, STD + "interference_max_mm3",
                                         {"part": cid, "core": wid, "volume_mm3": round(v, 1), "listed": bool(listed)}))
        out += fails or [CheckResult("T1.pocket", PASS, f"{wid}: no part it is cut for or attached to sits in uncut core",
                                     STD + "interference_max_mm3")]
    return out


def interference_rows(design: Design, std: dict, only: set[str] | None = None,
                      skip_pair=None) -> list[CheckResult]:
    """FAIL rows of the neutral-pose contact, overlap and interference checks (tier 1, no articulation poses), restricted to parts in `only`."""
    all_ids = [c["id"] for c in design.components]
    meshes = {c["id"]: component_parts(c, design.base_dir) for c in design.components if not is_point_mass(c)}
    atts = design.data.get("attachments", [])
    identity = {cid: np.eye(4) for cid in all_ids}
    res = _contact_and_clash_checks(design, std, meshes, identity, atts, _PairCache(), only=only, skip_pair=skip_pair)
    return [r for r in res if r.status == FAIL]


def _floating_rows(design: Design, meshes: dict, std: dict, cache: _PairCache | None = None) -> list[CheckResult]:
    """U13.4: WARN for a part whose geometry touches no other part (within attach_tolerance_mm)."""
    tol = std["geometry"]["attach_tolerance_mm"]["value"]
    boxes = {}
    for c, ps in meshes.items():
        if ps:
            bs = np.array([p.bounds for p in ps])
            boxes[c] = (bs[:, 0, :].min(axis=0), bs[:, 1, :].max(axis=0))
    cache = cache or _PairCache()
    tf = {c: np.eye(4) for c in meshes}
    out: list[CheckResult] = []
    for c in [x["id"] for x in design.components]:
        if c not in boxes:
            continue
        lo, hi = boxes[c]
        gaps = {o: float(np.linalg.norm(np.maximum(0.0, np.maximum(boxes[o][0] - hi, lo - boxes[o][1]))))
                for o in sorted(boxes) if o != c}
        cands = [o for o, g in sorted(gaps.items(), key=lambda kv: (kv[1], kv[0])) if np.all(boxes[o][0] <= hi + tol) and
                 np.all(boxes[o][1] >= lo - tol)]
        if any(cache.overlap(meshes, tf, c, o) > 0 for o in cands) or \
                any(cache.gap(meshes, tf, c, o, tol) <= tol for o in cands):
            continue
        if gaps:
            n = min(gaps, key=lambda o: (gaps[o], o))
            d = cache.gap(meshes, tf, c, n)
            at, gap = f"{d:.1f} mm", round(d, 3)
        else:
            n, at, gap = "none", "no other part", None
        out.append(CheckResult(f"T1.floating.{c}", WARN,
                               f"{c} touches no other part (nearest: {n} at {at}; tolerance {tol} mm)",
                               STD + "attach_tolerance_mm", {"part": c, "nearest": n, "gap_mm": gap}))
    return out


def tier1_geometry(design: Design, std: dict) -> TierReport:
    all_ids = [c["id"] for c in design.components]
    # point masses (schema 0.4) have no mesh: they count for connectivity and mass, not for any geometry check
    meshes = {c["id"]: component_parts(c, design.base_dir) for c in design.components if not is_point_mass(c)}
    atts = design.data.get("attachments", [])
    res: list[CheckResult] = []

    # watertight geometry
    leaky = [cid for cid, ps in meshes.items() if not all(p.is_watertight for p in ps)]
    res.append(CheckResult("T1.watertight", FAIL if leaky else PASS,
                           f"non-watertight: {leaky}" if leaky else "all component meshes are closed",
                           STD + "interference_max_mm3", {"parts": leaky}))

    # connectivity
    adj = defaultdict(set)
    for a in atts:
        adj[a["parent"]].add(a["child"]); adj[a["child"]].add(a["parent"])
    root = design.data["root"]
    seen, q = {root}, deque([root])
    while q:
        for n in adj[q.popleft()]:
            if n not in seen:
                seen.add(n); q.append(n)
    loose = sorted(set(all_ids) - seen)
    res.append(CheckResult("T1.connectivity", FAIL if loose else PASS,
                           f"not attached to '{root}' (would fall off): {loose}" if loose
                           else f"all {len(all_ids)} components connect to '{root}'",
                           STD + "attach_tolerance_mm", {"parts": loose}))
    from .gates.interfaces import connection_known_results   # U1.6: only when an attachment names a connection
    res += connection_known_results(design)

    identity = {cid: np.eye(4) for cid in all_ids}
    cache = _PairCache()
    if NEEDS["conventional"](design.data["morphology"]):
        res += _floating_rows(design, meshes, std, cache)
    res += _contact_and_clash_checks(design, std, meshes, identity, atts, cache)
    res += _pocket_checks(design, std, meshes, cache)
    res += _point_mass_checks(design, std, meshes, atts)

    # articulated joints: the same contact / overlap / interference checks in every configuration
    if articulated_attachments(design):
        res += _articulation_checks(design, std, meshes)
        for name, ang in _configurations(design, std["geometry"]["articulation_sweep_step_deg"]["value"]):
            from .gates.mechanisms import consistent_four_bar_pose
            ang, ov = consistent_four_bar_pose(design, ang)
            pm = {cid: ps for cid, ps in posed_component_parts(design, ang, ov).items() if cid in meshes}
            tf = pose_transforms(design, ang, ov)
            sub = _contact_and_clash_checks(design, std, pm, tf, atts, cache, posed_rods=frozenset(ov))
            static_fails = {(r.check_id, r.message) for r in res if r.status == FAIL}
            # a failure that is already in the static results is not pose-specific: report it once
            fails = [r for r in sub if r.status == FAIL and (r.check_id, r.message) not in static_fails]
            for r in fails:
                r.message = f"{name}: {r.message}"
                r.data = {**r.data, "pose": name}
            res += fails
            for r in sub:
                if r.status in (WARN, SKIP):
                    r.message = f"{name}: {r.message}"
                    r.data = {**r.data, "pose": name}
                    res.append(r)
            if not fails and not any(r.status == SKIP for r in sub):
                res.append(CheckResult("T1.pose", PASS,
                                       f"{name}: attachments, overlap and interference all OK",
                                       STD + "interference_max_mm3", {"pose": name}))
    return TierReport(1, "geometry", res)


# ---------------------------------------------------------------- hover thrust
def _hover_up(design: Design) -> np.ndarray:
    """'Up' in the body frame for hover. A declared hover_pose uses the posed thrust axes with body +z up;
    a tailsitter hovers nose-up (-x); anything else is body +z."""
    if design.data.get("flight", {}).get("hover_pose"):
        return np.array([0.0, 0.0, 1.0])
    if design.data["morphology"].get("vtol_method") == "tailsitter":
        return np.array([-1.0, 0.0, 0.0])
    return np.array([0.0, 0.0, 1.0])


def _upward_lift(design: Design, tf: dict[str, np.ndarray], up: np.ndarray) -> list[tuple[dict, np.ndarray]]:
    """For each lift motor (role lift or both): (motor, upward thrust vector in N). Only the component of
    the thrust along `up` counts: max(0, dot(unit_axis, up)) * max_thrust_n, directed along `up`."""
    out = []
    for m in design.components:
        if m["type"] != "motor" or m["propulsion"].get("role", "both") not in ("lift", "both"):
            continue
        t = thrust_n(m)
        if t is None:  # pending: callers skip before this; never multiply the text
            continue
        ax = tf[m["id"]][:3, :3] @ np.array(m["propulsion"]["axis"], dtype=float)
        ax = ax / np.linalg.norm(ax)
        out.append((m, up * max(0.0, float(np.dot(ax, up))) * t))
    return out


# ---------------------------------------------------------------- tier 2
def _subtree_mass(design: Design, parent: str, child: str) -> float:
    """Mass on the child side if the parent-child joint were cut."""
    adj = defaultdict(set)
    for a in design.data.get("attachments", []):
        adj[a["parent"]].add(a["child"]); adj[a["child"]].add(a["parent"])
    seen, q = {child}, deque([child])
    while q:
        n = q.popleft()
        for m in adj[n]:
            if m not in seen and not (n == child and m == parent):
                seen.add(m); q.append(m)
    if parent in seen:  # joint is in a loop: load is shared, use child mass only
        seen = {child}
    return sum(design.component(i)["mass_g"] for i in seen)


def joint_own_rating(a: dict) -> tuple[float | None, str | None]:
    """(rated_load_n, rating_basis) a joint states for itself. A placeholder rating is not a capacity: it comes back as (None, "placeholder")."""
    basis = a.get("rating_basis")
    if basis == "placeholder":
        return None, basis
    return a.get("rated_load_n"), basis


def tier2_physics(design: Design, std: dict, mp: dict) -> TierReport:
    res: list[CheckResult] = []
    n = std["structure"]["landing_load_factor"]["value"] * std["structure"].get("ultimate_factor", {}).get("value", 1.0)
    for a in design.data.get("attachments", []):
        label = a.get("id") or f"{a['parent']}->{a['child']}"
        load = _subtree_mass(design, a["parent"], a["child"]) / 1000 * G * n
        rated, basis = joint_own_rating(a)
        if basis == "placeholder":
            res.append(CheckResult("T2.joint_load", SKIP,
                                   f"{label}: carries {load:.1f} N; rating is a placeholder, not checked",
                                   STD + "landing_load_factor", {"load_n": round(load, 2), "joint": label}))
            continue
        if rated is None:
            res.append(CheckResult("T2.joint_load", FAIL, f"{label}: carries {load:.1f} N at {n}g, no rated_load_n given",
                                   STD + "landing_load_factor", {"load_n": round(load, 2), "joint": label}))
        elif rated < load:
            res.append(CheckResult("T2.joint_load", FAIL, f"{label}: {load:.1f} N at {n}g exceeds rating {rated} N",
                                   STD + "landing_load_factor", {"load_n": round(load, 2), "joint": label}))
        else:
            res.append(CheckResult("T2.joint_load", PASS, f"{label}: {load:.1f} N <= {rated} N",
                                   STD + "landing_load_factor"))

    lift_motors = [c for c in design.components if c["type"] == "motor"
                   and c["propulsion"].get("role", "both") in ("lift", "both")]
    pend_lift = pending_motors(design, ("lift", "both"))
    if design.data["morphology"].get("vtol_method", "none") != "none" and lift_motors and pend_lift:
        res.append(CheckResult("T2.hover_moment", SKIP, f"hover moment not computed: max_thrust_n is pending for {pend_lift}",
                               STD + "hover_moment_pass_ratio", {"pending": pend_lift}))
    elif design.data["morphology"].get("vtol_method", "none") != "none" and lift_motors:
        hover_pose = design.data.get("flight", {}).get("hover_pose")
        h_ang = pose_angles(design, hover_pose)
        if hover_pose:  # CG, motor positions and thrust axes at the hover configuration
            mp = mass_properties(design, h_ang)
        posed = posed_component_parts(design, h_ang)
        h_tf = pose_transforms(design, h_ang)
        cg = np.array(mp["cg_mm"])
        torque = np.zeros(3)
        force = np.zeros(3)
        for m, f in _upward_lift(design, h_tf, _hover_up(design)):
            parts = posed[m["id"]]
            pos = np.mean([p.center_mass for p in parts], axis=0)
            force += f
            torque += np.cross((pos - cg) / 1000, f)
        ag = std["aero"]
        lever = ag["hover_moment_reference_lever_m"]["value"]
        pass_r, fail_r = ag["hover_moment_pass_ratio"]["value"], ag["hover_moment_fail_ratio"]["value"]
        at_pose = f" at pose {hover_pose}" if hover_pose else ""
        if float(np.linalg.norm(force)) < 1e-9:
            res.append(CheckResult("T2.hover_moment", FAIL,
                                   "no lift motor has upward thrust at hover, so the hover moment is undefined" + at_pose,
                                   STD + "hover_moment_pass_ratio"))
        else:
            span_ref = max(1e-6, float(np.linalg.norm(force)) * lever)
            imbalance = float(np.linalg.norm(torque - np.dot(torque, force) / np.dot(force, force) * force))
            ratio = imbalance / span_ref
            status = PASS if ratio < pass_r else WARN if ratio < fail_r else FAIL
            res.append(CheckResult("T2.hover_moment", status,
                                   f"equal-thrust hover moment about CG {imbalance:.2f} N*m "
                                   f"({ratio:.0%} of a {lever * 100:g} cm thrust offset)" + at_pose,
                                   STD + "hover_moment_pass_ratio",
                                   {"moment_nm": round(imbalance, 3)}))
    elif not applicable(design, "T2.hover_moment")[0]:
        res.append(skip_row("T2.hover_moment", applicable(design, "T2.hover_moment")[1],
                            STD + "hover_moment_pass_ratio"))
    return TierReport(2, "physics", res)


# ---------------------------------------------------------------- tier 3
def _articulated_subtree(design: Design, cid: str) -> list[str]:
    """cid plus every component reached from it through attachments that carry articulation (control surfaces),
    recursively, at 0 deg. Plain (non-articulated) children are not included."""
    out, stack = [cid], [cid]
    while stack:
        n = stack.pop()
        for a in design.data.get("attachments", []):
            if a["parent"] == n and a.get("articulation") and a["child"] not in out:
                out.append(a["child"])
                stack.append(a["child"])
    return out


PLANFORM_TYPES = ("wing", "tail_surface")  # the only component types that may declare a planform


def _planform_parts(design: Design, c: dict) -> tuple[list[str], dict[str, list[trimesh.Trimesh]]]:
    """(geometry ids, {id: body-frame meshes}) of a planform component: the component plus its articulated children at 0 deg."""
    geo_ids = _articulated_subtree(design, c["id"])
    return geo_ids, {k: component_parts(_outline_component(design.component(k)), design.base_dir) for k in geo_ids}


def _outline_component(c: dict) -> dict:
    """A generated wing_panel with cut_files is measured without them: they are pockets for parts that sit in it (T1.pocket
    checks each), not outline changes; a swept pocket through both skins would read as detached material."""
    g = c.get("geometry")
    p = g.get("params") if isinstance(g, dict) and g.get("generator") == "wing_panel" else None
    if not isinstance(p, dict) or not p.get("cut_files"):
        return c
    return {**c, "geometry": {**g, "params": {**p, "cut_files": [], "cut_poses": []}}}


SEVERITY = {PASS: 0, WARN: 1, FAIL: 2}


def _planform_checks(design: Design, std: dict) -> list[CheckResult]:
    """Cross-check of the DECLARED planform against the measured geometry. The aero numbers never come from the
    declaration (tier 3 uses the measured strips). One T3.planform_matches_geometry row per planform component, worst status
    of: span direction (FAIL beyond planform_axis_tolerance_deg); declared vs measured area and span (PASS within
    planform_match_tolerance_fraction, WARN up to planform_area_mismatch_fail_fraction, FAIL beyond); detached material
    ignored in a strip (WARN). A planform on a non-lifting type is a FAIL and is not measured."""
    tol = std["aero"]["planform_match_tolerance_fraction"]["value"]
    fail_frac = std["aero"]["planform_area_mismatch_fail_fraction"]["value"]
    axis_tol = std["aero"]["planform_axis_tolerance_deg"]["value"]
    n = std["aero"]["planform_strip_count"]["value"]
    gap = std["geometry"]["strip_gap_tolerance_mm"]["value"]
    ctrl = std["aero"]["control_surface_gap_max_fraction"]["value"]
    crit = STD + "planform_match_tolerance_fraction"
    res: list[CheckResult] = []
    for c in design.components:
        if "planform" not in c:
            continue
        if c["type"] not in PLANFORM_TYPES:
            res.append(CheckResult("T3.planform_matches_geometry", FAIL,
                                   f"{c['id']}: planform declared on a {c['type']}; only wing or tail_surface parts are lifting surfaces",
                                   crit))
            continue
        if is_point_mass(c):
            res.append(CheckResult("T3.planform_matches_geometry", FAIL,
                                   f"{c['id']}: a planform needs geometry to match, and a point mass has none", crit))
            continue
        pf = c["planform"]
        ls = pf["lifting_surface"]
        geo_ids, parts = _planform_parts(design, c)
        scope = f"the geometry of {', '.join(geo_ids)}"
        if not any(parts.values()):
            res.append(CheckResult("T3.planform_matches_geometry", FAIL, f"{c['id']}: no geometry for {scope}", crit))
            continue
        m = strip_planform(parts, c["id"], n=n, gap_tol=gap, control_frac=ctrl)
        found: list[tuple[str, str]] = []  # (status, text)
        # span direction: the declared span (planform local y through its rotation) against the measured span axis
        d = rotation_matrix(pf.get("rotation_deg")) @ np.array([0.0, 1.0, 0.0])
        e = np.array([0.0, 1.0, 0.0]) if m["span_axis"] == "y" else np.array([0.0, 0.0, 1.0])
        ang = math.degrees(math.acos(min(1.0, abs(float(np.dot(d, e))))))
        if ang > axis_tol:
            found.append((FAIL, f"declared span runs {ang:.1f} deg from the measured span (along body {m['span_axis']}); "
                                f"limit {axis_tol:g} deg"))
        mirrored = ls.get("mirrored", True)
        semi = ls["span"] / 2 if mirrored else ls["span"]
        decl_area = semi * (ls["root_chord"] + ls["tip_chord"]) / 2 * (2 if mirrored else 1)
        decl_span = ls["span"]
        da = (m["area_mm2"] - decl_area) / decl_area
        ds = (m["span_mm"] - decl_span) / decl_span
        vals = (f"declared area {decl_area:.0f} mm^2 vs measured {m['area_mm2']:.0f} mm^2 ({da:+.1%}); "
                f"declared span {decl_span:.0f} mm vs measured {m['span_mm']:.0f} mm ({ds:+.1%}); limit {tol:.0%}")
        if m["missing_stations"]:
            vals += f"; {len(m['missing_stations'])} of {n} strips have no geometry"

        def band(x: float) -> str:
            return PASS if abs(x) <= tol else WARN if abs(x) <= fail_frac else FAIL
        if band(da) == FAIL or band(ds) == FAIL:
            what = "lifting areas" if band(da) == FAIL else "spans"
            x = da if band(da) == FAIL else ds
            found.append((FAIL, f"declared and measured {what} disagree by {abs(x):.1%}; check the declared planform and "
                                f"the geometry ({vals}); the aero numbers use the measured geometry"))
        elif band(da) == WARN or band(ds) == WARN:
            found.append((WARN, f"declared planform does not match {scope} ({vals}); the aero numbers use the measured geometry"))
        if m["ignored_strips"]:
            biggest = max(length for _, length in m["ignored_strips"])
            found.append((WARN, f"detached material ignored at {len(m['ignored_strips'])} strips (largest {biggest:g} mm long)"))
        data = {"area_diff": round(da, 4), "span_diff": round(ds, 4), "measured_area_mm2": round(m["area_mm2"], 1),
                "span_axis": m["span_axis"], "ignored_strips": m["ignored_strips"]}
        if not found:
            res.append(CheckResult("T3.planform_matches_geometry", PASS,
                                   f"{c['id']}: declared planform agrees with {scope} ({vals})", crit, data))
        else:
            worst = max((st for st, _ in found), key=lambda st: SEVERITY[st])
            res.append(CheckResult("T3.planform_matches_geometry", worst,
                                   f"{c['id']}: " + "; ".join(t for _, t in found), crit, data | {"component": c["id"]}))
    return res


def tier3_aero(design: Design, std: dict, mp: dict) -> TierReport:
    a = std["aero"]
    res: list[CheckResult] = []
    res += _planform_checks(design, std)  # reported even if a later aero check fails
    req = design.data.get("requirements", {})
    flight = design.data.get("flight", {})
    mass = mp["mass_g"]
    weight_n = mass / 1000 * G
    if "mtow_g" in req:
        res.append(CheckResult("T3.mass", PASS if mass <= req["mtow_g"] else FAIL,
                               f"{mass:.0f} g vs MTOW {req['mtow_g']} g", "requirements.mtow_g",
                               {"band": "above" if mass > req["mtow_g"] else "within"}))

    cruise_pose = flight.get("cruise_pose")
    c_ang = pose_angles(design, cruise_pose)
    c_tf = pose_transforms(design, c_ang)
    if cruise_pose:  # static margin and aft-surface geometry at the cruise configuration
        mp = mass_properties(design, c_ang)
    # (component, lifting-surface component, properties). A planform (schema 0.4) is wrapped in a pseudo-component
    # so that it goes through the same lifting_surface_properties; it is not a geometry component.
    n_strip = a["planform_strip_count"]["value"]
    surfaces = []
    derived_tails = []  # derived tail_surfaces stabilisers: counted only when a wing surface exists
    core_wings = []  # (id, measured area, analytic area) of measured core wings
    counted = counted_tail_ids(design.components)
    for c in design.components:
        if "lifting_surface" in c["geometry"]:
            ls_c = c
            p = lifting_surface_properties(c, c_tf[c["id"]] if cruise_pose else None)
            p["span_mm"] = c["geometry"]["lifting_surface"]["span"]
        elif "planform" in c and c["type"] in PLANFORM_TYPES:
            # a mesh wing: every aero number is measured from the modelled geometry (0 deg), not the declared outline
            pf = c["planform"]
            ls_c = c
            p = strip_planform(_planform_parts(design, c)[1], c["id"], n=n_strip,
                               gap_tol=std["geometry"]["strip_gap_tolerance_mm"]["value"],
                               control_frac=std["aero"]["control_surface_gap_max_fraction"]["value"])
        else:
            gp = generated_planform(c)
            if gp is None or ("lifting_surface" in gp and c["id"] not in counted):
                continue
            ls_c = c
            if gp.get("measured"):
                p = strip_planform(_planform_parts(design, c)[1], c["id"], n=n_strip,
                                   gap_tol=std["geometry"]["strip_gap_tolerance_mm"]["value"],
                                   control_frac=std["aero"]["control_surface_gap_max_fraction"]["value"])
                analytic = analytic_wing_area(c)
                if analytic:
                    core_wings.append((c["id"], p["area_mm2"], analytic))
            else:
                dx, dy, dz = gp["offset"]
                pseudo = {**c, "geometry": {"lifting_surface": gp["lifting_surface"]},
                          "position": [c["position"][0] + dx, c["position"][1] + dy, c["position"][2] + dz]}
                p = lifting_surface_properties(pseudo, c_tf[c["id"]] if cruise_pose else None)
                p["span_mm"] = gp["lifting_surface"]["span"]
                derived_tails.append(c["id"])
        surfaces.append((c, ls_c, p))
    if len(derived_tails) == len(surfaces):  # no wing surface: behave as without a derived tail
        surfaces = []
    if core_wings:
        wmin = resolve_threshold("gate-thresholds.yaml#" + "wing_area_complete_min")["value"]
        for wid, m, an in core_wings:
            ok = m / an >= wmin
            res.append(CheckResult(
                "T3.wing_area_complete", PASS if ok else WARN,
                f"{wid}: planform complete ({m / an:.1%} of the {an:.0f} mm2 the wing_panel params give)" if ok else
                f"{wid}: measured planform {m:.0f} mm2 is only {m / an:.1%} of the {an:.0f} mm2 the wing_panel params "
                "give; the chord behind hinge_frac outside the control surfaces belongs to no component (set "
                "core_fill: outside on the core, or add trailing pieces); wing area, MAC and the neutral point are off",
                "gate-thresholds.yaml#wing_area_complete_min",
                {"component": wid, "measured_mm2": round(m, 1), "analytic_mm2": round(an, 1),
                 "ratio": round(m / an, 4)}))
    lifting = [(c, ls_c, p) for c, ls_c, p in surfaces if p["lifting"]]
    if lifting and design.data["morphology"]["lift"] != "multirotor":
        main_c, main_ls, main = max(lifting, key=lambda cp: cp[2]["area_mm2"])
        main_from_planform = "planform" in main_c and "lifting_surface" not in main_c["geometry"]
        s_m2 = main["area_mm2"] / 1e6
        rho = flight.get("air_density_kgm3", RHO_DEFAULT)
        clmax = flight.get("cl_max", a["cl_max_default"]["value"])
        v_stall = math.sqrt(2 * weight_n / (rho * s_m2 * clmax))
        wl = mass / (main["area_mm2"] / 1e4)  # g/dm^2
        msg = f"wing loading {wl:.1f} g/dm^2, stall {v_stall:.1f} m/s (CLmax {clmax})"
        st = PASS
        if "stall_speed_max_mps" in req and v_stall > req["stall_speed_max_mps"]:
            st = FAIL; msg += f" > required {req['stall_speed_max_mps']} m/s"
        res.append(CheckResult("T3.stall", st, msg, STD + "cl_max_default",
                               {"wing_loading_g_dm2": round(wl, 2), "stall_mps": round(v_stall, 2),
                                "band": "above" if st == FAIL else "within"}))

        # neutral point: lift-slope-weighted AC of lifting surfaces, downwash on aft surfaces
        def slope(ar):  # Helmbold, per rad
            return 2 * math.pi * ar / (2 + math.sqrt(ar ** 2 + 4))
        a_w = slope(main["aspect_ratio"])
        deps = 2 * a_w / (math.pi * main["aspect_ratio"])
        num = den = 0.0
        for c, _ls, p in lifting:
            k = slope(p["aspect_ratio"]) * p["area_mm2"]
            if c is not main_c:
                k *= a["aft_surface_efficiency"]["value"] * ((1 - deps) if p["x_ac_mm"] > main["x_ac_mm"] else 1.0)
            num += k * p["x_ac_mm"]; den += k
        x_np = num / den
        sm = (x_np - mp["cg_mm"][0]) / main["mac_mm"]
        conv = NEEDS["conventional"](design.data["morphology"])
        if conv:
            lo = resolve_threshold("fixed-wing.yaml#fw_static_margin_min")["value"]
            hi = resolve_threshold("fixed-wing.yaml#fw_static_margin_max")["value"]
            sm_crit = "fixed-wing.yaml#fw_static_margin_min"
        else:
            lo, hi = a["static_margin"]["min"], a["static_margin"]["max"]
            sm_crit = STD + "static_margin"
        st = PASS if lo <= sm <= hi else WARN if (conv and sm > hi) else FAIL
        sm_band = "below" if sm < lo else "above" if sm > hi else "within"
        res.append(CheckResult("T3.static_margin", st,
                               f"{sm:.1%} MAC (NP x={x_np:.0f} mm, CG x={mp['cg_mm'][0]:.0f} mm; target {lo:.0%}-{hi:.0%}; "
                               "fuselage effect not modelled)"
                               + ("; provisional band (fw_static_margin_max pending)" if conv else "")
                               + (f" (mesh wing: chord measured at {n_strip} stations)" if main_from_planform else ""),
                               sm_crit, {"static_margin": round(sm, 4), "x_np_mm": round(x_np, 1), "band": sm_band,
                                "surfaces": [{"id": c["id"], "area_mm2": round(p["area_mm2"], 1),
                                              "x_ac_mm": round(p["x_ac_mm"], 1),
                                              "source": "derived" if c["id"] in derived_tails
                                              else "declared" if "lifting_surface" in c["geometry"] or "planform" in c
                                              else "measured"} for c, _ls, p in lifting]}))
        lat = abs(mp["cg_mm"][1]) / main["span_mm"]
        lim = a["lateral_cg_max_fraction_span"]["value"]
        res.append(CheckResult("T3.lateral_cg", PASS if lat <= lim else FAIL,
                               f"CG y offset {lat:.1%} of span (limit {lim:.0%})", STD + "lateral_cg_max_fraction_span",
                               {"band": "within" if lat <= lim else "above"}))
    elif design.data["morphology"]["lift"] != "multirotor":
        res.append(CheckResult("T3.stall", FAIL, "no lifting surface found on a winged design",
                               STD + "cl_max_default"))

    if design.data["morphology"].get("vtol_method", "none") != "none" or design.data["morphology"]["lift"] == "multirotor":
        hover_pose = flight.get("hover_pose")
        pend = pending_motors(design, ("lift", "both"))
        if pend:
            res.append(CheckResult("T3.hover_tw", SKIP, f"hover T/W not computed: max_thrust_n is pending for {pend}",
                                   STD + "hover_thrust_to_weight_min", {"pending": pend}))
        else:
            h_tf = pose_transforms(design, pose_angles(design, hover_pose))
            lift = _upward_lift(design, h_tf, _hover_up(design))
            thrust = sum(float(np.linalg.norm(f)) for _, f in lift)
            rated = sum(thrust_n(m) for m, _ in lift)
            tw = thrust / weight_n if weight_n else 0
            lim = a["hover_thrust_to_weight_min"]["value"]
            res.append(CheckResult("T3.hover_tw", PASS if tw >= lim else FAIL,
                                   f"hover T/W {tw:.2f} (upward thrust {thrust:.1f} N of {rated:.1f} N rated; minimum {lim})"
                                   + (f" at pose {hover_pose}" if hover_pose else ""), STD + "hover_thrust_to_weight_min",
                                   {"thrust_to_weight": round(tw, 3), "band": "below" if tw < lim else "within"}))
    elif not applicable(design, "T3.hover_tw")[0]:
        res.append(skip_row("T3.hover_tw", applicable(design, "T3.hover_tw")[1], STD + "hover_thrust_to_weight_min"))
    return TierReport(3, "aero", res)


# ---------------------------------------------------------------- tier 4
SHEET_METHODS = {"laser-cut", "waterjet", "cnc-router"}
MFG = "manufacturing.yaml"
MFG_FREE = MFG + "#machine_optional_methods"


def _obb_extents(parts: list[trimesh.Trimesh]) -> list[float]:
    """Sorted (ascending) extents of the part's oriented bounding box: independent of how it is rotated."""
    mesh = trimesh.util.concatenate(parts) if len(parts) > 1 else parts[0]
    return sorted(float(x) for x in mesh.bounding_box_oriented.primitive.extents)


def _fits(extents: list[float], bed: list[float], sheet: bool) -> bool:
    """extents are OBB extents. Sheet processes compare the two largest extents to the bed's X/Y (either
    orientation) and the smallest extent (the sheet thickness) only to a third bed value if one is given."""
    e = sorted(extents)
    v = sorted(bed)
    eps = 1e-3
    if sheet or len(v) == 2:
        if len(v) < 2 or e[2] > max(v[-2:]) + eps or e[1] > min(v[-2:]) + eps:
            return False
        return len(v) < 3 or e[0] <= v[0] + eps
    return all(x <= y + eps for x, y in zip(e, v))


def tier4_manufacturing(design: Design) -> TierReport:
    import yaml
    path = REPO_ROOT / "standards" / "manufacturing.yaml"
    if not path.exists():
        return TierReport(4, "manufacturing", [CheckResult("T4.capabilities", SKIP, "standards/manufacturing.yaml not written yet", MFG)])
    caps = yaml.safe_load(path.read_text()) or {}
    machines = {m["id"]: m for m in caps.get("machines", [])}
    mom = caps.get("machine_optional_methods", {})
    free_methods = set(mom.get("value", []) if isinstance(mom, dict) else mom)
    all_methods = {m for mm in machines.values() for m in mm.get("methods", [])} | free_methods
    res = []
    for c in design.components:
        mf = c.get("manufacturing")
        if not mf:
            res.append(CheckResult("T4.method", FAIL, f"{c['id']}: no manufacturing method", MFG_FREE, {"component": c["id"]}))
            continue
        method, mid = mf["method"], mf.get("machine")
        if mid is None:
            if method in free_methods:
                res.append(CheckResult("T4.method", PASS, f"{c['id']}: {method}", MFG_FREE))
            elif method not in all_methods:
                res.append(CheckResult("T4.method", FAIL, f"{c['id']}: no available machine does {method}", MFG_FREE,
                                       {"component": c["id"]}))
            else:
                res.append(CheckResult("T4.machine", FAIL,
                                       f"{c['id']}: in-house method {method} needs a `machine` so fit can be checked", MFG,
                                       {"component": c["id"]}))
            continue
        mach = machines.get(mid)
        if mach is None:
            res.append(CheckResult("T4.machine", FAIL, f"{c['id']}: machine '{mid}' is not in standards/manufacturing.yaml", MFG,
                                   {"component": c["id"], "machine": mid}))
            continue
        if method not in mach.get("methods", []):
            res.append(CheckResult("T4.method", FAIL,
                                   f"{c['id']}: {mid} does not do {method} (it does {mach.get('methods', [])})",
                                   f"{MFG}#{mid}", {"component": c["id"], "machine": mid}))
            continue
        bed = mach.get("build_volume_mm")
        if not bed:
            res.append(CheckResult("T4.fits_machine", SKIP,
                                   f"{c['id']}: fit not verified — add build_volume_mm to manufacturing.yaml ({mid})",
                                   f"{MFG}#{mid}", {"component": c["id"], "machine": mid}))
            continue
        if is_point_mass(c):  # schema 0.4: no extent, so nothing to fit on a bed
            res.append(CheckResult("T4.method", PASS, f"{c['id']}: {method} on {mid}, point mass (no extent to fit)",
                                   f"{MFG}#{mid}"))
            continue
        sheet = method in SHEET_METHODS
        ext = _obb_extents(component_parts(c, design.base_dir))
        shown = [round(x, 1) for x in ext]
        if not _fits(ext, bed, sheet):
            res.append(CheckResult("T4.fits_machine", FAIL,
                                   f"{c['id']}: oriented extents {shown} mm do not fit {mid} bed {sorted(bed)}",
                                   f"{MFG}#{mid}", {"component": c["id"]}))
            continue
        note = ""
        if sheet and len(bed) < 3:
            note = f" (sheet thickness {shown[0]} mm; {mid} lists no thickness limit)"
        res.append(CheckResult("T4.method", PASS, f"{c['id']}: {method} on {mid}, fits{note}", f"{MFG}#{mid}"))
    return TierReport(4, "manufacturing", res)


# ---------------------------------------------------------------- tier 5
def tier5_standards(design: Design, std: dict, mp: dict) -> TierReport:
    r = std["regulatory"]
    m = mp["mass_g"]
    res = [
        CheckResult("T5.part107_mass", PASS if m < r["faa_part107_max_mass_g"]["value"] else FAIL,
                    f"{m:.0f} g vs Part 107 limit {r['faa_part107_max_mass_g']['value']} g", STD + "faa_part107_max_mass_g"),
        CheckResult("T5.registration", PASS,
                    f"{'above' if m > r['faa_registration_mass_g']['value'] else 'below'} the {r['faa_registration_mass_g']['value']} g FAA registration threshold (informational)",
                    STD + "faa_registration_mass_g"),
    ]
    return TierReport(5, "standards", res)


# ---------------------------------------------------------------- runner
# Criterion for results that are not tied to one rule (crashes, blocked tiers).
TIER_CRITERION = {1: STD + "interference_max_mm3", 2: STD + "landing_load_factor", 3: STD + "static_margin",
                  4: "manufacturing.yaml", 5: STD + "faa_part107_max_mass_g",
                  9: "claims.yaml#recompute_rel_tol"}


@gate("T0.schema", 0)
def _gate_t0(ctx):
    return tier0_schema(ctx.design)


@gate("T1.geometry", 1)
def _gate_t1(ctx):
    return tier1_geometry(ctx.design, ctx.std)


def _tier2(ctx):
    rep = tier2_physics(ctx.design, ctx.std, ctx.mp)
    try:
        from .sim import tier2_sim
    except ImportError:
        return rep
    rep.results.extend(tier2_sim(ctx.design, ctx.std, ctx.mp))
    from .fea import tier2_fea
    rep.results.extend(tier2_fea(ctx.design))
    from .opencae_rows import tier2_opencae
    rep.results.extend(tier2_opencae(ctx.design))
    return rep


gate("T2.physics", 2, needs_mass=True)(_tier2)


@gate("T3.aero", 3, needs_mass=True)
def _gate_t3(ctx):
    return tier3_aero(ctx.design, ctx.std, ctx.mp)


@gate("T4.manufacturing", 4, needs_mass=True)
def _gate_t4(ctx):
    return tier4_manufacturing(ctx.design)


@gate("T5.standards", 5, needs_mass=True)
def _gate_t5(ctx):
    return tier5_standards(ctx.design, ctx.std, ctx.mp)


@gate("T9.claims", 9)
def _gate_t9(ctx):
    from .gates.claims import tier9_claims
    return tier9_claims(ctx.design)


def validate(design: Design, max_tier: int = 9) -> Scorecard:
    """Run tiers 0..max_tier (9 = every tier, the full run)."""
    card = run_gates(design, max_tier)
    card.max_tier = max_tier
    return card

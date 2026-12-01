"""Edit, sweep, diff, copy, propose (U1.4). Every edit goes through hangar.pdledit; plane.yaml is never re-emitted."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import yaml

from . import op, OpResult, OpInputError
from .. import design as design_mod
from .. import pdledit, yamlfast
from ..checks import validate
from ..design import FAIL, load_design
from ..ids import ID_RE
from ..mass import mass_properties

SWEEP_ROOT = design_mod.REPO_ROOT / ".sweeps"
GH_REPO = "davinciucberkeley-collab/dbf-hangar"
OWNER_TRAILER = "Co-authored-by: Tristan Hottier <185231225+TristanHottier@users.noreply.github.com>"
_SKIP_COPY = ("fea", ".sweeps", "CHANGELOG.yaml", "baseline.json", "import-report.json", "__pycache__")


def _sweep_root() -> Path:
    """T101: SWEEP_ROOT (<repo>/.sweeps); but when PLANE_DESIGNS_DIR is set (a bench run) the .sweeps folder next to that designs/ folder,
    so a bench run writes no sweep into the real repo."""
    env = os.environ.get(design_mod.DESIGNS_DIR_ENV)
    return Path(env).parent / ".sweeps" if env else SWEEP_ROOT


def _plane(path: str) -> Path:
    p = pdledit.resolve_design_path(path)
    if p.suffix != ".yaml" or not p.is_file():
        raise OpInputError(f"{path}: no plane.yaml found")
    return p


def _text(p: Path) -> str:
    return p.read_bytes().decode("utf-8")     # never read_text: it would turn CRLF into LF


def _list_edit_args(append, remove, value, also, kind):
    """None when neither --append nor --remove is given; else (adding, item) with the item read as one scalar."""
    if append is None and remove is None:
        return None
    if append is not None and remove is not None:
        raise OpInputError("give --append or --remove, not both")
    flag, raw = ("--append", append) if append is not None else ("--remove", remove)
    if value is not None or also or kind != "modify":
        raise OpInputError(f"{flag} takes no --value, --also or --kind")
    if not raw.strip():
        raise OpInputError(f"{flag} needs a non-empty value")
    return append is not None, pdledit.parse_set_value(raw)


@op(name="design.set", summary="Change, add or remove values (a [list] value replaces an existing one-line list, for example a position) in plane.yaml (byte-preserving; --kind add also takes one-line [list] or {mapping} values; --kind remove deletes one list element addressed name[id] or a.b[id] for a nested list and takes no value; --also KEY=VALUE for more pairs in one atomic call, KEY= for remove; --append X or --remove X adds one scalar entry to, or removes the first entry equal to X from, a one-line [list] value) and log them in CHANGELOG.yaml. Removing a list's only element leaves an empty list ([]).",
    mutates=True, render=lambda r: "\n".join(r.messages))
def set_op(path: str, key: str, *, value: str = None, why: str,
           kind: Literal["add", "subtract", "modify", "remove"] = "modify", also: list[str] = None,
           append: str = None, remove: str = None) -> OpResult:
    plane = _plane(path)
    text = _text(plane)
    if not why.strip():
        raise OpInputError("why must not be empty")
    list_edit = _list_edit_args(append, remove, value, also, kind)
    if list_edit is None:
        if kind == "remove":
            if value is not None:
                raise OpInputError("--kind remove takes no --value")
        elif value is None:
            raise OpInputError("value is required unless --kind remove")
    pairs = [(key, value)]
    for item in also or []:
        k, sep, v = item.partition("=")
        if not sep or not k.strip():
            raise OpInputError("--also needs KEY=VALUE")
        if kind == "remove" and v != "":
            raise OpInputError(f"{k.strip()}: --kind remove takes no value; write KEY= with nothing after the =")
        pairs.append((k.strip(), v))
    if len({k for k, _ in pairs}) != len(pairs):
        raise OpInputError("a key is given more than once")
    before = yamlfast.safe_load(text)
    working, entries = text, []
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for k, raw in pairs:
        if list_edit is not None:
            adding, item = list_edit
            working, old, new = (pdledit.append_item if adding else pdledit.remove_item)(working, k, item)
            entries.append({"date": stamp, "key": k, "old": old, "new": new, "why": why, "kind": "modify"})
            continue
        if kind == "remove":
            working, gone = pdledit.remove_element(working, k)
            entries.append({"date": stamp, "key": k, "old": pdledit.render_flow(gone), "new": None, "why": why, "kind": kind})
            continue
        if kind == "modify" and raw.strip().startswith("[") and raw.strip().endswith("]"):
            new = pdledit.parse_value(raw)
            data = yamlfast.safe_load(working)
            old = pdledit.get_value(data, k)
            if not isinstance(old, list):
                raise OpInputError(f"{k}: is not a list; give one scalar")
            if len(pairs) == 1 and old == new:
                return OpResult(True, {"key": k, "old": old, "new": new, "changed": False}, [f"{k}: unchanged"])
            working, old, new = pdledit.replace_list(working, k, new)
            entries.append({"date": stamp, "key": k, "old": old, "new": new, "why": why, "kind": kind})
            continue
        new = pdledit.parse_value(raw) if kind == "add" else pdledit.parse_set_value(raw)
        data = yamlfast.safe_load(working)
        if pdledit.exists(data, k):
            if isinstance(new, (list, dict)):
                raise OpInputError(f"{k}: already set; a list or mapping cannot replace an existing value")
            old = pdledit.get_value(data, k)
            if len(pairs) == 1 and old == new and type(old) is type(new):
                return OpResult(True, {"key": k, "old": old, "new": new, "changed": False}, [f"{k}: unchanged"])
            working = pdledit.patch_text(working, k, new)
        elif kind == "add":
            old = None
            working = pdledit.add_value(working, k, new)
        else:
            pdledit.get_value(data, k)      # raises the "no key" error
        entries.append({"date": stamp, "key": k, "old": old, "new": new, "why": why, "kind": kind})
    from ..geom.params import expression_errors
    after = yamlfast.safe_load(working)
    fresh = [e for e in expression_errors(after) if e not in set(expression_errors(before))]
    if fresh:
        raise OpInputError("; ".join(f"{o}: {p}: {m}" for o, p, m in fresh))
    pdledit.check_schema(before, yamlfast.safe_load(working), key)
    from ..geom.resolve import regeneration_report      # PDL 1.2: refuses the edit (nothing written) when a generated part fails
    regen = regeneration_report(text, working, plane)
    if regen is not None and regen["components"]:
        entries[0]["regenerated"] = sorted(regen["components"])
    log = plane.with_name("CHANGELOG.yaml")
    eol = "\r\n" if "\r\n" in text else "\n"
    log_text = _text(log) if log.exists() else ""
    if log_text.strip() == "[]":
        log_text = ""
    block = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True).replace("\n", eol)
    if log_text and not log_text.endswith("\n"):
        log_text += eol
    combined = log_text + block
    parsed = yamlfast.safe_load(combined)
    if not isinstance(parsed, list) or len(parsed) < len(entries) or parsed[-len(entries):] != entries:
        raise OpInputError("CHANGELOG.yaml is not a YAML list; fix it by hand")
    plane.write_bytes(working.encode("utf-8"))
    log.write_bytes(combined.encode("utf-8"))
    msgs = [f"{e['key']}: {e['old']!r} -> {e['new']!r}" for e in entries]
    out = {"key": key, "old": entries[0]["old"], "new": entries[0]["new"], "kind": kind, "changed": True,
           "changes": [{"key": e["key"], "old": e["old"], "new": e["new"]} for e in entries]}
    if regen is not None and regen["components"]:
        (m0, m1), (c0, c1) = regen["mass_g"], regen["cg_mm"]
        fmt_cg = lambda c: " ".join(f"{x:.2f}" for x in c) if c else "n/a"
        msgs.append(f"regenerated {', '.join(sorted(regen['components']))}: mass "
                    f"{'n/a' if m0 is None else f'{m0:.1f}'} -> {'n/a' if m1 is None else f'{m1:.1f}'} g, "
                    f"CG {fmt_cg(c0)} -> {fmt_cg(c1)} mm")
        out["regenerated"] = regen
    inter = regen["interference"] if regen is not None else None
    if inter and (inter["moved"] or inter["joints"]):
        msgs.append(f"moved {len(inter['moved'])} part(s), {len(inter['joints'])} joint(s); interference: "
                    f"{len(inter['new'])} new, {len(inter['cleared'])} cleared")
        msgs += [f"new interference: {r['message']}" for r in inter["new"]]
        msgs += [f"cleared: {r['message']}" for r in inter["cleared"]]
        out["interference"] = inter
    if regen is not None and regen["failing"]:       # parts that already failed and still fail: reported, never a reason to refuse
        msgs += [f"still failing (not caused by this edit): {cid}: {m}" for cid, m in sorted(regen["failing"].items())]
        out["still_failing"] = regen["failing"]
    return OpResult(True, out, msgs, changed_files=[str(plane), str(log)])


def _write_with_log(plane: Path, text: str, working: str, entries: list) -> Path:
    """Write the patched plane.yaml and append `entries` to CHANGELOG.yaml (same list and line-ending handling as set_op)."""
    log = plane.with_name("CHANGELOG.yaml")
    eol = "\r\n" if "\r\n" in text else "\n"
    log_text = _text(log) if log.exists() else ""
    if log_text.strip() == "[]":
        log_text = ""
    block = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True).replace("\n", eol)
    if log_text and not log_text.endswith("\n"):
        log_text += eol
    combined = log_text + block
    parsed = yaml.safe_load(combined)
    if not isinstance(parsed, list) or len(parsed) < len(entries) or parsed[-len(entries):] != entries:
        raise OpInputError("CHANGELOG.yaml is not a YAML list; fix it by hand")
    plane.write_bytes(working.encode("utf-8"))
    log.write_bytes(combined.encode("utf-8"))
    return log


@op(name="design.add", summary="Append one element ({id: ..., ...} as a one-line {mapping}) to a list such as components, attachments or bom.items (byte-preserving; id checked; the whole element is schema-checked before anything is written) and log it in CHANGELOG.yaml.",
    mutates=True, render=lambda r: "\n".join(r.messages))
def add_op(path: str, key: str, *, value: str, why: str) -> OpResult:
    plane = _plane(path)
    text = _text(plane)
    if not why.strip():
        raise OpInputError("why must not be empty")
    element = pdledit.parse_value(value, allow_empty=True)     # e.g. geometry: {point_mass: {}}
    if not isinstance(element, dict):
        raise OpInputError("value must be a {mapping} with an id")
    before = yaml.safe_load(text)
    working, old, new = pdledit.append_element(text, key, element)
    from ..geom.params import expression_errors
    after = yaml.safe_load(working)
    fresh = [e for e in expression_errors(after) if e not in set(expression_errors(before))]
    if fresh:
        raise OpInputError("; ".join(f"{o}: {p}: {m}" for o, p, m in fresh))
    pdledit.check_schema(before, after, key)
    from ..geom.resolve import regeneration_report
    regen = regeneration_report(text, working, plane)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    eid = element["id"]
    entry = {"date": stamp, "key": f"{key}[{eid}]", "old": None, "new": element, "why": why, "kind": "add"}
    if regen is not None and regen["components"]:
        entry["regenerated"] = sorted(regen["components"])
    log = _write_with_log(plane, text, working, [entry])
    msgs = [f"{key}[{eid}]: added"]
    if regen is not None and regen["components"]:
        (m0, m1), (c0, c1) = regen["mass_g"], regen["cg_mm"]
        fmt_cg = lambda c: " ".join(f"{x:.2f}" for x in c) if c else "n/a"
        msgs.append(f"regenerated {', '.join(sorted(regen['components']))}: mass "
                    f"{'n/a' if m0 is None else f'{m0:.1f}'} -> {'n/a' if m1 is None else f'{m1:.1f}'} g, "
                    f"CG {fmt_cg(c0)} -> {fmt_cg(c1)} mm")
    return OpResult(True, {"key": key, "id": eid, "index": len(old), "changed": True}, msgs,
                    changed_files=[str(plane), str(log)])


@op(name="design.rename-id", summary="Rename a component id everywhere it is used as a value or list item in plane.yaml (components, attachments parent/child, mechanisms, harness from/to/route, cavities, assembly.sequence, transport groups, bom component_ids), byte-preserving, and log it in CHANGELOG.yaml. A stale id with no component (OLD absent) is re-pointed to an existing NEW. Errors on an unknown id, on a collision (both ids are components) or when a list would hold NEW twice; idempotent (already renamed -> unchanged). Substrings such as file names are reported, not renamed.",
    mutates=True, render=lambda r: "\n".join(r.messages))
def rename_id_op(path: str, old: str, new: str, *, why: str) -> OpResult:
    plane = _plane(path)
    text = _text(plane)
    if not why.strip():
        raise OpInputError("why must not be empty")
    working, paths, near = pdledit.rename_id(text, old, new)
    data = {"old": old, "new": new, "changed": bool(paths), "count": len(paths), "paths": paths}
    if not paths:
        return OpResult(True, data, [f"{old} -> {new}: already renamed"])
    from ..geom.params import expression_errors
    before = yaml.safe_load(text)
    after = yaml.safe_load(working)
    fresh = [e for e in expression_errors(after) if e not in set(expression_errors(before))]
    if fresh:
        raise OpInputError("; ".join(f"{o}: {p}: {m}" for o, p, m in fresh))
    pdledit.check_schema(before, after, "rename-id")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry = {"date": stamp, "key": "rename-id", "old": old, "new": new, "why": why, "kind": "modify", "paths": paths}
    log = _write_with_log(plane, text, working, [entry])
    msgs = [f"{old} -> {new}: {len(paths)} reference(s) renamed"] + [f"not renamed: {p}" for p in near[:10]]
    return OpResult(True, data, msgs, changed_files=[str(plane), str(log)])


@op(name="design.diff", summary="List the keys whose values differ between two designs.",
    render=lambda r: "\n".join(f"{c['key']}: {c['a']!r} -> {c['b']!r}" for c in r.data["changes"]) or "no differences")
def diff_op(a: str, b: str) -> OpResult:
    fa = pdledit.flatten(yamlfast.safe_load(_text(_plane(a))))
    fb = pdledit.flatten(yamlfast.safe_load(_text(_plane(b))))
    keys = list(fa) + [k for k in fb if k not in fa]
    changes = [{"key": k, "a": fa.get(k), "b": fb.get(k)} for k in keys
               if k not in fa or k not in fb or fa[k] != fb[k]]
    return OpResult(True, {"changes": changes})


@op(name="design.copy", summary="Copy a design folder to a new id (without fea/ and logs).",
    mutates=True, render=lambda r: r.data["path"])
def copy_op(src: str, new_id: str) -> OpResult:
    if not ID_RE.fullmatch(new_id):
        raise OpInputError(f"bad id {new_id!r}")
    src_dir = _plane(src).parent
    dst = Path(design_mod.DESIGNS_DIR) / new_id
    if dst.exists():
        raise OpInputError(f"{dst} already exists")
    shutil.copytree(src_dir, dst, ignore=shutil.ignore_patterns(*_SKIP_COPY))
    p = dst / "plane.yaml"
    try:
        p.write_bytes(pdledit.patch_text(_text(p), "id", new_id).encode("utf-8"))
    except OpInputError:
        shutil.rmtree(dst)
        raise
    return OpResult(True, {"path": str(p)}, [f"copied {src_dir.name} -> {new_id}"], changed_files=[str(p)])


@op(name="design.sweep", summary="Try several values for one key; each goes to a scratch copy (source untouched).",
    render=lambda r: "\n".join(
        f"{x['value']}: accepted={x['accepted']} mass_g={x['mass_g']} static_margin={x['static_margin']} "
        f"stall_speed_mps={x['stall_speed_mps']} hover_tw={x['hover_tw']} failures={x['failures']}"
        for x in r.data["rows"]))
def sweep_op(path: str, key: str, *, values: list[str]) -> OpResult:
    plane = _plane(path)
    text = _text(plane)
    before = yamlfast.safe_load(text)
    if not values:
        raise OpInputError("give at least one value")
    pdledit.get_value(before, key)
    pairs = []
    for raw in values:
        t = pdledit.patch_text(text, key, pdledit.parse_set_value(raw))
        pdledit.check_schema(before, yamlfast.safe_load(t), key)
        pairs.append((raw, t))
    did = str(before.get("id", plane.parent.name))
    base = _sweep_root() / did
    base.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')
    root = Path(tempfile.mkdtemp(prefix=f"{stamp}-{os.getpid()}-", dir=base))
    cutoff = time.time() - 86400
    for sib in base.iterdir():
        try:
            if sib != root and sib.stat().st_mtime < cutoff:
                shutil.rmtree(sib, ignore_errors=True)
        except OSError:
            pass
    rows = []
    for n, (raw, t) in enumerate(pairs, 1):
        dst = root / str(n)
        shutil.copytree(plane.parent, dst, ignore=shutil.ignore_patterns("fea", ".sweeps"))
        (dst / "plane.yaml").write_bytes(t.encode("utf-8"))
        d = load_design(dst)
        card = validate(d)
        by = {r.check_id: r for tr in card.tiers for r in tr.results}
        rows.append({
            "value": raw,
            "accepted": card.accepted,
            "mass_g": round(mass_properties(d)["mass_g"], 3),
            "static_margin": by["T3.static_margin"].data.get("static_margin") if "T3.static_margin" in by else None,
            "stall_speed_mps": by["T3.stall"].data.get("stall_mps") if "T3.stall" in by else None,
            "hover_tw": by["T3.hover_tw"].data.get("thrust_to_weight") if "T3.hover_tw" in by else None,
            "failures": sorted(c for c, r in by.items() if r.status == FAIL),
        })
    return OpResult(True, {"rows": rows, "sweep_dir": str(root)}, [f"{len(rows)} designs in {root}"])


def _gh() -> str:
    return os.environ.get("HANGAR_GH") or shutil.which("gh") or "C:/Program Files/GitHub CLI/gh.exe"


def _run(argv: list[str], cwd: str) -> str:
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError as e:
        raise OpInputError(f"{argv[0]} not found; set HANGAR_GH to the gh executable") from e
    if p.returncode != 0:
        raise OpInputError(f"{' '.join(argv[:4])} failed: {(p.stderr or p.stdout).strip()}")
    return p.stdout


def _branch_slug(title: str, limit: int = 40) -> str:
    """Kebab-case slug of `title`, at most `limit` characters, cut at a word boundary (a single longer word is cut hard)."""
    full = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if len(full) <= limit:
        return full or "change"
    cut = full[:limit]
    if full[limit] != "-" and "-" in cut:
        cut = cut[:cut.rindex("-")]
    return cut.strip("-") or "change"


def _stale_baseline_note(plane: Path) -> str | None:
    try:
        from ..baseline import compare, read_baseline, snapshot
        design = load_design(plane)
        card = validate(design)
        snap = snapshot(card)
        if snap["blocking"]:
            return None            # schema or tier errors are not a baseline matter
        cmp = compare(snap, read_baseline(plane.parent))
    except Exception:
        return None
    did = design.id
    if cmp["missing_baseline"]:
        why = "the design is not accepted and has no baseline.json"
    elif cmp["regressions"] or cmp["improvements"]:
        why = f"{len(cmp['regressions'])} new or worse rows, {len(cmp['improvements'])} improved rows against baseline.json"
    else:
        return None
    return f"warning: baseline is stale ({why}); run `plane baseline update designs/{did}` and commit baseline.json, or CI will fail on regressions"


@op(name="design.propose", summary="Commit a design change on a new branch, push it and open a PR against main. With draft=True the PR is opened as a draft. The PR title is the title as given; the commit subject is design(<id>): <title>. The design stays in the working tree. Runs a full validation first and warns (does not stop) when the design's baseline.json is stale; check_baseline=False skips that validation.",
    mutates=True, render=lambda r: "\n".join(r.messages))
def propose_op(path: str, title: str, *, draft: bool = False, check_baseline: bool = True) -> OpResult:
    plane = _plane(path)
    ddir = str(plane.parent.resolve())
    did = str(yamlfast.safe_load(_text(plane))["id"])
    if not title.strip():
        raise OpInputError("title must not be empty")
    slug = _branch_slug(title)
    branch = f"design/{did}/{slug}"
    subject = f"design({did}): {title}"
    root = _run(["git", "-C", ddir, "rev-parse", "--show-toplevel"], ddir).strip()
    if _run(["git", "-C", root, "status", "--porcelain", "--", ddir], root).strip() == "":
        raise OpInputError(f"no uncommitted changes under {ddir}")
    note = _stale_baseline_note(plane) if check_baseline else None
    start = _run(["git", "-C", root, "rev-parse", "--abbrev-ref", "HEAD"], root).strip()
    body = f"Design change proposed with `plane design propose`.\n\nDesign: {did}\nBranch: {branch}"
    _run(["git", "-C", root, "switch", "-c", branch], root)
    try:
        _run(["git", "-C", root, "add", "--", ddir], root)
        _run(["git", "-C", root, "commit", "-m", f"{subject}\n\n{OWNER_TRAILER}"], root)
        _run(["git", "-C", root, "push", "-u", "origin", branch], root)
        argv = [_gh(), "-R", GH_REPO, "pr", "create", "--head", branch, "--base", "main",
                "--title", title, "--body", body]
        if draft:
            argv.append("--draft")
        out = _run(argv, root)
    finally:
        _run(["git", "-C", root, "switch", start], root)
    url = [l for l in out.splitlines() if l.strip()][-1].strip()
    _run(["git", "-C", root, "checkout", branch, "--", ddir], root)
    _run(["git", "-C", root, "reset", "-q", "--", ddir], root)
    return OpResult(True, {"pr_url": url, "branch": branch, "warnings": [note] if note else []},
                    [url] + ([note] if note else []))

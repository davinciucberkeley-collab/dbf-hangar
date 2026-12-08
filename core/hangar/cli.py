"""The `plane` command: thin click wrapper over the core library."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

import click
import numpy as np
import yaml

from . import __version__
from .baseline import (baseline_path, baselines_at_ref, compare, growth, keys_of, read_baseline, removed, snapshot,
                       write_baseline)
from .design import DESIGNS_DIR, FAIL, SCHEMA_PATH, SKIP, archived_designs, list_designs, load_design
from .checks import validate
from .export import export_glb, export_stl, export_json
from .mass import mass_properties
from . import ops

from .ids import DEFAULT_TEMPLATE, ID_RE


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, Path):
        return str(o)
    return str(o)


def _dumps(obj) -> str:
    return json.dumps(obj, indent=2, default=_jsonable)


def _fail(msg: str, code: int = 2):
    click.echo(f"plane: {msg}", err=True)
    sys.exit(code)


def _alias_fail(result):
    click.echo(f"plane: {result.messages[0]}", err=True)
    sys.exit(result.exit_code)


def _load(path: str):
    if not Path(str(path).replace("\\", "/")).exists():
        _fail(f"no design folder at {path}; see `plane design list`")
    try:
        return load_design(path)
    except Exception as e:  # noqa: BLE001 - report any load failure cleanly
        _fail(f"cannot load {path}: {e}")


@click.group()
@click.version_option(__version__, prog_name="plane")
def cli():
    """Aircraft design platform command line."""


@cli.command("validate")
@click.argument("path")
@click.option("--tier", "max_tier", type=click.Choice(["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "all"]),
              default="all", show_default=True, help="Run tiers 0 to N; N below 9 is a partial run, never accepted; 9 or all is the full run.")
@click.option("--format", "fmt", type=click.Choice(["md", "json"]), default="md", show_default=True)
@click.option("--out", "out_file", type=click.Path(dir_okay=False), default=None,
              help="Write the scorecard to FILE instead of stdout.")
def validate_cmd(path, max_tier, fmt, out_file):
    """Run the validation tiers on PATH and print the scorecard."""
    result = ops.call("design.validate", path=path, tier=max_tier)
    if result.data.get("error"):
        _alias_fail(result)
    text = result.data["markdown"] if fmt == "md" else \
        _dumps({k: v for k, v in result.data.items() if k != "markdown"}) + "\n"
    if out_file:
        Path(out_file).parent.mkdir(parents=True, exist_ok=True)
        Path(out_file).write_text(text)
        click.echo(f"wrote {out_file}")
    else:
        click.echo(text, nl=False)
    sys.exit(0 if result.ok else 1)


@cli.command("mass")
@click.argument("path")
def mass_cmd(path):
    """Print mass properties of PATH as JSON."""
    result = ops.call("design.mass", path=path)
    if not result.ok:
        _alias_fail(result)
    click.echo(_dumps(result.data))


@cli.command("export")
@click.argument("path")
@click.option("--format", "fmt", type=click.Choice(["glb", "stl", "json", "mjcf", "mjcf-kinematic"]), required=True)
@click.option("--out", "out", type=click.Path(), required=True,
              help="File path for glb/json/mjcf/mjcf-kinematic; directory for stl.")
def export_cmd(path, fmt, out):
    """Export PATH to glb, stl, json, mjcf or mjcf-kinematic."""
    result = ops.call("design.export", path=path, format_=fmt, out=out)
    if not result.ok:
        _alias_fail(result)
    for p in result.data["files"]:
        click.echo(p)


@cli.command("list")
@click.option("--format", "fmt", type=click.Choice(["table", "json"]), default="table", show_default=True)
@click.option("--all", "all_", is_flag=True, help="Include archived designs (status: retired).")
def list_cmd(fmt, all_):
    """List designs under designs/ (archived ones with --all)."""
    result = ops.call("design.list", all=all_)
    if fmt == "json":
        click.echo(_dumps(result.data["designs"]))
        return
    click.echo(ops.registry()["design.list"].render(result))


@cli.command("new")
@click.argument("new_id")
@click.option("--from", "template", default=DEFAULT_TEMPLATE, show_default=True,
              help="Design id to copy from.")
def new_cmd(new_id, template):
    """Create designs/NEW_ID/plane.yaml from a template design."""
    result = ops.call("design.new", new_id=new_id, template=template)
    if not result.ok:
        _alias_fail(result)
    click.echo(result.data["path"])


def new_design(new_id: str, template: str = DEFAULT_TEMPLATE) -> Path:
    """Copy designs/TEMPLATE (plane.yaml plus mesh files) to designs/NEW_ID; return the new plane.yaml."""
    if not ID_RE.fullmatch(new_id):
        raise ValueError(f"invalid id {new_id!r}: use lowercase letters, digits, - and _")
    if not ID_RE.fullmatch(template):   # T101 (W16-R): a template is a bare design id, never a path
        raise ValueError(f"template must be a bare design id matching {ID_RE.pattern}: {template!r}")
    target_dir = DESIGNS_DIR / new_id
    if target_dir.exists():
        raise ValueError(f"design {new_id!r} already exists")
    src_dir = DESIGNS_DIR / template
    src = src_dir / "plane.yaml"
    if not src.is_file():
        names = sorted(p.parent.name for p in list_designs())
        raise ValueError(f"template {template!r} not found; available: {', '.join(names)}")
    from .yamlio import dump, load
    data = load(src.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"template {src} top level must be a mapping")
    data["id"] = new_id
    data["status"] = "concept"
    data["name"] = f"{data.get('name') or template} (copy: {new_id})"
    lineage = data.setdefault("lineage", {})
    if isinstance(lineage, dict):
        lineage["derived_from"] = [template]
    # Mesh files and other per-design data travel with the copy; README, reviews, CHANGELOG and baseline don't.
    shutil.copytree(src_dir, target_dir, ignore=shutil.ignore_patterns("plane.yaml", "README.md", "*.md", "__pycache__", "CHANGELOG.yaml", "baseline.json"))
    text = dump(data)
    lines = text.splitlines(keepends=True)
    while lines and lines[0].startswith("#"):  # drop the template's file header (e.g. "GENERATED: edit the importer")
        lines.pop(0)
    head = f"# Copied from designs/{template} by `plane new`; edit freely.\n"
    (target_dir / "plane.yaml").write_bytes((head + "".join(lines)).encode("utf-8"))
    return target_dir / "plane.yaml"


BLANK_DESIGN_TEXT = """# Blank design from `plane design new --blank`. Add parts with `plane design add`, change values with `plane design set`.
schema_version: "1.3"
id: <id>
name: "<id>"
status: concept
description: "Blank start: one placeholder root component `datum` (a 1 g point mass). Add the real root component, point `root` at it, then remove `datum`."
lineage: {derived_from: [], inspired_by: []}
morphology: {lift: fixed-wing, vtol_method: none, tail: conventional, propulsion_count: 1}
root: datum
components:
  - id: datum
    type: other
    geometry: {point_mass: {}}
    position: [0, 0, 0]
    mass_g: 1
attachments: []
"""


def new_blank_design(new_id: str) -> Path:
    """Write designs/NEW_ID/plane.yaml only: a minimal valid design with one placeholder root `datum`; return its path."""
    if not ID_RE.fullmatch(new_id):
        raise ValueError(f"invalid id {new_id!r}: use lowercase letters, digits, - and _")
    target_dir = DESIGNS_DIR / new_id
    if target_dir.exists():
        raise ValueError(f"design {new_id!r} already exists")
    target_dir.mkdir(parents=True)
    path = target_dir / "plane.yaml"
    path.write_bytes(BLANK_DESIGN_TEXT.replace("<id>", new_id).encode("utf-8"))
    return path


@cli.command("build-index")
@click.option("--out", "out_dir", type=click.Path(file_okay=False), required=True,
              help="Directory to write per-design artifacts and index.json into.")
@click.option("--design", "wanted", multiple=True, help="Design folder name to build (repeatable); default: every design.")
@click.option("--archived", "with_archived", is_flag=True, help="Also build archived designs (status: retired).")
def build_index_cmd(out_dir, wanted, with_archived):
    """Export glb, scorecard and mass for every design (or only the --design ones), then write index.json."""
    from .index import design_entry, error_entry, index_extras
    designs = list_designs()
    if with_archived:
        designs = sorted(designs + archived_designs())
    if wanted:
        names = {p.parent.name for p in designs}
        missing = [w for w in wanted if w not in names]
        if missing:
            _fail(f"unknown design(s): {', '.join(missing)}; have: {', '.join(sorted(names))}")
        designs = [p for p in designs if p.parent.name in wanted]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    from .geom import overlay
    ok, why = overlay.output_allowed(out)
    if not ok:
        used = {}
        for p in designs:
            try:
                d = load_design(p)
            except Exception:  # noqa: BLE001
                continue
            parts = overlay.design_overlay_parts(d)
            if parts:
                used[str(d.data.get("id", p.parent.name))] = parts
        if used:
            _fail("designs use licensed CAD overlay parts (" + "; ".join(f"{k}: {', '.join(v)}" for k, v in used.items())
                  + f"); build-index --out must point outside the repository or at an ignored folder ({why})")
    entries = []
    for p in designs:
        fallback_id = p.parent.name
        try:
            design = load_design(p)
        except Exception as e:  # noqa: BLE001
            entries.append(error_entry(fallback_id, str(e)))
            continue
        try:
            entries.append(design_entry(design, out))
        except Exception as e:  # noqa: BLE001
            entries.append(error_entry(str(design.data.get("id", fallback_id)), str(e), design.data))
    archived_ids = {p.parent.name for p in archived_designs()}
    for p, entry in zip(designs, entries):
        if p.parent.name in archived_ids:
            entry["archived"] = True
    index = {"designs": entries, **index_extras(entries, DESIGNS_DIR.parent, public=True)}
    (out / "index.json").write_text(_dumps(index) + "\n")
    click.echo(str(out / "index.json"))


@cli.command("build-branches")
@click.option("--out", "out_dir", type=click.Path(file_okay=False), required=True,
              help="Directory to write branches.json and branches/<slug>/ into.")
@click.option("--repo", "repo_dir", type=click.Path(file_okay=False, exists=True), default=None,
              help="Git repository to read (default: this checkout).")
@click.option("--base", default=None, help="Base branch (default: origin/main, else main).")
@click.option("--local", "include_local", is_flag=True, help="Also list local branches.")
@click.option("--fetch", is_flag=True, help="Run git fetch --prune origin first.")
@click.option("--max-branches", default=20, show_default=True, type=int)
def build_branches_cmd(out_dir, repo_dir, base, include_local, fetch, max_branches):
    """Build a read-only view of every branch that changes designs/ (branches.json + branches/<slug>/index.json)."""
    from .branches import build_branches
    from .design import REPO_ROOT
    try:
        build_branches(Path(repo_dir) if repo_dir else REPO_ROOT, Path(out_dir), base=base, include_local=include_local,
                       fetch=fetch, max_branches=max_branches, log=lambda m: click.echo(m, err=True))
    except ValueError as e:
        _fail(str(e))
    click.echo(str(Path(out_dir) / "branches.json"))


@cli.command("fea")
@click.argument("path", required=False)
@click.option("--part", "parts", multiple=True, help="Component id to check (repeatable).")
@click.option("--all", "all_parts", is_flag=True, help="Every printed structural part.")
@click.option("--plan", "plan_only", is_flag=True, help="Show supports and loads without running OpenCAE.")
@click.option("--setup", is_flag=True, help="Save the OpenCAE location (with --opencae-python / --opencae-root).")
@click.option("--opencae-python", default=None, help="Python of the environment that has OpenCAE's libraries.")
@click.option("--opencae-root", default=None, help="OpenCAE Studio folder (the one containing opencae/).")
def fea_cmd(path, parts, all_parts, plan_only, setup, opencae_python, opencae_root):
    """Stress-check printed parts in OpenCAE Studio (finite elements, CalculiX)."""
    from . import fea
    oc = fea.find_opencae(opencae_python, opencae_root)
    if setup:
        if not oc["found"]:
            _fail(f"OpenCAE not found with python={oc['python']!r} root={oc['root']!r}")
        try:
            saved = fea.save_config(oc["python"], oc["root"])
        except ValueError as e:
            _fail(str(e))
        click.echo(f"saved {saved}")
        if not path:
            return
    if not path:
        _fail("give a design, e.g. plane fea designs/concept-a --part cge-001")
    design = _load(path)
    todo = list(parts) or (fea.eligible_parts(design) if all_parts else [])
    if not todo:
        click.echo("printed structural parts: " + ", ".join(fea.eligible_parts(design)))
        _fail("choose --part ID or --all")
    drop = fea.joint_loads(design)
    if plan_only:
        for pid in todo:
            try:
                click.echo(_dumps(fea.plan(design, pid, drop=drop)["meta"]))
            except ValueError as e:
                click.echo(f"{pid}: {e}")
        return
    if not oc["found"]:  # D37: a missing external tool is a SKIP with exit 0, not a failure
        click.echo("SKIP: OpenCAE not found: run plane fea --setup --opencae-python <python> --opencae-root <folder> once")
        return
    worst = 0
    for pid in todo:
        try:
            r = fea.run(design, pid, oc, drop=drop, log=lambda m: click.echo(m, err=True))
        except Exception as e:  # noqa: BLE001
            click.echo(f"{pid}: ERROR {e}")
            worst = max(worst, 2)
            continue
        cases = "; ".join(f"{c['name']} {c['status']}" + (f" SF {c['safety_factor_at_ultimate']}" if c['status'] != 'SKIP'
                                                          else f" ({c['message']})" if c.get("not_checked") else "")
                          for c in r["cases"])
        click.echo(f"{pid}: {r['status']}  {cases}" + (f"  ({r['error']})" if r["error"] else ""))
        worst = max(worst, 1 if r["status"] == "FAIL" else 0)
    sys.exit(worst)


@cli.command("studio")
@click.option("--port", default=8765, show_default=True, help="Local port to serve the app on.")
@click.option("--no-browser", is_flag=True, help="Don't open a browser window.")
def studio_cmd(port, no_browser):
    """Open Plane Studio: the point-and-click app (import, edit, validate, compare, export)."""
    from .studio import serve
    serve(port=port, open_browser=not no_browser)


@cli.command("schema")
def schema_cmd():
    """Print the path of the plane schema."""
    click.echo(str(SCHEMA_PATH))


@cli.group("import")
def import_group():
    """Import a design from another project."""


@import_group.command("dbf")
@click.option("--dbf-root", required=True, type=click.Path(exists=True, file_okay=False), help="DBF-Combined checkout (read only).")
@click.option("--concept", default="A", show_default=True)
@click.option("--id", "new_id", default=None, help="Design id to save as (default concept-<letter>); sets both the folder and the id.")
@click.option("--out", "out", type=click.Path(file_okay=False), default=None, help="Output folder (default designs/<id>).")
def import_dbf_cmd(dbf_root, concept, new_id, out):
    """Rebuild a DBF-Combined concept as a platform design (plane.yaml + meshes/)."""
    from .importers.dbf import import_concept
    new_id = new_id or f"concept-{concept.lower()}"
    if not ID_RE.fullmatch(new_id):
        _fail(f"invalid id {new_id!r}: use lowercase letters, digits, - and _")
    out = out or str(DESIGNS_DIR / new_id)
    p = Path(import_concept(dbf_root, concept=concept, out_dir=out, log=lambda m: click.echo(m, err=True)))
    plane = p if p.name == "plane.yaml" else Path(out) / "plane.yaml"
    text = plane.read_text()
    if not re.search(rf"(?m)^id: {re.escape(new_id)}\s*$", text):  # the importer names it after the concept
        plane.write_text(re.sub(r"(?m)^id: .*$", f"id: {new_id}", text, count=1))
    click.echo(str(plane))


@cli.group("baseline")
def baseline_group():
    """Known-failure baselines: CI fails only on regressions."""


def _designs(paths, all_designs):
    if all_designs:
        return [_load(str(p)) for p in list_designs()]
    if not paths:
        _fail("give designs, e.g. plane baseline check designs/concept-a, or --all")
    return [_load(p) for p in paths]


@baseline_group.command("update")
@click.argument("paths", nargs=-1)
@click.option("--all", "all_designs", is_flag=True, help="Every design under designs/.")
def baseline_update_cmd(paths, all_designs):
    """Record the current known failures of each design in its baseline.json."""
    from .geom import overlay
    note = overlay.ignored_note()
    if note:
        click.echo(note, err=True)
    with overlay.forced_off():
        _baseline_update_body(paths, all_designs)


def _baseline_update_body(paths, all_designs):
    refused = False
    for design in _designs(paths, all_designs):
        folder = design.path.parent
        card = validate(design)
        if snapshot(card)["blocking"]:
            first = snapshot(card)["blocking"][0]
            click.echo(f"{design.id}: refused: schema or tier errors are never baselined "
                       f"({first['check_id']}: {first['message']}); nothing written", err=True)
            refused = True
            continue
        if card.accepted:
            path = baseline_path(folder)
            if path.exists():
                path.unlink()
                click.echo(f"{design.id}: accepted; deleted {path}")
            else:
                click.echo(f"{design.id}: accepted; no baseline needed")
            continue
        path = write_baseline(folder, card)
        click.echo(f"{design.id}: wrote {path} ({len(snapshot(card)['known'])} known)")
    if refused:
        sys.exit(2)


def _md_cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _md_table(rows: list[dict]) -> list[str]:
    lines = ["| check_id | status | message | reason |", "|---|---|---|---|"]
    lines += [f"| {_md_cell(r['check_id'])} | {r['status']} | {_md_cell(r['example'])} | {_md_cell(r['reason'])} |"
              for r in rows]
    return lines


def _renamed_from(folder: str, cur: dict, ref_baselines: dict[str, dict]) -> str | None:
    """A design folder that existed at the base ref, is gone now, and had the same known keys.

    The folder name may appear in a message (e.g. "plane fea <folder> --all"), so it is masked before comparing.
    """
    def masked(keys: frozenset, name: str) -> frozenset:
        return frozenset(k.replace(name, "<design>") for k in keys)

    keys = keys_of(cur)
    if not keys:
        return None
    for old, bl in sorted(ref_baselines.items()):
        if old != folder and not (DESIGNS_DIR / old).is_dir() \
                and masked(keys_of(bl), old) == masked(keys, folder):
            return old
    return None


@baseline_group.command("check")
@click.argument("paths", nargs=-1)
@click.option("--all", "all_designs", is_flag=True, help="Every design under designs/.")
@click.option("--format", "fmt", type=click.Choice(["md", "json"]), default="md", show_default=True)
@click.option("--base-ref", default=None,
              help="Git ref (e.g. origin/main) to compare committed baselines with, for growth, renames and new designs.")
def baseline_check_cmd(paths, all_designs, fmt, base_ref):
    """Compare each design with its baseline.json; exit 1 on regressions or a missing baseline."""
    from .geom import overlay
    note = overlay.ignored_note()
    if note:
        click.echo(note, err=True)
    with overlay.forced_off():
        _baseline_check_body(paths, all_designs, fmt, base_ref)


def _baseline_check_body(paths, all_designs, fmt, base_ref):
    ref_baselines, ref_designs = baselines_at_ref(base_ref) if base_ref else ({}, set())
    reports = []
    skipped = [p.parent.name for p in archived_designs()] if all_designs else []
    for design in _designs(paths, all_designs):
        folder_path = design.path.parent
        folder = folder_path.name
        card = validate(design)
        snap = snapshot(card)
        base = read_baseline(folder_path)
        cmp = compare(snap, base)
        added, renamed, new_design, gone = [], None, False, []
        if base_ref and base is not None:
            gone = removed(ref_baselines.get(folder), base)
            if folder in ref_baselines:
                added = growth(ref_baselines[folder], base)
            else:
                renamed = _renamed_from(folder, base, ref_baselines)
                if renamed is None and folder not in ref_designs:
                    new_design = True
                elif renamed is None:
                    added = growth(None, base)
        reports.append({"design_id": design.id, "folder": folder, "accepted": snap["accepted"],
                        "known": snap["known"], "cmp": cmp, "added": added, "renamed": renamed,
                        "new_design": new_design, "removed": gone,
                        "ok": not cmp["regressions"] and not cmp["missing_baseline"]})

    if fmt == "json":
        click.echo(_dumps([{"design_id": r["design_id"], "accepted": r["accepted"],
                            "known_count": len(r["known"]), "ok": r["ok"],
                            "regressions": r["cmp"]["regressions"], "improvements": r["cmp"]["improvements"],
                            "unchanged_count": r["cmp"]["unchanged_count"],
                            "missing_baseline": r["cmp"]["missing_baseline"],
                            "growth": r["added"], "removed": r["removed"], "renamed_from": r["renamed"],
                            "new_design": r["new_design"]}
                           for r in reports]) + "\n")
    else:
        lines = ["# Baseline check", ""]
        bad = [r["design_id"] for r in reports if not r["ok"]]
        lines.append("**Result:** " + ("pass" if not bad else f"FAIL ({', '.join(bad)})"))
        for r in reports:
            cmp = r["cmp"]
            counts = {s: sum(1 for e in r["known"] if e["status"] == s) for s in (FAIL, SKIP)}
            lines += ["", f"## {r['design_id']}  (`designs/{r['folder']}`)", ""]
            if r["accepted"]:
                lines.append("Accepted. No baseline needed.")
            else:
                lines.append(f"Known results: {len(r['known'])} (FAIL {counts[FAIL]}, SKIP {counts[SKIP]}). "
                             f"Unchanged: {cmp['unchanged_count']}. Regressions: {len(cmp['regressions'])}. "
                             f"Improvements: {len(cmp['improvements'])}.")
            if r["renamed"]:
                lines += ["", f"Renamed from `{r['renamed']}`: same known failures, so nothing is listed as added."]
            if cmp["missing_baseline"]:
                lines += ["", f"**Missing baseline.json.** Run `plane baseline update designs/{r['folder']}` and commit it."]
            if cmp["regressions"]:
                lines += ["", "### Regressions", ""] + _md_table(cmp["regressions"])
            if cmp["improvements"] and cmp["regressions"]:
                lines += ["", "### Other changes (not improvements: this design also has regressions; do not lock these in yet)", ""]
                lines += _md_table(cmp["improvements"])
            elif cmp["improvements"]:
                lines += ["", f"Locked in nothing yet: run `plane baseline update designs/{r['folder']}` and commit to record the improvement.",
                          "", "### Improvements", ""] + _md_table(cmp["improvements"])
            if r["added"]:
                lines += ["", "### Known failures ADDED to the baseline in this change (reviewers: confirm each)", ""]
                lines += _md_table([{"check_id": e["check_id"], "status": e["status"], "example": e["example"],
                                     "reason": e["reason"]} for e in r["added"]])
            if r["removed"]:
                lines += ["", "### Known results REMOVED from the baseline in this change (reviewers: confirm each)", ""]
                lines += _md_table([dict(e, reason="removed") for e in r["removed"]])
            if r["new_design"]:
                n = len(r["known"])
                lines += ["", f"**New design: {n} known failures \u2014 confirm.**", ""]
                lines += _md_table([dict(e, reason="new design") for e in r["known"]])
        if skipped:
            lines.append("")
            lines += [f"{name}: archived, skipped" for name in skipped]
        click.echo("\n".join(lines) + "\n", nl=False)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            for r in reports:
                for e in r["added"]:
                    click.echo(f"::warning title=Baseline grew ({r['design_id']})::{e['check_id']} {e['example']}")

    if any(not r["ok"] for r in reports):
        sys.exit(1)


def _repo_root() -> Path:
    cwd = Path.cwd()
    for folder in [cwd, *cwd.parents]:
        if (folder / "pyproject.toml").exists():
            return folder
    return cwd


@cli.command("progress")
@click.option("--write", "write", is_flag=True, help="Write PROGRESS.md at the repo root.")
@click.option("--check", "check", is_flag=True, help="Exit 1 if PROGRESS.md differs from the generated text.")
@click.option("--today", default=None, help="Add an 'as of' line and the overdue list (YYYY-MM-DD). Default: none, so output is deterministic.")
def progress_cmd(write, check, today):
    """Print, write or check PROGRESS.md (generated from the plan, reviews and ledger)."""
    from .progress import build_progress

    if write and check:
        click.echo("plane: use --write or --check, not both", err=True)
        sys.exit(2)
    root = _repo_root()
    text = build_progress(root, today=today)
    target = root / "PROGRESS.md"
    if write:
        target.write_bytes(text.encode("utf-8"))
        click.echo("wrote PROGRESS.md")
    elif check:
        if not target.exists() or target.read_bytes() != text.encode("utf-8"):
            click.echo("PROGRESS.md is stale: run `plane progress --write` and commit it")
            sys.exit(1)
        click.echo("PROGRESS.md is up to date")
    else:
        buf = getattr(sys.stdout, "buffer", None)
        if buf is None:
            click.echo(text, nl=False)
        else:
            buf.write(text.encode("utf-8"))
            sys.stdout.flush()


def _click_param(p: ops.ParamSpec) -> click.Parameter:
    if p.type_name == "path":
        ctype = click.Path()
    elif p.type_name == "choice":
        ctype = click.Choice(list(p.choices))
    elif p.type_name == "int":
        ctype = click.INT
    elif p.type_name == "float":
        ctype = click.FLOAT
    else:
        ctype = click.STRING
    if p.kind == "argument":
        if p.type_name == "list[str]":
            return click.Argument([p.name], type=ctype, nargs=-1, required=False)
        return click.Argument([p.name], type=ctype, required=True)
    flag = f"--{p.cli_name}"
    if p.type_name == "bool":
        decl = [flag] if p.default is False else [f"{flag}/--no-{p.cli_name}"]
        return click.Option([*decl, p.name], default=p.default, is_flag=True)
    default = str(p.default) if isinstance(p.default, Path) else p.default
    if p.multiple:
        return click.Option([flag, p.name], type=ctype, multiple=True, required=p.required,
                            default=tuple(default) if default else None)
    return click.Option([flag, p.name], type=ctype, required=p.required, default=default,
                        show_default=default is not None)


def _default_text(result: ops.OpResult) -> str:
    if result.messages:
        return "\n".join(result.messages)
    return json.dumps(result.data, indent=2, default=_jsonable)


def _make_command(spec: ops.OpSpec) -> click.Command:
    def callback(**kwargs):
        as_json = kwargs.pop("json_")
        result = ops._call_spec(spec, **kwargs)
        if as_json:
            click.echo(result.to_json())
        elif result.data.get("error"):
            for m in result.messages:
                click.echo(f"plane: {m}", err=True)
        else:
            text = spec.render(result) if spec.render else _default_text(result)
            if result.ok and result.data.get("status") == "SKIP":  # D37: a skipped op says so first
                text = "SKIP: " + text
            click.echo(text.rstrip("\n"))
        if result.exit_code != 0:
            sys.exit(result.exit_code)

    params = [_click_param(p) for p in spec.params]
    params.append(click.Option(["--json", "json_"], is_flag=True, default=False,
                               help="Print the OpResult as JSON."))
    return click.Command(spec.verb, params=params, callback=callback, help=spec.summary)


class _FallbackGroup(click.Group):
    """A generated op group that still runs the old command (aliases until v1.1): when the first argument is not a
    subcommand, the whole argument list goes to the old command."""
    def __init__(self, name, legacy: click.Command):
        super().__init__(name, help=legacy.help, context_settings={"ignore_unknown_options": True})
        self._legacy = legacy

    def resolve_command(self, ctx, args):
        if args and not args[0].startswith("-") and args[0] in self.commands:
            return super().resolve_command(ctx, args)
        return self._legacy.name, self._legacy, args


def _attach_ops(group: click.Group, specs: dict[str, ops.OpSpec]) -> None:
    for spec in specs.values():
        existing = group.commands.get(spec.group)
        if existing is not None and getattr(existing, "_hangar_generated", False):
            sub = existing
        else:
            if existing is None:
                sub = click.Group(spec.group, help=f"{spec.group} operations.")
            elif type(existing) is click.Command and not existing.params:
                legacy_cb = existing.callback

                @click.pass_context
                def _run_legacy(ctx, _cb=legacy_cb):
                    if ctx.invoked_subcommand is None:
                        _cb()

                sub = click.Group(spec.group, help=existing.help, invoke_without_command=True,
                                  callback=_run_legacy)
            elif type(existing) is click.Command:
                sub = _FallbackGroup(spec.group, existing)
            else:
                raise RuntimeError(f"op {spec.name!r} collides with existing command {spec.group!r}")
            sub._hangar_generated = True
            group.add_command(sub, spec.group)
        sub.add_command(_make_command(spec), spec.verb)


_attach_ops(cli, ops.registry())


BENCH_LOG_ENV = "PLANE_BENCH_LOG"


def _log_invocation() -> None:
    """T54: when the bench grader sets PLANE_BENCH_LOG, append this command (argv and cwd) to that file as one JSON line before it runs."""
    path = os.environ.get(BENCH_LOG_ENV)
    if path:
        try:
            with open(path, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps({"argv": sys.argv[1:], "cwd": str(Path.cwd())}) + "\n")
        except OSError as e:      # T93: one line, not a traceback; the command does not run unlogged
            click.echo(f"plane: cannot write {BENCH_LOG_ENV} {path}: {e.strerror or e}", err=True)
            sys.exit(2)


def main():
    _log_invocation()
    cli()


if __name__ == "__main__":
    main()

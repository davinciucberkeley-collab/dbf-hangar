"""Archived designs (status: retired, D129): hidden from listings and CI work, still on disk and validatable."""
from __future__ import annotations

import json
import shutil
import time

import yaml
from click.testing import CliRunner

from hangar import cli, design as design_mod, studio
from hangar.design import DESIGNS_DIR, REPO_ROOT, SCHEMA_PATH, archived_designs, list_designs
from hangar.ids import DEFAULT_TEMPLATE

ARCHIVED = {"c0-a1", "c0-a2", "c0-a3", "c0-lift-cruise", "tiltwing-cakir",
            "concept-a-param", "concept-a-test-refactor", "example-tailsitter-wing"}  # + D133 (Tristan P348)


def test_list_designs_hides_archived():
    shown = {p.parent.name for p in list_designs()}
    assert not shown & ARCHIVED
    assert DEFAULT_TEMPLATE in shown and DEFAULT_TEMPLATE not in ARCHIVED   # the default template must be a live design
    assert {p.parent.name for p in archived_designs()} == ARCHIVED
    assert {p.parent.name for p in list_designs(include_archived=True)} >= ARCHIVED


def test_design_list_cli_hides_and_all_shows():
    runner = CliRunner()
    plain = runner.invoke(cli.cli, ["design", "list"]).output
    assert not any(i in plain.split() for i in ARCHIVED), plain
    full = runner.invoke(cli.cli, ["design", "list", "--all"]).output
    assert all(i in full.split() for i in ARCHIVED), full
    assert "retired" in full


def test_baseline_check_all_skips_archived(monkeypatch):
    monkeypatch.setattr(cli, "_designs", lambda paths, all_designs: [])
    r = CliRunner().invoke(cli.cli, ["baseline", "check", "--all", "--format", "md"])
    assert r.exit_code == 0, r.output
    for i in ARCHIVED:
        assert f"{i}: archived, skipped" in r.output
        assert f"## {i} " not in r.output


def test_archived_still_parse_t0():
    import jsonschema
    from hangar.geom.params import resolve_references   # same "$name" resolution as checks.tier0_schema
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    for p in archived_designs():
        jsonschema.validate(resolve_references(yaml.safe_load(p.read_text(encoding="utf-8"))), schema)


def test_archived_validate_on_demand():
    r = CliRunner().invoke(cli.cli, ["design", "validate", str(DESIGNS_DIR / "tiltwing-cakir"), "--tier", "0"])
    assert r.exception is None or isinstance(r.exception, SystemExit), r.output
    assert "Traceback" not in r.output


def test_studio_scan_marks_archived_without_checks(tmp_path, monkeypatch):
    designs = tmp_path / "designs"
    shutil.copytree(DESIGNS_DIR / "tiltwing-cakir", designs / "tiltwing-cakir")
    for mod in (design_mod, studio):
        monkeypatch.setattr(mod, "DESIGNS_DIR", designs, raising=False)
    monkeypatch.setattr(studio, "STUDIO_DIR", tmp_path / ".studio")
    monkeypatch.setattr(studio, "DATA_DIR", tmp_path / ".studio" / "data")
    monkeypatch.setattr(studio, "CACHE_FILE", tmp_path / ".studio" / "cache.json")
    s = studio.Studio()
    time.sleep(0.2)
    e = s.index()["designs"][0]
    assert e["id"] == "tiltwing-cakir" and e["archived"] is True and not e["pending"] and not e.get("glb")
    assert not s.jobs


def test_viewer_picker_filters_archived():
    js = (REPO_ROOT / "viewer" / "app.js").read_text(encoding="utf-8")
    assert "d.archived" in js and "get('archived') === '1'" in js
    assert "visible()" in js


def test_build_index_skips_archived(tmp_path, monkeypatch):
    from hangar import index as index_mod
    monkeypatch.setattr(index_mod, "design_entry", lambda design, out: {"id": design.data["id"], "name": "", "status": "", "morphology": {}})
    out = tmp_path / "o"
    r = CliRunner().invoke(cli.cli, ["build-index", "--out", str(out)])
    assert r.exit_code == 0, r.output
    ids = {d["id"] for d in json.loads((out / "index.json").read_text())["designs"]}
    assert ids and not ids & ARCHIVED
    out2 = tmp_path / "o2"
    r = CliRunner().invoke(cli.cli, ["build-index", "--out", str(out2), "--archived"])
    assert r.exit_code == 0, r.output
    ids2 = {d["id"] for d in json.loads((out2 / "index.json").read_text())["designs"]}
    assert ARCHIVED <= ids2


def test_viewer_reload_falls_back_to_visible():
    js = (REPO_ROOT / "viewer" / "app.js").read_text(encoding="utf-8")
    start = js.index("async function reload")
    body = js[start:js.index("window.planeViewer", start)]
    assert "state.index.designs[0]" not in body
    assert "visible()[0]" in body

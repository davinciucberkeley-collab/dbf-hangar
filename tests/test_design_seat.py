"""T176 / D127: `design seat` puts an internal part on a wall of a hollow host and writes the joint point."""
import shutil
from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from hangar.ops import call
from hangar.design import load_design
from hangar.checks import validate
from hangar.ops.bay import _support_geometry

FIX = Path(__file__).parent / "fixtures" / "seat"
ROOT = Path(__file__).parent.parent


def scratch(tmp_path):
    shutil.copytree(FIX, tmp_path / "f")
    return tmp_path / "f"


def run(folder, comp, **kw):
    return call("design.seat", path=str(folder), component=comp, host="host", why="x", **kw)


def _doc(folder):
    return yaml.safe_load((folder / "plane.yaml").read_text(encoding="utf-8"))


def _pos(folder, cid):
    return next(c for c in _doc(folder)["components"] if c["id"] == cid)["position"]


def _loc(folder, aid):
    return next(a for a in _doc(folder)["attachments"] if a["id"] == aid)["location"]


def test_seat_block_on_floor(tmp_path):
    f = scratch(tmp_path)
    r = run(f, "block", joint="host-block")
    assert r.ok, r.messages
    d = r.data
    assert d["moved_mm"] == pytest.approx(32.0, abs=1e-3)
    assert d["new_position"] == [10, 5, -22]
    assert d["joint_point"][2] == pytest.approx(-27.5, abs=1e-3)
    assert abs(d["joint_point"][0] - 9.4) < 3 and abs(d["joint_point"][1] - 5.3) < 3
    assert d["cg_over_support"] is True
    assert d["overlap_after_mm3"] == 0
    assert d["gap_after_mm"] == pytest.approx(0, abs=0.01)
    assert d["support"]["count"] >= 100
    assert _pos(f, "block") == [10, 5, -22]
    assert _loc(f, "host-block") == d["joint_point"]


def test_seat_plate_on_top(tmp_path):
    f = scratch(tmp_path)
    r = run(f, "plate", joint="host-plate")
    assert r.ok, r.messages
    d = r.data
    assert d["moved_mm"] == pytest.approx(8.0, abs=1e-3)
    assert d["new_position"] == [-20, 0, 32]
    assert d["joint_point"][2] == pytest.approx(29.5, abs=1e-3)
    assert d["cg_over_support"] is True


def test_seat_dir_sideways(tmp_path):
    f = scratch(tmp_path)
    r = run(f, "block", along="0,1,0")
    assert r.ok, r.messages
    assert r.data["moved_mm"] == pytest.approx(32.0, abs=1e-3)
    assert r.data["new_position"] == [10, 37, 10]
    assert r.data["joint_point"][1] == pytest.approx(47.5, abs=1e-3)


def test_seat_none_sets_only_the_joint(tmp_path):
    f = scratch(tmp_path)
    before = _doc(f)
    r = run(f, "tab", move="none", joint="host-tab")
    assert r.ok, r.messages
    d = r.data
    assert d["new_position"] == d["old_position"] == [0, 44, 0]
    assert d["moved_mm"] == 0
    x, y, z = d["joint_point"]
    assert 47.0 <= y <= 47.6 and -10 <= x <= 10 and -5 <= z <= 5
    for a in before["attachments"]:
        if a["id"] == "host-tab":
            a["location"] = d["joint_point"]
    assert _doc(f) == before


def test_seat_is_idempotent(tmp_path):
    f = scratch(tmp_path)
    for comp, kw in (("block", dict(joint="host-block")), ("tab", dict(move="none", joint="host-tab"))):
        assert run(f, comp, **kw).ok
        snap = [(f / n).read_bytes() for n in ("plane.yaml", "CHANGELOG.yaml")]
        r = run(f, comp, **kw)
        assert r.ok and r.data["changed"] is False
        assert r.data["moved_mm"] < 0.01
        assert [(f / n).read_bytes() for n in ("plane.yaml", "CHANGELOG.yaml")] == snap


def test_seat_one_changelog_entry_pair(tmp_path):
    f = scratch(tmp_path)
    assert run(f, "block", joint="host-block").ok
    log = yaml.safe_load((f / "CHANGELOG.yaml").read_text(encoding="utf-8"))
    entries = log["entries"] if isinstance(log, dict) else log
    assert len(entries) == 2
    assert all(e["kind"] == "modify" and e["why"] == "x" for e in entries)


def _t1_fails(f):
    card = validate(load_design(f / "plane.yaml"), 1)
    return [r for t in card.tiers for r in t.results if r.status == "FAIL" and r.check_id.startswith("T1")]


def test_seat_t1_clean_after_seating(tmp_path):
    f = scratch(tmp_path)
    before = _t1_fails(f)
    assert len(before) == 3, [(r.check_id, r.message) for r in before]
    assert run(f, "block", joint="host-block").ok
    assert run(f, "plate", joint="host-plate").ok
    assert run(f, "tab", move="none", joint="host-tab").ok
    after = _t1_fails(f)
    assert after == [], [(r.check_id, r.message) for r in after]


def test_cg_over_support_warns(tmp_path):
    f = scratch(tmp_path)
    p = f / "plane.yaml"
    t = p.read_text(encoding="utf-8")
    assert "position: [-20, 0, 40]" in t
    p.write_text(t.replace("position: [-20, 0, 40]", "position: [110, 0, 40]"), encoding="utf-8")
    r = run(f, "plate", joint="host-plate")
    assert r.ok, r.messages
    d = r.data
    assert d["cg_over_support"] is False
    assert d["support"]["count"] >= 3
    assert 3.5 <= d["support"]["span_mm"][0] <= 5.01
    assert any(m.startswith("WARN cg_over_support") for m in r.messages)
    assert _pos(f, "plate") == d["new_position"] != [110, 0, 40]


def test_seat_refusals(tmp_path):
    f = scratch(tmp_path)
    snap = (f / "plane.yaml").read_bytes()
    cases = [
        (call("design.seat", path=str(f), component="plate", host="host", along="0,0,1", why="x"), "no surface of host"),
        (call("design.seat", path=str(f), component="tab", host="host", why="x"), "overlaps host"),
        (call("design.seat", path=str(f), component="block", host="host", move="none", joint="nope", why="x"), "--joint"),
        (call("design.seat", path=str(f), component="block", host="plate", move="none", why="x"), "--joint"),
        (call("design.seat", path=str(f), component="block", host="host", along="0,0,0", why="x"), "--along"),
        (call("design.seat", path=str(f), component="block", host="host", why=""), ""),
    ]
    for r, frag in cases:
        assert r.ok is False and r.data["error"] == "input", r.messages
        assert frag in " ".join(r.messages)
    assert (f / "plane.yaml").read_bytes() == snap
    assert not (f / "CHANGELOG.yaml").exists()


def test_cli_and_docs():
    assert "plane design seat" in (ROOT / "docs" / "team-guide.md").read_text(encoding="utf-8")
    assert "### `plane design seat`" in (ROOT / "docs" / "cli.md").read_text(encoding="utf-8")


def test_seat_refusals_several_joints_and_far_gap(tmp_path):
    f = scratch(tmp_path)
    p = f / "plane.yaml"
    t = p.read_text(encoding="utf-8")
    t = t.replace("attachments:\n", "attachments:\n  - {id: host-block-2, parent: host, child: block, method: tape, location: [10, 5, 10], embed_ok: true, rated_load_n: 5}\n")
    p.write_text(t, encoding="utf-8")
    snap = p.read_bytes()
    r = call("design.seat", path=str(f), component="block", host="host", why="x")
    assert r.ok is False and r.data["error"] == "input" and "several attachments" in " ".join(r.messages)
    r = call("design.seat", path=str(f), component="block", host="host", move="none", why="x")
    assert r.ok is False and r.data["error"] == "input" and "several attachments" in " ".join(r.messages)
    # block floats 12 mm above the cavity floor: --move none refuses, the gap is above the attach tolerance
    r = call("design.seat", path=str(f), component="block", host="host", move="none", joint="host-block", why="x")
    assert r.ok is False and r.data["error"] == "input" and "attach tolerance" in " ".join(r.messages)
    assert p.read_bytes() == snap and not (f / "CHANGELOG.yaml").exists()


def test_cg_warning_is_actionable(tmp_path):
    f = scratch(tmp_path)
    p = f / "plane.yaml"
    p.write_text(p.read_text(encoding="utf-8").replace("position: [-20, 0, 40]", "position: [110, 0, 40]"), encoding="utf-8")
    d = run(f, "plate", joint="host-plate").data
    assert 3.5 <= d["support"]["strip_mm"] <= 5.01
    assert d["footprint_gap_mm"] == pytest.approx(0.0, abs=0.01)
    assert 10.0 <= d["cg_offset_mm"] <= 11.0


def test_strip_is_minimum_hull_width():
    meshes = [trimesh.creation.box((10, 10, 10))]
    d = np.array([0.0, 0.0, -1.0])
    support = np.array([[0, 0, 0], [10, 10, 0], [1, 0, 0], [11, 10, 0]], float)
    assert _support_geometry(meshes, support, d)[2] == pytest.approx(0.7071, abs=0.01)
    support = np.array([[0, 0, 0], [20, 0, 0], [0, 4, 0], [20, 4, 0]], float)
    assert _support_geometry(meshes, support, d)[2] == pytest.approx(4.0, abs=0.01)

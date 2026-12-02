"""T180: `design set` recomputes interference only for pairs that can differ between the old and the new state."""
from __future__ import annotations

import copy
import itertools
import json
import shutil
from pathlib import Path

import pytest

from hangar import design as design_mod
from hangar import yamlfast
from hangar.checks import interference_rows
from hangar.design import Design, load_standards
from hangar.geom import resolve
from hangar.geom.resolve import _interference, _pair_dirty, resolve_design_data
from hangar.ops import call

KEY = lambda c, base: json.dumps(c["geometry"], sort_keys=True)   # noqa: E731


def box(cid, x, size=(10, 10, 10), typ="structure", rot=None):
    c = {"id": cid, "type": typ, "geometry": {"box": {"size": list(size)}}, "position": [x, 0, 0]}
    if rot:
        c["rotation_deg"] = rot
    return c


def world(a=0, b=30, c=60, atts=None):
    return {"components": [box("a", a), box("b", b), box("c", c)], "attachments": atts or []}


def dirty3(old, new):
    d = _pair_dirty(old, new, ".", content_key=KEY)
    return d("a", "b"), d("a", "c"), d("b", "c")


def test_pair_dirty_three_boxes():
    assert dirty3(world(), world()) == (False, False, False)
    assert dirty3(world(), world(c=70)) == (False, True, True)
    assert dirty3(world(), world(a=10, b=40)) == (False, True, True)
    new = world(a=10, b=40)
    new["components"][0]["rotation_deg"] = [0, 0, 5]
    assert dirty3(world(), new)[0] is True
    new = world()
    new["components"][1]["geometry"]["box"]["size"] = [10, 10, 12]
    assert dirty3(world(), new) == (True, False, True)
    new = world()
    new["components"][2]["type"] = "other"
    assert dirty3(world(), new) == (False, True, True)
    att = {"id": "j", "parent": "a", "child": "b", "method": "glued", "location": [1, 0, 0]}
    att2 = dict(att, location=[2, 0, 0])
    assert dirty3(world(atts=[att]), world(atts=[att2])) == (True, False, False)
    assert dirty3(world(atts=[att]), world(atts=[copy.deepcopy(att)])) == (False, False, False)
    new = world()
    del new["components"][2]
    assert dirty3(world(), new)[1:] == (True, True)
    d = _pair_dirty(world(), world(), ".", content_key=lambda c, base: None if c["id"] == "b" else KEY(c, base))
    assert d("a", "b") and d("b", "c") and not d("a", "c")


def test_default_unchanged():
    d = design_mod.load_design(design_mod.REPO_ROOT / "designs" / "example-tailsitter-wing")
    std = load_standards()
    full = interference_rows(d, std)
    same = interference_rows(d, std, skip_pair=lambda a, b: False)
    assert [(r.check_id, r.message) for r in full] == [(r.check_id, r.message) for r in same]


def _edit(tmp_path, name, key, value):
    dst = tmp_path / name
    shutil.copytree(design_mod.REPO_ROOT / "designs" / name, dst, ignore=shutil.ignore_patterns("fea"))
    old_text = (dst / "plane.yaml").read_text(encoding="utf-8")
    r = call("design.set", path=str(dst), key=key, value=value, why="t180 test")
    assert r.ok, r.messages
    return dst, old_text, (dst / "plane.yaml").read_text(encoding="utf-8")


@pytest.mark.slow
@pytest.mark.parametrize("name,key,value,regen", [
    ("concept-a-param", "parameters.span_mm", "940", {"wng-001", "wng-002", "fin-001-l", "fin-001-r"}),
    ("c172-rc", "components[tail-fixed].position", "[645, 0, 0]", {"tail-fixed"}),
])
def test_filtered_rows_equal_full_recompute(tmp_path, monkeypatch, name, key, value, regen):
    """Filtered `_interference` equals the full recompute (moved, joints, new, cleared) and calls _min_distance less.
    Recomputed pairs: every pair with a regenerated part, plus pairs whose relative pose changed (numbers printed with -s)."""
    from hangar import checks
    dst, old_text, new_text = _edit(tmp_path, name, key, value)
    plane = dst / "plane.yaml"
    old, oe = resolve_design_data(yamlfast.safe_load(old_text), dst)
    new, ne = resolve_design_data(yamlfast.safe_load(new_text), dst)
    assert not oe and not ne
    calls = []
    real = checks._min_distance
    monkeypatch.setattr(checks, "_min_distance", lambda *a, **k: (calls.append(1), real(*a, **k))[1])

    def run():
        calls.clear()
        inter = {"moved": [], "joints": [], "new": [], "cleared": []}
        _interference(old, new, plane, inter)
        return inter, len(calls)

    filtered, n_f = run()
    monkeypatch.setattr(resolve, "_pair_dirty", lambda *a, **k: (lambda x, y: True))
    full, n_full = run()
    monkeypatch.undo()
    assert filtered == full
    assert n_f < n_full if name == "concept-a-param" else n_f <= n_full, (n_f, n_full)   # c172: one part moves, every pair with it is dirty
    dirty = _pair_dirty(old, new, dst)
    ids = [c["id"] for c in new["components"]]
    pairs = list(itertools.combinations(ids, 2))
    recomputed = [p for p in pairs if dirty(*p)]
    moved = set(filtered["moved"])
    with_moved = [p for p in pairs if set(p) & moved]
    with_regen = [p for p in pairs if set(p) & regen]
    print(name, "regen", len(with_regen), "recomputed", len(recomputed), "moved", len(with_moved), "calls", n_f, n_full)
    assert set(with_regen) <= set(recomputed)
    assert len(with_regen) <= len(recomputed) <= len(with_moved)

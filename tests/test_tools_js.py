"""viewer/tools.js: the tool list shared by the home page and the viewer's Tools menu, the default design and the home page's claim helpers. Needs node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
LIB = (VIEWER / "tools.js").as_uri()
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def _run(expr):
    code = f"import * as m from '{LIB}'; console.log(JSON.stringify({expr}));"
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def test_default_design_prefers_the_named_one_then_the_first_that_loads():
    assert _run("m.defaultDesign([{id:'x'},{id:'concept-a-reborn'}])") == "concept-a-reborn"
    assert _run("m.defaultDesign([{id:'x',error:'boom'},{id:'y',archived:true},{id:'z'}])") == "z"
    assert _run("m.defaultDesign([{id:'x'},{id:'concept-a-reborn',error:'boom'}])") == "x"
    assert _run("m.defaultDesign([{id:'x',error:'boom'}])") == "x"
    assert _run("[m.defaultDesign([]), m.defaultDesign(undefined)]") == [None, None]


def test_tools_for_filters_by_design_and_fills_the_design_id():
    a = _run("m.toolsFor('concept-a-reborn')")
    c = _run("m.toolsFor('c172-rc')")
    assert {"model", "film", "fly", "sims", "proof"} <= {t["id"] for t in a}
    assert not {"film", "fly", "sims", "proof", "explorer"} & {t["id"] for t in c}
    assert next(t for t in c if t["id"] == "model")["href"] == "index.html#m=designs&d=c172-rc"
    assert all("{d}" not in t["href"] for t in a + c)
    ids = [t["id"] for t in a]
    assert len(ids) == len(set(ids))


def test_local_tool_pages_exist():
    for t in _run("m.TOOLS"):
        if t.get("external"):
            assert t["href"].startswith("https://")
            continue
        page = t["href"].split("#")[0]
        assert (VIEWER / page).exists() or (VIEWER / page / "index.html").exists(), t["href"]


def test_short_title_and_tightest():
    assert _run("m.shortTitle('Cruise time to BATT_LOW at the predicted mass')") == "Cruise time to BATT_LOW"
    assert _run("m.shortTitle('One motor at the scheduled spin cap (Lua, D-277)')") == "One motor at the scheduled spin cap"
    long = _run("m.shortTitle('A very long claim title that keeps going well past the forty character mark')")
    assert len(long) <= 41 and long.endswith("…")
    claims = ("[{id:'a',title:'1.3 x clean stall speed at the gate',value:17.95,limit:{op:'<=',value:18},margin:0.003},"
              "{id:'b',title:'1.3 x clean stall speed at the predicted mass',value:17.9,limit:{op:'<=',value:18},margin:0.006},"
              "{id:'c',title:'Cruise time',value:203,limit:{op:'>=',value:201},margin:0.009},"
              "{id:'d',title:'Abs margin',value:1,limit:{op:'<=',value:0},margin:0.001,margin_abs:true},"
              "{id:'e',title:'No numbers',value:null,limit:null,margin:null},"
              "{id:'f',title:'Failing',value:5,limit:{op:'<=',value:4},margin:-0.25}]")
    assert [c["id"] for c in _run(f"m.tightest({claims})")] == ["f", "a", "c"]
    assert _run("m.tightest(undefined)") == []

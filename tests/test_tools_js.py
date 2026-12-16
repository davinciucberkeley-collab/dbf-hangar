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


def test_limit_rows_sort_thinnest_first_and_keep_rows_without_a_margin_last():
    claims = ("[{id:'b',title:'B',value:1,limit:{op:'<=',value:2},margin:0.5,computed_status:'PASS'},"
              "{id:'n',title:'N',value:null,limit:null,margin:null,computed_status:'PROPOSED'},"
              "{id:'a',title:'A',value:1,limit:{op:'<=',value:1.01},margin:0.01,computed_status:'STALE'},"
              "{id:'x',title:'X',value:3,limit:{op:'<=',value:2},margin:-0.5,computed_status:'FAIL'},"
              "{id:'k',title:'K',value:1,limit:{op:'<=',value:0},margin:0.2,margin_abs:true,status:'PASS'}]")
    rows = _run(f"m.limitRows({claims})")
    assert [r["id"] for r in rows] == ["x", "a", "b", "k", "n"]
    assert [r["checked"] for r in rows] == [True, False, True, True, False]
    assert rows[3]["margin"] is None and rows[3]["status"] == "PASS"
    assert _run("m.limitRows(undefined)") == []


def test_framed_pages_come_only_from_the_tool_list():
    frame = (VIEWER / "frame.js").as_uri()
    code = (f"import {{ framed }} from '{frame}'; import {{ TOOLS }} from '{LIB}';"
            "console.log(JSON.stringify([framed('#sims').id, framed('#https://example.com').id, framed('').id,"
            "TOOLS.filter((t) => t.frame).every((t) => t.href.startsWith('frame.html#') && t.frame.startsWith('https://') && !t.external)]));")
    out = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    first = _run("m.TOOLS.find((t) => t.frame).id")
    assert out == ["sims", first, first, True]


def test_framed_address_asks_for_the_hangar_look_before_the_fragment():
    frame = (VIEWER / "frame.js").as_uri()
    code = (f"import {{ skinned }} from '{frame}';"
            "console.log(JSON.stringify([skinned('https://x.test/site/#sims', 'light'), skinned('https://x.test/site/', 'dark'),"
            "skinned('https://x.test/site/?a=1#p', 'anything')]));")
    out = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert out == ["https://x.test/site/?skin=hangar&theme=light#sims", "https://x.test/site/?skin=hangar&theme=dark",
                   "https://x.test/site/?a=1&skin=hangar&theme=dark#p"]


def test_viewer_loads_the_hangar_skin_after_its_own_stylesheet():
    html = (VIEWER / "index.html").read_text(encoding="utf-8")
    assert (VIEWER / "skin.css").is_file() and html.index('href="style.css"') < html.index('href="skin.css"')


def test_pill_frames_start_on_the_old_tab_stretch_midway_and_end_in_place():
    pill = (VIEWER / "pill.js").as_uri()
    code = (f"import {{ pillFrames }} from '{pill}';"
            "const right = pillFrames({ l: 0, w: 100 }, { l: 200, w: 50 }), left = pillFrames({ l: 200, w: 50 }, { l: 0, w: 100 });"
            "console.log(JSON.stringify([right.map((f) => f.transform), left.map((f) => f.transform)]));")
    right, left = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert right[0] == "translateX(-200px) scale(2, 1)" and right[2] == "translateX(0px) scale(1, 1)"
    assert left[0] == "translateX(200px) scale(0.5, 1)" and left[2] == "translateX(0px) scale(1, 1)"
    # midway: left edge half way (100), right edge 78 % of the way (217), so 117 wide against 50 at the end, and 8 % flatter
    assert right[1] == "translateX(-100px) scale(2.34, 0.92)" and left[1].endswith(", 0.92)")

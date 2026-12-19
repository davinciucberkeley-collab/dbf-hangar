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


def test_only_the_two_entries_under_tools_leave_the_hangar():
    tools = _run("m.TOOLS.map((t) => [t.id, t.group, t.href, !!t.external])")
    assert sorted(t[0] for t in tools if t[3]) == ["cae", "explorer"]
    assert all(t[1] == "Tools" and t[2].startswith("https://") for t in tools if t[3])
    assert all(not t[2].startswith("http") for t in tools if not t[3])
    assert {t[0]: t[2] for t in tools if t[0] in ("sims", "proof", "story")} == {"sims": "xp/#sims", "proof": "xp/#proof", "story": "xp/#decision"}
    assert not (VIEWER / "frame.html").exists()


def test_copied_explorer_sections_are_in_the_viewer_with_the_hangar_header():
    page = (VIEWER / "xp" / "index.html").read_text(encoding="utf-8")
    assert 'class="xp-bar"' in page and 'href="../home.html"' in page and "skin-hangar" in page
    for view in ("decision", "sims", "proof"):
        assert f'<section class="view" id="{view}" hidden>' in page
    for f in ("xp.js", "xp.css", "site.js", "replay.js", "hangar-skin.css", "proofs/app.js", "proofs/data/graph.js", "assets/concept-a.opt.glb", "assets/sims3d/manifest.json"):
        assert (VIEWER / "xp" / f).is_file(), f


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


def test_home_page_keeps_its_placeholder_words_unseen_until_it_is_filled_in():
    css = (VIEWER / "home.css").read_text(encoding="utf-8")
    assert ".home-page:not(.filled) main" in css and "(scripting: enabled)" in css
    assert '<body class="home-page">' in (VIEWER / "home.html").read_text(encoding="utf-8")
    assert "init().finally(() => document.body.classList.add('filled'))" in (VIEWER / "home.js").read_text(encoding="utf-8")
    # the other pages load home.css too: they must not be hidden by the home rule, and each has its own rule and sets `filled` itself
    for other in ("film", "limits", "pictures"):
        assert "home-page" not in (VIEWER / f"{other}.html").read_text(encoding="utf-8")
        assert 'class="film-page' in (VIEWER / f"{other}.html").read_text(encoding="utf-8")
        assert "init().finally(() => document.body.classList.add('filled'))" in (VIEWER / f"{other}.js").read_text(encoding="utf-8")
    assert ".film-page:not(.filled) main" in (VIEWER / "film.css").read_text(encoding="utf-8")


def test_every_hangar_page_applies_the_saved_theme_before_its_stylesheets():
    for name in ("home.html", "index.html", "film.html", "limits.html", "pictures.html"):
        page = (VIEWER / name).read_text(encoding="utf-8")
        assert '<script src="theme.js"></script>' in page, name
        assert page.index('<script src="theme.js"></script>') < page.index('rel="stylesheet"'), name
    assert "localStorage.getItem('plane-theme')" in (VIEWER / "theme.js").read_text(encoding="utf-8")
    xp = (VIEWER / "xp" / "index.html").read_text(encoding="utf-8")
    assert xp.index("localStorage.getItem('plane-theme')") < xp.index('rel="stylesheet"')


def test_page_changes_hold_the_old_page_and_cross_fade():
    for name in ("home", "limits", "film", "pictures"):
        page = (VIEWER / f"{name}.html").read_text(encoding="utf-8")
        tag = f'<script type="module" blocking="render" src="{name}.js"></script>'
        assert tag in page and page.index(tag) < page.index("</head>"), name
    for css in ("home.css", "skin.css", "reel/reel.css", "xp/xp.css"):
        assert "@view-transition { navigation: auto; }" in (VIEWER / css).read_text(encoding="utf-8"), css
    for css in ("home.css", "film.css"):   # a fade-in of the page body would put the empty frame back
        assert "transition: opacity" not in (VIEWER / css).read_text(encoding="utf-8").split("until")[-1], css


def test_a_page_can_never_stay_hidden_and_the_copied_page_has_a_real_head():
    # an older cached page program never sets `filled`: the stylesheet shows the page by itself after a moment
    for css in ("home.css", "film.css"):
        text = (VIEWER / css).read_text(encoding="utf-8")
        assert "animation: show-anyway 0s linear .7s forwards" in text, css
    assert "@keyframes show-anyway" in (VIEWER / "home.css").read_text(encoding="utf-8")
    xp = (VIEWER / "xp" / "index.html").read_text(encoding="utf-8")
    head = xp[:xp.index("</head>")]
    assert head.count('rel="stylesheet"') >= 6 and '<link rel="stylesheet" href="xp.css">' in head   # in the body they let a white frame through
    assert 'rel="stylesheet"' not in xp[xp.index("<body>"):]
    assert "display: block !important" in (VIEWER / "xp" / "xp.css").read_text(encoding="utf-8")


def test_home_shows_its_last_seen_content_at_once():
    page = (VIEWER / "home.html").read_text(encoding="utf-8")
    assert '<script src="home-first.js"></script>\n</body>' in page   # plain script at the end of the body: runs before the first frame
    first = (VIEWER / "home-first.js").read_text(encoding="utf-8")
    home = (VIEWER / "home.js").read_text(encoding="utf-8")
    assert "sessionStorage.getItem('hangar-home:' + want)" in first and "classList.add('filled')" in first
    assert "sessionStorage.setItem('hangar-home:' + (want || '')" in home
    # the saved copy is replaced, never added to; the cards are cleared only once the fresh numbers are in hand
    assert "dock.replaceChildren(...inside.map(" in home and "{ v: 2, title" in home and "snap.v !== 2" in first   # a copy saved by the earlier layout is not put back
    assert home.index("await Promise.all") < home.index("facts.replaceChildren();   // the last-seen copy")


def test_copied_page_does_not_wait_for_the_web_fonts():
    xp = (VIEWER / "xp" / "index.html").read_text(encoding="utf-8")
    line = next(l for l in xp.splitlines() if "fonts.googleapis.com/css2" in l)
    assert 'media="print" onload="this.media=\'all\'"' in line   # as a blocking stylesheet it held each page change by about 0.2 s


def test_home_is_design_e_and_only_two_links_leave_the_hangar():
    page = (VIEWER / "home.html").read_text(encoding="utf-8")
    home = (VIEWER / "home.js").read_text(encoding="utf-8")
    css = (VIEWER / "home.css").read_text(encoding="utf-8")
    assert 'id="out"' in page and 'id="go"' in page and 'id="dock"' in page and 'id="facts"' in page
    assert "tools.filter((t) => t.external)" in home and "inside = tools.filter((t) => !t.external)" in home
    assert "--mark: #ff2d8a" in css and "Instrument Serif" in css and "IBM Plex Mono" in css
    for name in ("home.html", "film.html", "limits.html", "pictures.html", "index.html"):   # every page loads the same typefaces
        assert "@fontsource-variable/archivo/index.css" in (VIEWER / name).read_text(encoding="utf-8")
    assert "#ff2d8a" in (VIEWER / "skin.css").read_text(encoding="utf-8") and "#ff2d8a" in (VIEWER / "xp" / "xp.css").read_text(encoding="utf-8")


def test_home_has_an_exploded_view_slider():
    page = (VIEWER / "home.html").read_text(encoding="utf-8")
    home = (VIEWER / "home.js").read_text(encoding="utf-8")
    assert 'id="explode" type="range"' in page and "<span>Assembled</span>" in page and "<span>Exploded</span>" in page
    assert "$('explode').oninput" in home and "addScaledVector(p.out, x * 0.8)" in home


def test_proof_chain_bar_sits_below_the_hangar_bar():
    css = (VIEWER / "xp" / "xp.css").read_text(encoding="utf-8")
    assert "html.in-hangar #proofapp { margin-top:" in css   # its Guide / Requirements / Overview switch was hidden behind the hangar bar


def test_opencae_has_a_place_in_the_hangar_that_claims_nothing():
    page = (VIEWER / "cae.html").read_text(encoding="utf-8")
    assert "Not in the hangar yet" in page and 'data-testid="cae-slot"' in page and "home-page" not in page
    assert "init().finally(() => document.body.classList.add('filled'))" in (VIEWER / "cae.js").read_text(encoding="utf-8")
    tools = _run("m.TOOLS.map((t) => [t.id, t.href, !!t.external])")
    assert ["stress", "cae.html#d={d}", False] in tools


def test_home_model_goes_back_and_turns_again_when_left_alone():
    home = (VIEWER / "home.js").read_text(encoding="utf-8")
    assert "const IDLE_MS = 5000" in home and "controls.addEventListener('end'" in home and "controls.autoRotate = !still" in home and "ease(k)" in home


def test_hangar_is_dark_unless_light_was_chosen():
    theme = (VIEWER / "theme.js").read_text(encoding="utf-8")
    assert "setAttribute('data-theme', t === 'light' ? 'light' : 'dark')" in theme and "prefers-color-scheme" not in theme
    xp = (VIEWER / "xp" / "index.html").read_text(encoding="utf-8")
    assert "if(t!=='light')t='dark';d.setAttribute('data-theme',t);" in xp


def test_home_headline_rule_does_not_reach_the_first_picture():
    css = (VIEWER / "home.css").read_text(encoding="utf-8")   # pictures.js marks its first tile .lead too
    assert ".home-page .lead { position: absolute;" in css and "\n.lead {" not in css

"""Selects, model overlays, rail glyphs, tag chips, the More panel and tree keys in his components (U20.16 Step 2c-2b)."""
from __future__ import annotations

import os

import pytest

if os.environ.get("CI"):
    import playwright.sync_api  # noqa: F401  (a missing install must fail loudly)
else:
    pytest.importorskip("playwright.sync_api")

from test_viewer_static import browser, collect, pages_base, studio_base  # noqa: E402,F401

pytestmark = pytest.mark.slow
VPJ = "window.planeViewer.vp"
SIZES = [(1440, 900), (1280, 720), (390, 800)]


def box(page, sel):
    return page.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }""", sel)


def overlap(a, b):
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return 0 if w < 1 or h < 1 else w * h


def _open(browser, base, w, h, did="example-tailsitter-wing", hash_=None, ready="designs"):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)
    page.goto(base + (hash_ or f"#m=designs&d={did}"))
    page.wait_for_selector(f'#mode-{ready}[data-ready="1"]', timeout=60000)
    if ready == "designs":
        page.wait_for_function("window.planeViewer.vp && window.planeViewer.vp.state().all.length > 0")
    return page, errors


def _lum(c):
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = [x / 255 for x in c]
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(page, sel):
    c = page.evaluate("""(s) => { const e = document.querySelector(s); const rgb = (x) => (x.match(/[\\d.]+/g) || []).map(Number).map((v, i) => (x.startsWith('color(') && i < 3 ? v * 255 : v));
        let bg = null; for (let n = e; n && !bg; n = n.parentElement) { const v = rgb(getComputedStyle(n).backgroundColor); if (v.length >= 3 && (v.length === 3 || v[3] >= 0.99)) bg = v; }
        return [rgb(getComputedStyle(e).color).slice(0, 3), (bg || [0, 0, 0]).slice(0, 3)]; }""", sel)
    a, b = _lum(c[0]), _lum(c[1])
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


# computed values of his tokens, resolved through a probe element
PROBE = """() => { const p = document.createElement('div'); document.body.append(p); const out = {};
    const get = (k, css, prop) => { p.style.cssText = css; out[k] = getComputedStyle(p)[prop]; };
    get('bg', 'background: var(--panel)', 'backgroundColor'); get('line2', 'border: 1px solid var(--line-2)', 'borderTopColor'); get('line', 'border: 1px solid var(--line)', 'borderTopColor');
    get('radius', 'border-radius: var(--radius-sm)', 'borderTopLeftRadius'); get('fg', 'color: var(--fg)', 'color');
    get('fail', 'color: var(--st-fail)', 'color'); get('warn', 'color: var(--st-unverified)', 'color');
    const b = document.querySelector('.ds-btn'); out.font = b ? getComputedStyle(b).fontFamily : ''; p.remove(); return out; }"""

SELECT_PROPS = "(s) => { const e = document.querySelector(s), c = getComputedStyle(e); return {bg: c.backgroundColor, border: c.borderTopColor, bw: c.borderTopWidth, radius: c.borderTopLeftRadius, font: c.fontFamily, color: c.color, h: e.getBoundingClientRect().height, vis: !!e.offsetParent}; }"


def _check_select(page, sel, tok):
    p = page.evaluate(SELECT_PROPS, sel)
    assert p["vis"], sel
    assert p["bg"] == tok["bg"], (sel, p, tok)
    assert p["border"] == tok["line2"] and p["bw"] == "1px", (sel, p, tok)
    assert p["radius"] == tok["radius"], (sel, p, tok)
    assert p["font"] == tok["font"], (sel, p, tok)
    assert p["color"] == tok["fg"], (sel, p, tok)
    assert 30 <= p["h"] <= 34, (sel, p)
    assert _contrast(page, sel) >= 4.5, sel


@pytest.mark.parametrize("w,h", SIZES)
def test_selects_are_his(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    tok = page.evaluate(PROBE)
    for sel in ('[data-testid="explode-level"]', '[data-testid="colour-by"]'):
        _check_select(page, sel, tok)
    for sel, bar in (('[data-testid="explode-level"]', "#explode-bar"), ('[data-testid="colour-by"]', "#colour-bar")):
        s, b = box(page, sel), box(page, bar)
        assert s["x"] >= b["x"] - 1 and s["x"] + s["w"] <= b["x"] + b["w"] + 1 and s["y"] >= b["y"] - 1 and s["y"] + s["h"] <= b["y"] + b["h"] + 1, (sel, s, b)
    page.click("#vp-toolbar details.v-more > summary")
    for sel in ('[data-testid="section-axis"]', '[data-testid="explode-strategy"]'):
        _check_select(page, sel, tok)
    page.close()
    page, errors = _open(browser, pages_base, w, h, did="mech-good")
    for sel in ('[data-testid="tl-mech"]', '[data-testid="tl-speed"]'):
        _check_select(page, sel, tok)
    page.close()
    page, errors = _open(browser, pages_base, w, h, hash_="#m=compare&a=mech-good&b=example-tailsitter-wing", ready="compare")
    for sel in ("#sel-a", "#sel-b"):
        _check_select(page, sel, tok)
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_overlays_are_his_cards(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    tok = page.evaluate(PROBE)
    page.evaluate(f'{VPJ}.select(["mount_l"])')
    page.wait_for_selector(".vp-overlay:not([hidden])")
    o = page.evaluate("(() => { const e = document.querySelector('.vp-overlay'), c = getComputedStyle(e); return {cls: e.classList.contains('v-legend'), bw: c.borderTopWidth, bc: c.borderTopColor, r: c.borderTopLeftRadius, font: c.fontFamily, dl: e.querySelectorAll('dl > dt').length, text: e.textContent}; })()")
    assert o["cls"] and o["bw"] == "1px" and o["bc"] == tok["line"] and o["r"] == tok["radius"] and o["font"] == tok["font"], (o, tok)
    assert o["dl"] >= 2 and "mount_l" in o["text"]
    wrap, ov = box(page, ".vp-wrap"), box(page, ".vp-overlay")
    assert ov["x"] >= wrap["x"] - 1 and ov["x"] + ov["w"] <= wrap["x"] + wrap["w"] + 1 and ov["y"] + ov["h"] <= wrap["y"] + wrap["h"] + 1
    page.select_option('[data-testid="colour-by"]', "status")
    page.wait_for_selector(".vp-legend2:not([hidden])")
    lg, cube = box(page, ".vp-legend2"), box(page, "#view-cube")
    assert overlap(lg, ov) == 0 and overlap(ov, cube) == 0 and overlap(lg, cube) == 0, (lg, ov, cube)
    hint = page.evaluate("(() => { const e = document.querySelector('#mode-hint'); return [e.classList.contains('v-hint'), !!e.offsetParent, !!document.querySelector('.vp-wrap').contains(e)]; })()")
    if w >= 1280:
        assert hint == [True, True, True], hint
        ht = box(page, "#mode-hint")
        assert ht["x"] + ht["w"] > wrap["x"] + wrap["w"] / 2
        assert overlap(ht, lg) == 0 and overlap(ht, ov) == 0, (ht, lg, ov)
    else:
        assert hint[0] and not hint[1], hint
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", [(1440, 900), (1280, 720)])
def test_rail_glyphs_and_states(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    tok = page.evaluate(PROBE)
    info = page.evaluate("""() => [...document.querySelectorAll('#parts-tree .row-main')].filter(e => e.offsetParent).flatMap(r => ['.eye', '.ghost'].map(s => { const b = r.querySelector(s), x = b.getBoundingClientRect();
        return {tag: b.tagName, cls: b.className, svg: !!b.querySelector('svg'), text: b.textContent.trim(), w: x.width, h: x.height, label: b.getAttribute('aria-label'), row: r.getBoundingClientRect().height}; }))""")
    assert info
    for i in info:
        assert i["tag"] == "BUTTON" and i["svg"] and i["text"] == "" and "ds-iconbtn" in i["cls"] and "v-icon" in i["cls"], i
        assert 22 <= i["w"] <= 28 and 22 <= i["h"] <= 28 and i["row"] <= 32 and i["label"], i
    assert page.evaluate("(() => { const d = document.querySelector('#parts-tree .status-dot'); return d.getBoundingClientRect().width; })()") == 8
    dots = page.evaluate("""(() => { const out = {}; for (const [k, v] of [['FAIL', 'fail'], ['WARN', 'warn']]) { const d = document.querySelector('#parts-tree .status-dot'); d.dataset.status = k; out[v] = getComputedStyle(d).backgroundColor; d.dataset.status = ''; } return out; })()""")
    assert dots["fail"] == tok["fail"] and dots["warn"] == tok["warn"], (dots, tok)
    row = '#parts-tree li[data-id="wing"]'
    assert page.get_attribute(f"{row} > .row-main .eye", "aria-pressed") == "false"
    page.click('[data-testid="eye-wing"]')
    assert page.get_attribute(row, "data-hidden") == "1" and page.get_attribute(f"{row} > .row-main .eye", "aria-pressed") == "true"
    assert float(page.evaluate("(s) => getComputedStyle(document.querySelector(s)).opacity", f"{row} > .row-main")) < 1
    page.click('[data-testid="ghost-battery"]')
    assert page.get_attribute('#parts-tree li[data-id="battery"]', "data-ghost") == "1"
    assert page.get_attribute('#parts-tree li[data-id="battery"] > .row-main .ghost', "aria-pressed") == "true"
    page.click('[data-testid="tree-show-all"]')
    page.wait_for_selector(f'{row}[data-hidden="0"]')
    assert page.get_attribute("#parts-tree li[data-id=\"battery\"]", "data-ghost") == "1"  # Show all restores hidden parts only (scene.showAll); ghosting is toggled back by the ghost button
    page.click("[data-testid=\"ghost-battery\"]")
    assert page.get_attribute("#parts-tree li[data-id=\"battery\"]", "data-ghost") == "0" and page.get_attribute("#parts-tree li[data-id=\"battery\"] > .row-main .ghost", "aria-pressed") == "false"
    assert page.get_attribute(f"{row} > .row-main .eye", "aria-pressed") == "false"
    pid = page.evaluate("(() => { const p = document.querySelector('#parts-tree li[data-id=\"flight_controller\"] .pid'); return p.scrollWidth <= p.clientWidth + 1; })()")
    assert pid
    assert errors == []
    page.close()


def test_tag_chips_are_badges(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    page.route("**/data/example-tailsitter-wing.parts.json", lambda r: (lambda resp: r.fulfill(response=resp, json={**resp.json(), "parts": [{**p, "local_only": True} if p["id"] == "mount_l" else p for p in resp.json()["parts"]]}))(r.fetch()))
    page.reload()
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_function("window.planeViewer.vp && window.planeViewer.vp.state().all.length > 0")
    page.evaluate(f"{VPJ}.moveBy('mount_l', [5, 0, 0])")
    page.wait_for_selector('#parts-tree li[data-id="mount_l"][data-moved="1"]')
    page.click('#parts-tree li[data-id="mount_l"] > .row-main')
    page.wait_for_selector('[data-testid="tag-moved"]')
    for theme in ("dark", "light"):
        if theme == "light":
            page.click('[data-testid="theme-toggle"]')
            page.wait_for_timeout(600)  # his colours transition on a theme change
        for sel in ('#parts-tree li[data-id="mount_l"] .moved-tag', '[data-testid="tag-moved"]'):
            t = page.evaluate("(s) => { const e = document.querySelector(s); return [e.classList.contains('ds-badge'), e.classList.contains('outline'), e.dataset.status, e.textContent.trim(), e.getBoundingClientRect().height]; }", sel)
            assert t[:4] == [True, True, "UNVERIFIED", "moved"] and t[4] <= 24, (sel, t)
            assert _contrast(page, sel) >= 4.5, (theme, sel)
        c = page.evaluate("(() => { const e = document.querySelector('[data-testid=\"tag-local-cad\"]'); return [e.classList.contains('ds-badge'), e.classList.contains('outline'), e.dataset.status]; })()")
        assert c == [True, True, "PROPOSED"], c
        assert _contrast(page, '[data-testid="tag-local-cad"]') >= 4.5, theme
    assert page.evaluate("getComputedStyle(document.querySelector('#parts-tree li[data-id=\"mount_r\"] .moved-tag')).display") == "none"
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", [(1440, 900), (1280, 720)])
def test_more_panel_keeps_the_cube_clickable(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    pre = box(page, "#view-cube")
    page.click("#vp-toolbar details.v-more > summary")
    panel, cube, stage = box(page, "details.v-more .v-more-panel"), box(page, "#view-cube"), box(page, ".v-stage")
    assert overlap(panel, cube) == 0, (panel, cube)
    assert panel["x"] >= stage["x"] - 1 and panel["x"] + panel["w"] <= stage["x"] + stage["w"] + 1
    assert page.evaluate("(() => { const r = document.querySelector('#view-cube').getBoundingClientRect(); const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !!e.closest('#view-cube'); })()")
    before = page.evaluate(f"{VPJ}.camera.position.toArray()")
    page.click('[data-testid="cube-front"]')
    page.wait_for_timeout(800)
    assert page.evaluate(f"{VPJ}.camera.position.toArray()") != before
    page.keyboard.press("Escape")
    assert page.evaluate("!document.querySelector('details.v-more').open")
    assert box(page, "#view-cube") == pre
    assert errors == []
    page.close()


def test_tree_arrow_keys(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    ids = lambda: page.evaluate("[...document.querySelectorAll('#parts-tree li.part-row')].filter(li => li.offsetParent).map(li => li.dataset.id)")
    focused = lambda: page.evaluate("document.activeElement.classList.contains('row-main') ? document.activeElement.parentElement.dataset.id : document.activeElement.tagName")
    row = lambda i: f'#parts-tree li[data-id="{i}"] > .row-main'
    vis = ids()
    page.focus(row(vis[0]))
    page.keyboard.press("ArrowDown")
    assert focused() == vis[1]
    page.keyboard.press("ArrowUp")
    assert focused() == vis[0]
    page.keyboard.press("ArrowUp")
    assert focused() == vis[0]  # the first row is the end: focus stays
    page.keyboard.press("End")
    assert focused() == vis[-1]
    page.keyboard.press("ArrowDown")
    assert focused() == vis[-1]
    page.keyboard.press("Home")
    assert focused() == vis[0]
    # a collapsed parent: Right expands, Right again goes to the first child, Left on the child goes to the parent, Left collapses
    page.focus(row("mount_l"))
    assert page.get_attribute('#parts-tree li[data-id="mount_l"]', "aria-expanded") == "false"
    assert "mount_l_child" not in ids()
    page.keyboard.press("ArrowRight")
    assert page.get_attribute('#parts-tree li[data-id="mount_l"]', "aria-expanded") == "true"
    page.keyboard.press("ArrowRight")
    kid = focused()
    assert kid != "mount_l" and page.evaluate("(k) => document.querySelector('#parts-tree li[data-id=\"' + k + '\"]').parentElement.closest('li').dataset.id", kid) == "mount_l"
    page.keyboard.press("ArrowLeft")
    assert focused() == "mount_l"
    page.keyboard.press("ArrowLeft")
    assert page.get_attribute('#parts-tree li[data-id="mount_l"]', "aria-expanded") == "false"
    # rows in collapsed branches are skipped
    page.focus(row("mount_l"))
    page.keyboard.press("ArrowDown")
    assert focused() == "mount_r"
    # the filter hides rows: arrows skip them
    page.fill('[data-testid="tree-filter"]', "battery")
    page.focus(row("battery"))
    page.keyboard.press("ArrowUp")
    assert focused() in ("battery", "center_body", "wing") and focused() not in ("fin_l", "fin_r", "mount_l", "mount_r"), focused()
    page.fill('[data-testid="tree-filter"]', "")
    # Enter selects, a letter does nothing
    page.focus(row("battery"))
    page.keyboard.press("x")
    assert page.evaluate(f"{VPJ}.state().selection") == []
    page.keyboard.press("Enter")
    assert page.evaluate(f"{VPJ}.state().selection") == ["battery"]
    ring = page.evaluate("(() => { const c = getComputedStyle(document.activeElement); return c.outlineStyle !== 'none' || (c.boxShadow && c.boxShadow !== 'none'); })()")
    assert ring
    assert errors == []
    page.close()


def test_one_shot_sweep_returns_to_play(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900, did="mech-good")
    txt = lambda: page.inner_text('[data-testid="tl-play"]')
    assert not page.is_checked('[data-testid="tl-loop"]')
    ended = "document.querySelector('[data-testid=\"tl-play\"]').textContent === 'Play' && (() => { const s = document.querySelector('[data-testid=\"tl-scrub\"]'); return +s.value === +s.max; })()"
    # a one-shot sweep is a few frames on mech-good: never read the in-between "Pause" label, wait for the end state
    page.click('[data-testid="tl-play"]')
    page.wait_for_function(ended, timeout=15000)
    page.click('[data-testid="tl-play"]')  # restarts from 0 and runs to the end again
    page.wait_for_function(ended, timeout=15000)
    page.check('[data-testid="tl-loop"]')
    page.click('[data-testid="tl-play"]')
    page.wait_for_timeout(4000)
    assert txt() == "Pause"
    page.click('[data-testid="tl-play"]')
    assert txt() == "Play"
    assert errors == []
    page.close()


def test_aircraft_view_tab_has_a_selected_highlight(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    bg = lambda t: page.evaluate("(t) => getComputedStyle(document.querySelector('[data-testid=\"' + t + '\"]')).backgroundColor", t)
    assert bg("single-tab") not in ("rgba(0, 0, 0, 0)", "transparent") and bg("single-tab") != bg("compare-toggle")
    page.click('[data-testid="compare-toggle"]')
    assert bg("compare-toggle") not in ("rgba(0, 0, 0, 0)", "transparent") and bg("compare-toggle") != bg("single-tab")
    assert errors == []
    page.close()


def test_hidden_part_shows_an_eye_off_icon(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    shape = lambda: page.evaluate("(() => { const s = document.querySelector('[data-testid=\"eye-wing\"] svg'); return [s.dataset.state, s.querySelectorAll('path, circle, line').length]; })()")
    on = shape()
    page.click('[data-testid="eye-wing"]')
    off = shape()
    assert on[0] != off[0] and on[1] != off[1], (on, off)
    page.click('[data-testid="tree-show-all"]')
    assert shape() == on
    assert errors == []
    page.close()

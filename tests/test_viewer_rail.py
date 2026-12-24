"""Parts rail, inspector, toolbar and status bar in Dillon's components (U20.16 Step 2b): geometry and semantics."""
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
SIZES = [(1440, 900), (1280, 720)]


def box(page, sel):
    return page.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }""", sel)


def overlap(a, b):
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return 0 if w < 1 or h < 1 else w * h


def _open(browser, base, w, h, did="example-tailsitter-wing"):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)
    page.goto(base + f"#m=designs&d={did}")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_function("window.planeViewer.vp && window.planeViewer.vp.state().all.length > 0")
    return page, errors


def _truncated(page, depth_max=1):
    """ids and types of visible rows that are cut off."""
    return page.evaluate("""(dm) => [...document.querySelectorAll('#parts-tree .row-main')].filter(e => e.offsetParent).map(e => {
        const li = e.parentElement; let d = 0; for (let u = li.parentElement; u && u.id !== 'parts-tree'; u = u.parentElement) if (u.tagName === 'UL') d++;
        const pid = e.querySelector('.pid'), pt = e.querySelector('.ptype');
        return {id: pid.textContent, depth: d, pidCut: pid.scrollWidth > pid.clientWidth + 1, typeCut: pt.scrollWidth > pt.clientWidth + 1, h: e.getBoundingClientRect().height};
    }).filter(r => r.depth <= dm * 2 + 1)""", depth_max)


@pytest.mark.parametrize("w,h", SIZES)
def test_rail_is_his_vocabulary_and_ids_are_complete(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    assert page.locator('#parts-tree label.ds-search.v-search [data-testid="tree-filter"]').count() == 1
    assert page.locator("#parts-tree label.ds-search.v-search svg").count() >= 1
    assert page.locator("#parts-tree .v-tree ul.tree-top").count() == 1
    assert page.evaluate("[...document.querySelectorAll('#parts-tree .row-main')].filter(e => e.offsetParent).every(e => e.classList.contains('v-row'))")
    assert page.locator('[data-testid="tree-show-all"].ds-btn').count() == 1
    assert page.locator("#parts-tree .v-foot").count() == 1
    rows = _truncated(page)
    assert any(r["id"] == "flight_controller" for r in rows)
    for r in rows:
        assert not r["pidCut"], r
        assert not (r["typeCut"] and r["pidCut"]), r
        assert r["h"] <= 32, r
    moved = page.evaluate("[...document.querySelectorAll('#parts-tree .moved-tag')].map(e => { const r = e.getBoundingClientRect(); return [getComputedStyle(e).display, r.width, r.height]; })")
    assert moved and all(m[0] == "none" or (m[1] == 0 and m[2] == 0) for m in moved)
    assert errors == []
    page.close()


def test_rail_states_and_semantics(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    bg = lambda sel: page.evaluate("(s) => getComputedStyle(document.querySelector(s)).backgroundColor", sel)
    row = lambda i: f'#parts-tree li[data-id="{i}"] > .row-main'
    page.click(row("mount_l"))
    assert page.get_attribute(row("mount_l"), "aria-current") == "true"
    assert page.get_attribute('#parts-tree li[data-id="mount_l"]', "aria-selected") == "true"
    page.wait_for_function("(s) => getComputedStyle(document.querySelector(s)).backgroundColor !== 'rgba(0, 0, 0, 0)'", arg=row("mount_l"), timeout=10000)  # his rows fade the background in
    assert bg(row("mount_l")) != bg(row("fin_l"))
    base = bg(row("fin_l"))
    page.hover(row("fin_l"))
    page.wait_for_function("(s) => getComputedStyle(document.querySelector(s)).backgroundColor !== 'rgba(0, 0, 0, 0)'", arg=row("fin_l"), timeout=10000)
    assert bg(row("fin_l")) != base
    page.click('[data-testid="eye-wing"]')
    assert page.get_attribute('#parts-tree li[data-id="wing"]', "data-hidden") == "1"
    assert float(page.evaluate("(s) => getComputedStyle(document.querySelector(s)).opacity", row("wing"))) < 1
    page.click('[data-testid="tree-show-all"]')
    page.wait_for_selector('#parts-tree li[data-id="wing"][data-hidden="0"]')
    assert page.get_attribute("ul.tree-top", "role") == "tree"
    assert page.evaluate("[...document.querySelectorAll('#parts-tree li.part-row')].every(e => e.getAttribute('role') === 'treeitem' && e.hasAttribute('aria-selected'))")
    assert page.evaluate("[...document.querySelectorAll('#parts-tree li.part-row')].filter(li => li.querySelector(':scope > ul')).every(li => li.getAttribute('aria-expanded') === li.querySelector(':scope > .row-main .caret').getAttribute('aria-expanded') && li.querySelector(':scope > ul').getAttribute('role') === 'group')")
    # Tab reaches a row, shows a focus ring, Enter selects
    page.focus('[data-testid="tree-show-all"]')
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.classList.contains('row-main')")
    ring = page.evaluate("(() => { const c = getComputedStyle(document.activeElement); return c.outlineStyle !== 'none' || c.boxShadow !== 'none'; })()")
    assert ring
    first = page.evaluate("document.activeElement.parentElement.dataset.id")
    page.keyboard.press("Enter")
    assert page.evaluate(f"{VPJ}.state().selection") == [first]
    # caret collapses
    li = '#parts-tree li[data-id="wing"]'
    assert page.get_attribute(li, "aria-expanded") == "true"
    page.click(f"{li} > .row-main .caret")
    assert page.get_attribute(li, "aria-expanded") == "false"
    assert page.is_hidden(f"{li} > ul")
    page.click(f"{li} > .row-main .caret")
    # filter
    page.fill('[data-testid="tree-filter"]', "mount")
    vis = page.evaluate("[...document.querySelectorAll('#parts-tree li.part-row')].filter(e => e.offsetParent).map(e => e.dataset.id)")
    assert "mount_l" in vis and "mount_r" in vis and "fin_l" not in vis and "wing" in vis
    assert str(len(vis)) in page.inner_text("#parts-tree .v-foot")
    page.fill('[data-testid="tree-filter"]', "")
    vis = page.evaluate("[...document.querySelectorAll('#parts-tree li.part-row')].filter(e => e.offsetParent).map(e => e.dataset.id)")
    assert "fin_l" in vis
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_moved_tag_is_one_line(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    page.evaluate(f"{VPJ}.moveBy('mount_l', [5, 0, 0])")
    page.wait_for_selector('#parts-tree li[data-id="mount_l"][data-moved="1"]')
    tag = box(page, '#parts-tree li[data-id="mount_l"] > .row-main .moved-tag')
    assert tag["h"] <= 24 and tag["w"] >= 30, tag
    assert page.evaluate("getComputedStyle(document.querySelector('#parts-tree li[data-id=\"mount_l\"] > .row-main .moved-tag')).whiteSpace") == "nowrap"
    assert box(page, '#parts-tree li[data-id="mount_l"] > .row-main')["h"] <= 32
    for r in _truncated(page):
        assert not r["pidCut"], r
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_inspector_and_checks_are_both_readable(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    page.click('#parts-tree li[data-id="mount_l"] > .row-main')
    page.wait_for_selector('[data-testid="part-checks"] li.pc')
    cs = lambda sel, prop: page.evaluate("([s, p]) => getComputedStyle(document.querySelector(s))[p]", [sel, prop])
    assert cs("#inspector", "maxHeight") == "none"
    assert page.evaluate("document.querySelector('#inspector').classList.contains('ds-part')")
    assert page.locator("#inspector header .id").count() == 1
    assert page.inner_text("#inspector header .name") == "mount_l"
    assert page.locator("#inspector dl.ds-kv").count() == 1
    lst = page.evaluate("(() => { const l = document.querySelector('[data-testid=\"part-checks\"]'); return [l.scrollHeight, l.clientHeight]; })()")
    assert lst[0] <= lst[1] + 1, lst
    side = box(page, "#side-right")
    first = box(page, '[data-testid="part-checks"] li.pc')
    assert first["y"] >= side["y"] and first["y"] + first["h"] <= side["y"] + side["h"] + 1, (first, side)
    assert all(b >= 40 for b in page.evaluate("[...document.querySelectorAll('li.pc')].map(e => e.getBoundingClientRect().height)"))
    assert cs("#side-right", "overflowY") == "auto"
    assert page.get_attribute('[data-testid="tab-part"]', "aria-selected") == "true"  # 2c-1: a selected part shows the Part tab
    assert page.get_attribute("#scorecard", "hidden") is not None
    page.click('[data-testid="tab-checks"]')
    assert cs("#scorecard", "overflowY") == "visible"
    assert box(page, "#scorecard")["y"] >= box(page, "#side-tabs")["y"] + box(page, "#side-tabs")["h"] - 1
    page.evaluate("document.querySelector('#side-right').scrollTop = 1e6")
    last = page.evaluate("(() => { const r = document.querySelector('#scorecard .rows-area')?.lastElementChild; if (!r) return null; const b = r.getBoundingClientRect(), s = document.querySelector('#side-right').getBoundingClientRect(); return b.bottom <= s.bottom + 1; })()")
    assert last in (True, None)
    page.evaluate("document.querySelector('#side-right').scrollTop = 0")
    page.click('[data-testid="tab-part"]')
    page.click('[data-testid="part-checks"] li.pc')
    page.wait_for_selector("#scorecard .result.active")
    assert page.get_attribute('[data-testid="tab-checks"]', "aria-selected") == "true"
    a = box(page, "#scorecard .result.active")
    s = box(page, "#side-right")
    assert a["y"] >= s["y"] - 1 and a["y"] + a["h"] <= s["y"] + s["h"] + 1, (a, s)
    page.evaluate(f"{VPJ}.select([])")
    page.wait_for_function("!document.querySelector('#inspector').dataset.id")
    assert page.get_attribute('[data-testid="tab-checks"]', "aria-selected") == "true"
    gap = box(page, "#scorecard")["y"] - (box(page, "#side-tabs")["y"] + box(page, "#side-tabs")["h"])
    assert gap <= 24, gap
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h,rows,height", [(1440, 900, 2, 90), (1280, 720, 2, 90), (390, 800, 4, 400)])
def test_toolbar_takes_two_rows_and_every_control_is_reachable(browser, pages_base, w, h, rows, height):
    page, errors = _open(browser, pages_base, w, h)
    tb = box(page, "#vp-toolbar")
    tops = page.evaluate("[...new Set([...document.querySelectorAll('#vp-toolbar > :not([hidden])')].map(e => Math.round(e.getBoundingClientRect().top)))]")
    assert len(tops) <= rows and tb["h"] <= height, (tops, tb)
    kids = page.evaluate("[...document.querySelectorAll('#vp-toolbar > :not([hidden])')].map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; })")
    for i, a in enumerate(kids):
        for b in kids[i + 1:]:
            assert overlap(a, b) == 0, (a, b)
    ids = "tool-select tool-move tool-measure move-with-attached explode-slider explode-level explode-strategy btn-xray section-axis section-slider section-flip view-iso view-front view-top view-side view-fit colour-by".split()
    inside = {i: page.evaluate("(t) => !!document.querySelector('details.v-more [data-testid=\"' + t + '\"]')", i) for i in ids}
    for i in ids:
        assert page.locator(f'[data-testid="{i}"]').count() == 1, i
    for i in ids:
        if not inside[i]:
            assert page.is_visible(f'[data-testid="{i}"]'), i
    assert any(inside.values())
    assert page.locator("#vp-toolbar details.v-more > summary").inner_text().strip() == "More"
    assert not any(page.is_visible(f'[data-testid="{i}"]') for i in ids if inside[i])
    page.click("#vp-toolbar details.v-more > summary")
    stage = box(page, ".v-stage")
    panel = box(page, "details.v-more .v-more-panel")
    assert panel["x"] >= stage["x"] - 1 and panel["x"] + panel["w"] <= stage["x"] + stage["w"] + 1, (panel, stage)
    for i in ids:
        if inside[i]:
            assert page.is_visible(f'[data-testid="{i}"]'), i
            assert page.evaluate("(t) => { const e = document.querySelector('[data-testid=\"' + t + '\"]'); const r = e.getBoundingClientRect(); const h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return e === h || e.contains(h) || (h && h.closest('label') && h.closest('label').contains(e)); }", i), i
    page.select_option('[data-testid="section-axis"]', "x")
    assert page.is_enabled('[data-testid="section-slider"]')
    page.keyboard.press("Escape")
    assert page.evaluate("!document.querySelector('details.v-more').open")
    page.click("#vp-toolbar details.v-more > summary")
    page.click("#statusbar")
    assert page.evaluate("!document.querySelector('details.v-more').open")
    for i in ("tool-move", "view-top", "btn-xray"):
        page.click(f'[data-testid="{i}"]')
    assert page.evaluate("(() => { const m = document.querySelector('main#stage'); return m.scrollHeight <= m.clientHeight + 1; })()") or w == 390
    assert errors == []
    page.close()


def test_statusbar_says_no_claims_file(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    assert page.inner_text('[data-testid="sb-claims"]') == "no claims file"
    d = page.evaluate("fetch('data/index.json').then(r => r.json()).then(j => j.designs.find(x => x.id === 'mech-good'))")
    if d.get("claims"):
        page.route("**/data/*.claims.json", lambda r: r.fulfill(status=200, content_type="application/json", body='{"claims": []}'))
        page.goto(pages_base + "#m=designs&d=mech-good")
        page.reload()
        page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
        assert page.inner_text('[data-testid="sb-claims"]') == "0 claims"
    assert errors == []
    page.close()


def test_drawer_returns_focus_to_the_menu_button(browser, pages_base):
    page, errors = _open(browser, pages_base, 390, 800, "mech-good")
    closers = [lambda: page.keyboard.press("Escape"), lambda: page.click("#scrim", position={"x": 380, "y": 400}),
               lambda: page.click("#nav-close"), lambda: page.click('#nav a[data-mode="designs"]')]
    for close in closers:
        page.click("#menu")
        page.wait_for_selector("#nav", state="visible")
        close()
        page.wait_for_selector("#nav", state="hidden")
        assert page.evaluate("document.activeElement.id") == "menu"
    assert errors == []
    page.close()

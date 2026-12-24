"""The Aircraft page in Dillon's structure (U20.16 Step 2a): head, status bar, explorer grid, stage with an in-flow toolbar."""
from __future__ import annotations

import os
import re

import pytest

if os.environ.get("CI"):
    import playwright.sync_api  # noqa: F401  (a missing install must fail loudly)
else:
    pytest.importorskip("playwright.sync_api")

from test_viewer_static import browser, collect, pages_base, studio_base  # noqa: E402,F401

pytestmark = pytest.mark.slow
VPJ = "window.planeViewer.vp"


def box(page, sel):
    return page.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }""", sel)


def overlap(a, b):
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return 0 if w < 1 or h < 1 else w * h


def inside(a, outer, tol=1):
    return a["x"] >= outer["x"] - tol and a["y"] >= outer["y"] - tol and a["x"] + a["w"] <= outer["x"] + outer["w"] + tol and a["y"] + a["h"] <= outer["y"] + outer["h"] + tol


def _open(browser, base, w, h, did="mech-good"):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)
    page.goto(base + f"#m=designs&d={did}")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_function("window.planeViewer.vp && window.planeViewer.vp.state().all.length > 0")
    return page, errors


def test_aircraft_page_is_his_structure(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    assert page.is_visible("#pagehead.pagehead")
    assert page.inner_text("#pagehead .crumb") == "Overview" and page.inner_text("#pagehead h1.ds-display") == "Aircraft"
    assert page.is_visible("#statusbar.statusbar")
    assert page.locator("#statusbar > .sb").count() == 5
    assert page.locator("#statusbar > .sb > .sbk").count() == 5 and page.locator("#statusbar > .sb > .sbv").count() == 5
    for child in ("#parts-tree", ".v-stage", "#side-right"):
        assert page.locator(f".explorer#explorer > {child}").count() == 1, child
        assert page.is_visible(child)
    for inner in ("#vp-main canvas", "#vp-toolbar.v-toolbar", "#view-cube", "#timeline", "#mode-hint.v-hint"):
        assert page.locator(f".v-stage {inner}").count() == 1, inner
        assert page.is_visible(f".v-stage {inner}"), inner
    d = page.evaluate("fetch('data/index.json').then(r => r.json()).then(j => j.designs.find(x => x.id === 'mech-good'))")
    parts = page.evaluate("(u) => fetch(u).then(r => r.json())", "data/" + d["parts"])
    txt = lambda t: page.inner_text(f'[data-testid="{t}"]')
    assert str(round(d["mass_g"])) in txt("sb-mass")
    assert str(round(d["cg_mm"][0])) in txt("sb-cg")
    assert re.search(r"\d+ of \d+", txt("sb-claims")) or txt("sb-claims") == "no claims file"
    assert txt("sb-parts") == str(len(parts["parts"]))
    assert txt("sb-checks") == ("accepted" if d["accepted"] else "rejected")
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h,cw,ch", [(1440, 900, 520, 480), (1280, 720, 440, 360)])
def test_aircraft_geometry_has_no_overlap_or_clipping(browser, pages_base, w, h, cw, ch):
    page, errors = _open(browser, pages_base, w, h)
    main = box(page, "main#stage")
    for sel in ("#pagehead", "#statusbar", "#parts-tree", ".v-stage", "#side-right"):
        b = box(page, sel)
        assert b["w"] > 0 and b["h"] > 0, (sel, b)
        assert b["x"] >= 0 and b["x"] + b["w"] <= w, (sel, b)
        assert b["y"] >= main["y"] - 1 and b["y"] + b["h"] <= main["y"] + main["h"] + 1, (sel, b, main)
    tree, stage, side = box(page, "#parts-tree"), box(page, ".v-stage"), box(page, "#side-right")
    assert tree["x"] + tree["w"] <= stage["x"] + 1 and stage["x"] + stage["w"] <= side["x"] + 1
    canvas, tb, cube, tl = box(page, "#vp-main canvas"), box(page, "#vp-toolbar"), box(page, "#view-cube"), box(page, "#timeline")
    assert canvas["w"] >= cw and canvas["h"] >= ch, canvas
    assert overlap(tb, canvas) == 0 and overlap(tb, cube) == 0 and overlap(cube, tl) == 0, (tb, canvas, cube, tl)
    assert inside(cube, canvas)
    controls = page.evaluate("""() => [...document.querySelectorAll('#vp-toolbar button, #vp-toolbar select, #vp-toolbar input')].filter(e => e.offsetParent).map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; })""")
    assert controls
    for c in controls:
        assert c["w"] > 8 and inside(c, tb), (c, tb)
    kids = page.evaluate("""() => [...document.querySelectorAll('#vp-toolbar > :not([hidden])')].map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; })""")
    assert len(kids) >= 4
    for i, a in enumerate(kids):
        for b in kids[i + 1:]:
            assert overlap(a, b) == 0, (a, b)
    assert tb["h"] <= 0.35 * stage["h"], (tb, stage)
    assert tl["h"] <= 140, tl
    assert page.evaluate("(() => { const m = document.querySelector('main#stage'); return m.scrollHeight <= m.clientHeight + 1; })()")
    assert errors == []
    page.close()


def test_aircraft_stacks_under_1100px(browser, pages_base):
    page, errors = _open(browser, pages_base, 1000, 900)
    tree, stage, side = box(page, "#parts-tree"), box(page, ".v-stage"), box(page, "#side-right")
    assert tree["x"] + tree["w"] <= stage["x"] + 1
    assert side["y"] >= stage["y"] + stage["h"] - 2
    for b in (tree, stage, side):
        assert b["x"] >= 0 and b["x"] + b["w"] <= 1000, b
    assert overlap(tree, stage) == 0 and overlap(stage, side) == 0 and overlap(tree, side) == 0
    assert errors == []
    page.close()


def test_aircraft_controls_still_work_in_the_new_frame(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    pressed = lambda t: page.get_attribute(f'[data-testid="{t}"]', "aria-pressed")
    page.click('[data-testid="tool-move"]')
    assert pressed("tool-move") == "true" and pressed("tool-select") == "false"
    page.click('[data-testid="tool-select"]')
    page.click('[data-testid="btn-xray"]')
    assert pressed("btn-xray") == "true"
    cam = page.evaluate(f"{VPJ}.camera.position.toArray()")
    page.click('[data-testid="view-top"]')
    assert page.evaluate(f"{VPJ}.camera.position.toArray()") != cam
    page.click('[data-testid="view-iso"]')
    cam = page.evaluate(f"{VPJ}.camera.position.toArray()")
    face = page.evaluate("(() => { const r = document.querySelector('#view-cube').getBoundingClientRect(); return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2).dataset.testid; })()")
    assert face.startswith("cube-"), face  # the face under the cube centre: a plain click reaches it (the faces behind are hidden by the cube itself)
    page.click(f'[data-testid="{face}"]')
    assert page.evaluate(f"{VPJ}.camera.position.toArray()") != cam
    page.click('[data-testid="explode-slider"]')
    assert page.evaluate(f"{VPJ}.state().explode.t") > 0
    assert page.is_disabled('[data-testid="tool-move"]')
    page.fill('[data-testid="explode-slider"]', "0")
    page.click("#vp-toolbar details.v-more > summary")
    page.select_option('[data-testid="section-axis"]', "x")
    assert page.is_enabled('[data-testid="section-slider"]')
    page.select_option('[data-testid="colour-by"]', "status")
    assert page.evaluate(f"{VPJ}.state().colourBy") == "status"
    page.check('[data-testid="tl-loop"]')  # a looping sweep never ends by itself, so the second click always pauses (a slow runner finished the one-shot sweep between the clicks)
    assert page.inner_text('[data-testid="tl-play"]') == "Play"
    page.click('[data-testid="tl-play"]')
    assert page.inner_text('[data-testid="tl-play"]') == "Pause"
    page.click('[data-testid="tl-play"]')
    assert page.inner_text('[data-testid="tl-play"]') == "Play"
    assert errors == []
    page.close()


def test_aircraft_studio_apply_bar_fits_in_the_stage(browser, studio_base):
    from test_viewer_model import _studio_open
    page, errors, _ddir = _studio_open(browser, studio_base)
    page.evaluate(f'{VPJ}.select(["battery"])')
    page.evaluate(f'{VPJ}.move("battery", [10, 0, 0])')
    page.wait_for_selector("#apply-bar:not([hidden])")
    bar, stage = box(page, "#apply-bar"), box(page, ".v-stage")
    assert inside(bar, stage)
    assert overlap(bar, box(page, "#vp-toolbar")) == 0
    if page.is_visible("#timeline"):
        assert overlap(bar, box(page, "#timeline")) == 0
    page.hover('[data-testid="btn-review-apply"]')
    assert page.evaluate("([x, y]) => !!document.elementFromPoint(x, y).closest('[data-testid=\"btn-review-apply\"]')",
                         [box(page, '[data-testid="btn-review-apply"]')["x"] + 4, box(page, '[data-testid="btn-review-apply"]')["y"] + 4])
    page.click('[data-testid="btn-review-apply"]')
    page.wait_for_selector("dialog.dlg")
    assert errors == []
    page.close()


def test_aircraft_statusbar_follows_the_design(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    before = page.inner_text('[data-testid="sb-mass"]')
    page.click('[data-testid="design-picker"]')
    page.click('#design-list .design-item[data-id="four-bar"]')
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_function("(b) => document.querySelector('[data-testid=\"sb-mass\"]').textContent !== b", arg=before, timeout=60000)
    d = page.evaluate("fetch('data/index.json').then(r => r.json()).then(j => j.designs.find(x => x.id === 'four-bar'))")
    assert not d.get("claims")
    assert page.inner_text('[data-testid="sb-claims"]') == "no claims file"
    assert errors == []
    page.close()


def test_aircraft_fits_a_phone_without_sideways_scroll(browser, pages_base):
    page, errors = _open(browser, pages_base, 390, 800)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    for sel in ("#pagehead", "#statusbar", "#parts-tree", ".v-stage", "#side-right", "#vp-main canvas"):
        b = box(page, sel)
        assert b["w"] > 0 and b["x"] >= 0 and b["x"] + b["w"] <= 390 + 1, (sel, b)
    stage = box(page, ".v-stage")
    for c in page.evaluate("""() => [...document.querySelectorAll('.v-stage button, .v-stage select, .v-stage input')].filter(e => e.offsetParent && !e.closest('#view-cube')).map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; })"""):
        assert c["x"] >= -1 and c["x"] + c["w"] <= 391, c
    assert box(page, "#vp-main canvas")["h"] >= 200
    assert errors == []
    page.close()

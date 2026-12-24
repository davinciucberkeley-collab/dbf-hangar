"""The checks panel, More actions rows, the Compare sub-tab and the D177 fixes (U20.16 Step 2c-2a)."""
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
SIZES = [(1440, 900), (1280, 720), (390, 800)]
DID = "example-tailsitter-wing"


def box(page, sel):
    return page.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }""", sel)


def overlap(a, b):
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return 0 if w < 1 or h < 1 else w * h


def _open(browser, base, w, h, studio=False, did=DID, hash_=None):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)
    page.goto(base + (hash_ or f"#m=designs&d={did}"))
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    if studio:
        page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=240000)
    page.wait_for_function("window.planeViewer.vp && window.planeViewer.vp.state().all.length > 0")
    return page, errors


def _lum(c):
    r, g, b = [x / 255 for x in c]
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(page, sel):
    c = page.evaluate("""(s) => { const e = document.querySelector(s); const rgb = (x) => (x.match(/[\\d.]+/g) || []).map(Number);
        let bg = null; for (let n = e; n && !bg; n = n.parentElement) { const v = rgb(getComputedStyle(n).backgroundColor); if (v.length >= 3 && (v.length === 3 || v[3] >= 0.99)) bg = v; }
        return [rgb(getComputedStyle(e).color).slice(0, 3), (bg || [0, 0, 0]).slice(0, 3)]; }""", sel)
    a, b = _lum(c[0]), _lum(c[1])
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


@pytest.mark.parametrize("w,h", SIZES)
def test_scorecard_is_his_components(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    q = lambda s: page.locator(s)
    assert q("#scorecard > header.v-checks-head h2.v-checks-title").count() == 1
    sub = q("#scorecard > header.v-checks-head .sub.ds-meta")
    assert sub.count() == 1 and sub.inner_text().startswith(DID + " · ")
    assert q("#scorecard div.v-checks-summary").count() == 1
    verdict = q("#scorecard .v-checks-summary > .ds-badge").first.inner_text().strip()
    assert verdict in ("accepted", "rejected")
    tiers = page.evaluate("[...document.querySelectorAll('#scorecard .v-checks-summary .ds-badge')].filter(b => /^T\\d$/.test(b.textContent.trim())).map(b => [b.textContent.trim(), b.dataset.check])")
    assert [t[0] for t in tiers] == [f"T{i}" for i in range(6)] and all(t[1] in ("PASS", "SKIP", "FAIL") for t in tiers), tiers
    assert q("#scorecard dl.ds-kv").count() == 1
    gb = q('[data-testid="group-by"]')
    assert "ds-seg" in gb.get_attribute("class")
    assert [b.get_attribute("data-testid") for b in gb.locator("button").all()] == ["group-problem", "group-part", "group-tier"]
    assert page.evaluate("(() => { const b = document.querySelector('[data-testid=\"group-problem\"]'); return b.getAttribute('aria-pressed') === 'true' && b.classList.contains('active'); })()")
    assert q("#scorecard .group-by button").count() == 0 or q("#scorecard .ds-seg button").count() >= 3
    assert page.evaluate("[...document.querySelectorAll('#scorecard .result.FAIL')].every(e => e.classList.contains('ds-callout') && e.classList.contains('stop') && e.querySelector('svg'))")
    assert page.evaluate("[...document.querySelectorAll('#scorecard .result.WARN')].every(e => e.classList.contains('ds-callout') && e.classList.contains('caution'))")
    assert page.evaluate("[...document.querySelectorAll('#scorecard .result.PASS, #scorecard .result.SKIP')].every(e => e.classList.contains('v-claim') && e.querySelector('.ds-badge[data-check]'))")
    assert q('[data-testid="check-row"]').count() == 79 and q('[data-testid="check-fold"]').count() == 2
    assert page.evaluate("[...document.querySelectorAll('#scorecard .result')].every(e => e.dataset.checkId && e.querySelector('details.raw > summary')?.textContent.trim() === 'details')")
    q('[data-testid="group-tier"]').click()
    assert q("#scorecard details.tier:not(.group)").count() == 8  # the brief measured 5 in problem mode (all .group); tier mode has one per tier with results
    q('[data-testid="group-problem"]').click()
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_scorecard_geometry(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    assert page.evaluate("(() => { const s = document.querySelector('#scorecard'); return s.scrollWidth <= s.clientWidth + 1; })()")
    sc = box(page, "#scorecard")
    rights = page.evaluate("[...document.querySelectorAll('#scorecard .result')].map(e => e.getBoundingClientRect().right)")
    assert all(r <= sc["x"] + sc["w"] + 1 for r in rights)
    summ = box(page, ".v-checks-summary")
    bs = page.evaluate("[...document.querySelectorAll('.v-checks-summary .ds-badge')].map(e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; })")
    assert len(bs) == 7
    for i, a in enumerate(bs):
        assert a["x"] >= summ["x"] - 1 and a["x"] + a["w"] <= summ["x"] + summ["w"] + 1
        for b in bs[i + 1:]:
            assert overlap(a, b) == 0
    seg = box(page, '[data-testid="group-by"]')
    assert seg["x"] >= sc["x"] - 1 and seg["x"] + seg["w"] <= sc["x"] + sc["w"] + 1
    fail = page.evaluate("(() => { const c = document.querySelector('#scorecard .result.FAIL'); const i = c.querySelector('svg').getBoundingClientRect(), t = c.querySelector('.top, .v-callout-body, div:not(:has(svg))').getBoundingClientRect(), r = c.getBoundingClientRect(); return [i.right, t.left, r.height]; })()")
    assert fail[0] <= fail[1] + 1 and fail[2] >= 56, fail
    if w == 390:
        assert box(page, "#side-right")["y"] >= box(page, ".v-stage")["y"] + box(page, ".v-stage")["h"] - 2
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert errors == []
    page.close()


def test_scorecard_contrast_and_function(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    probes = ["#scorecard .result.FAIL .sentence, #scorecard .result.FAIL .msg", "#scorecard .result.WARN .sentence, #scorecard .result.WARN .msg",
              "#scorecard .result.PASS .title, #scorecard .result.PASS .msg", '#scorecard .v-checks-summary .ds-badge[data-check="FAIL"]']
    for theme in ("dark", "light"):
        if theme == "light":
            page.click('[data-testid="theme-toggle"]')
        for p in probes:
            page.evaluate("(s) => { document.querySelectorAll('#scorecard details').forEach(d => d.open = true); }", p)
            assert _contrast(page, p.split(",")[0] if page.locator(p.split(",")[0]).count() else p.split(",")[-1].strip()) >= 4.5, (theme, p)
    row = page.locator('#scorecard [data-testid="check-row"].has-parts').first
    page.evaluate("document.querySelectorAll('#scorecard details').forEach(d => d.open = true)")
    row.scroll_into_view_if_needed()
    row.click()
    page.wait_for_function(f"{VPJ}.state().selection.length > 0")
    assert "active" in row.get_attribute("class")
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    page.wait_for_function(f"{VPJ}.state().selection.length === 0")
    row.focus()
    page.keyboard.press("Enter")
    page.wait_for_function(f"{VPJ}.state().selection.length > 0")
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    row.focus()
    page.keyboard.press(" ")
    page.wait_for_function(f"{VPJ}.state().selection.length > 0")
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    chip = page.locator("#scorecard .has-parts .chip").first
    if chip.count():
        chip.click()
        page.wait_for_function(f"{VPJ}.state().selection.length > 0")
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    raw = page.locator("#scorecard details.raw > summary").first
    raw.click()
    assert page.evaluate(f"{VPJ}.state().selection.length") == 0
    titles = lambda: page.evaluate("[...document.querySelectorAll('[data-testid=\"group-title\"]')].map(e => e.textContent.trim())")
    t0 = titles()
    page.click('[data-testid="group-part"]')
    tp = titles()
    assert tp != t0
    page.click('[data-testid="group-tier"]')
    assert titles() != tp
    page.click('[data-testid="group-problem"]')
    assert titles() == t0
    assert errors == []
    page.close()


def test_validate_and_pr_panels_in_his_style(browser, studio_base):
    page, errors = _open(browser, studio_base, 1440, 900, studio=True)
    page.click('[data-testid="btn-validate"]')
    page.wait_for_selector('[data-testid="validate-result"]', timeout=240000)
    v = page.locator('[data-testid="validate-result"]')
    cls = v.get_attribute("class")
    assert "studio-result" in cls and "ds-callout" in cls and "stop" in cls, cls
    assert v.locator("h3").inner_text().startswith("Validation:")
    assert page.evaluate("[...document.querySelectorAll('[data-testid=\"validate-result\"] .result')].every(e => e.querySelector('.ds-badge[data-check]'))")
    assert page.evaluate("document.querySelector('#scorecard .sub').nextElementSibling.dataset.testid") in ("validate-result", "pr-result")
    assert errors == []
    page.close()


def test_part_checks_list_is_claim_rows(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    page.click('#parts-tree li[data-id="mount_l"] > .row-main')
    page.wait_for_selector('[data-testid="part-checks"] li.pc')
    assert page.evaluate("[...document.querySelectorAll('li.pc')].every(e => e.classList.contains('v-claim') && e.querySelector('.ds-badge[data-check]') && !e.querySelector('span.badge') && e.querySelector('.ds-source') && e.querySelector('.val') && e.querySelector('.how'))")
    page.click('[data-testid="part-checks"] li.pc')
    page.wait_for_selector("#scorecard .result.active")
    assert page.get_attribute('[data-testid="tab-checks"]', "aria-selected") == "true"
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_more_actions_are_plain_rows(browser, studio_base, w, h):
    page, errors = _open(browser, studio_base, w, h, studio=True)
    page.click("#page-actions details.ds-menu:has(summary:has-text('More actions')) > summary")
    rows = page.locator("#page-actions details[open] .v-menu-panel button.v-menu-row")
    assert rows.count() == 3
    assert page.evaluate("[...document.querySelectorAll('#page-actions details[open] .v-menu-panel button')].every(b => !b.classList.contains('ds-btn'))")
    for i in range(3):
        st = rows.nth(i).evaluate("e => { const c = getComputedStyle(e); return [c.textAlign, c.borderTopWidth, c.backgroundColor, e.getBoundingClientRect().height]; }")
        assert st[0] in ("left", "start") and st[1] == "0px" and st[2] in ("rgba(0, 0, 0, 0)", "transparent") and st[3] <= 34, st
    base = rows.first.evaluate("e => getComputedStyle(e).backgroundColor")
    rows.first.hover()
    page.wait_for_timeout(300)
    assert rows.first.evaluate("e => getComputedStyle(e).backgroundColor") != base
    pb = box(page, "#page-actions details[open] .v-menu-panel")
    assert pb["x"] >= 0 and pb["x"] + pb["w"] <= w + 1 and pb["y"] + pb["h"] <= h + 1
    page.keyboard.press("Escape")
    page.click("#page-actions details.ds-menu:has(summary:has-text('Download')) > summary")
    arows = page.locator("#page-actions details[open] .v-menu-panel a")
    assert arows.count() >= 5
    assert arows.first.evaluate("e => { const c = getComputedStyle(e); return [c.borderTopWidth, c.backgroundColor]; }")[0] == "0px"
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_compare_is_a_subtab(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    sel = lambda t: page.get_attribute(f'[data-testid="{t}"]', "aria-selected")
    assert page.locator("#pagehead #aircraft-views.ds-seg[role=tablist]").count() == 1
    assert page.locator('[data-testid="compare-toggle"]').count() == 1
    assert (sel("single-tab"), sel("compare-toggle")) == ("true", "false")
    page.click('[data-testid="compare-toggle"]')
    assert page.evaluate("document.body.dataset.mode") == "compare"
    assert page.evaluate("location.hash").startswith("#m=compare&a=")
    assert (sel("single-tab"), sel("compare-toggle")) == ("false", "true")
    assert page.get_attribute('#nav a[data-mode="designs"]', "aria-current") == "page"
    assert page.evaluate("getComputedStyle(document.querySelector('#page-actions')).display") == "none"
    assert page.evaluate("document.querySelector('#statusbar').hidden")
    h1 = page.evaluate("location.hash")
    page.click('[data-testid="compare-toggle"]')
    assert page.evaluate("location.hash") == h1
    page.click('[data-testid="single-tab"]')
    assert page.evaluate("location.hash").startswith("#m=designs&d=")
    assert (sel("single-tab"), sel("compare-toggle")) == ("true", "false")
    page.focus('[data-testid="single-tab"]')
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.dataset.testid") == "compare-toggle"
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("document.activeElement.dataset.testid") == "single-tab"
    head = box(page, "#pagehead")
    parts = {s: box(page, s) for s in ("#aircraft-views", "#design-summary", "#pagehead h1", "#pagehead .crumb")}
    names = list(parts)
    for i, a in enumerate(names):
        assert parts[a]["x"] >= head["x"] - 1 and parts[a]["x"] + parts[a]["w"] <= head["x"] + head["w"] + 1, (a, parts[a], head)
        for b in names[i + 1:]:
            assert overlap(parts[a], parts[b]) == 0, (a, b)
    assert head["h"] <= (190 if w == 390 else 60), head
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert errors == []
    page.close()
    p2 = browser.new_page(viewport={"width": w, "height": h})
    p2.goto(pages_base + "#m=compare&a=mech-good&b=example-tailsitter-wing")
    p2.wait_for_selector('[data-testid="compare-toggle"][aria-selected="true"]', timeout=60000)
    assert p2.evaluate("document.body.dataset.mode") == "compare"
    p2.close()


def test_a_hand_pick_always_shows_part(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    sel = lambda t: page.get_attribute(f'[data-testid="{t}"]', "aria-selected")
    hold = lambda: (page.click('[data-testid="tab-checks"]'), page.evaluate("document.querySelectorAll('#scorecard details').forEach(d => d.open = true)"),
                    page.locator('#scorecard [data-testid="check-row"].has-parts').first.click(), page.wait_for_function(f"{VPJ}.state().selection.length > 0"))
    hold()
    assert sel("tab-checks") == "true"
    page.click('#parts-tree li[data-id="battery"] > .row-main')
    assert sel("tab-part") == "true" and page.is_visible("#inspector")
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    hold()
    assert sel("tab-checks") == "true"
    page.evaluate(f'{VPJ}.pick("wing")')  # the same call a plain click on the part makes (scene.js pick)
    assert sel("tab-part") == "true" and page.is_visible("#inspector")
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    assert sel("tab-checks") == "true"
    page.evaluate(f'{VPJ}.select(["wing"])')
    assert sel("tab-part") == "true"
    page.evaluate(f"{VPJ}.clearFocus(); {VPJ}.select([])")
    assert sel("tab-checks") == "true"
    assert errors == []
    page.close()


def test_checks_tab_says_failing(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    n = page.evaluate("document.querySelectorAll('#scorecard .result.FAIL').length")
    assert n > 0
    t = page.locator('[data-testid="tab-checks"]')
    assert re.fullmatch(rf"Checks\s*{n} failing", t.inner_text().strip())
    assert t.get_attribute("aria-label") == f"Checks, {n} failing" and t.get_attribute("title") == f"{n} failing checks"
    page.route("**/data/mech-good.scorecard.json", lambda r: r.fulfill(status=200, content_type="application/json", body='{"tiers": [{"tier": 0, "title": "T0", "results": [{"check_id": "T0.x", "status": "PASS", "message": "ok", "tier": 0}]}], "accepted": true}'))
    page.goto(pages_base + "#m=designs&d=mech-good")
    page.reload()
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_function("document.querySelector('[data-testid=\"tab-checks\"]').getAttribute('aria-label') !== null")
    t = page.locator('[data-testid="tab-checks"]')
    if page.evaluate("document.querySelectorAll('#scorecard .result.FAIL').length") == 0:
        assert t.inner_text().strip() == "Checks" and t.get_attribute("aria-label") == "Checks, none failing"
    page.close()


@pytest.mark.parametrize("w,h", [(390, 800), (767, 900), (768, 900), (1280, 720)])
def test_apply_bar_clear_of_the_cube_on_a_phone(browser, studio_base, w, h):
    page, errors = _open(browser, studio_base, w, h, studio=True)
    page.evaluate(f"{VPJ}.moveBy('mount_l', [5, 0, 0])")
    page.wait_for_selector("#apply-bar:not([hidden])")
    bar, cube, stage = box(page, "#apply-bar"), box(page, "#view-cube"), box(page, ".v-stage")
    assert overlap(bar, cube) == 0, (bar, cube)
    assert bar["x"] >= stage["x"] - 1 and bar["x"] + bar["w"] <= stage["x"] + stage["w"] + 1 and bar["y"] + bar["h"] <= stage["y"] + stage["h"] + 1
    assert bar["x"] + bar["w"] <= cube["x"] - 4 or bar["y"] + bar["h"] <= cube["y"] + 1, (bar, cube)
    page.locator('[data-testid="btn-review-apply"]').scroll_into_view_if_needed()
    assert page.is_visible('[data-testid="btn-review-apply"]')
    page.click('[data-testid="btn-review-apply"]', timeout=5000, trial=True)
    assert errors == []
    page.close()


def test_check_groups_show_open_state_crit_style_and_singular(browser, pages_base):
    """2c-2a follow-ups (W36-R2 12): group marker, criterion line style, singular count."""
    page, errors = _open(browser, pages_base, 1440, 900)
    marker = "(s) => getComputedStyle(document.querySelector(s), '::before').content"
    g = "#scorecard details.v-group > summary"
    closed = page.evaluate("() => { const d = document.querySelector('#scorecard details.v-group'); d.open = false; return d.querySelector(':scope > summary') && 1; }")
    c = page.evaluate(marker, g)
    page.evaluate("document.querySelector('#scorecard details.v-group').open = true")
    o = page.evaluate(marker, g)
    assert closed and c != o and c not in ("none", "normal") and o not in ("none", "normal"), (c, o)
    sizes = page.evaluate("""() => { const r = document.createElement('div'); r.className = 'result FAIL';
        r.innerHTML = '<div class="msg">m</div><div class="crit">c</div>'; document.querySelector('#scorecard').append(r);
        const f = (e) => parseFloat(getComputedStyle(r.querySelector(e)).fontSize), w = getComputedStyle(r.querySelector('.crit')); const out = [f('.crit'), f('.msg'), w.overflowWrap, w.color]; r.remove(); return out; }""")
    assert sizes[0] < sizes[1] and sizes[2] in ("anywhere", "break-word"), sizes
    page.click('[data-testid="group-tier"]')
    texts = page.evaluate("[...document.querySelectorAll('#scorecard details.tier > summary')].map(e => e.textContent)")
    assert any(re.search(r"(?<!\d)1 check(?!s)", t) for t in texts), texts
    assert not any(re.search(r"(?<!\d)1 checks", t) for t in texts), texts
    assert errors == []
    page.close()

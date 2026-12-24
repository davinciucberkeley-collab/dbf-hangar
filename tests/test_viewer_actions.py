"""Studio actions in the page head and the Part | Checks tabs (U20.16 Step 2c-1)."""
from __future__ import annotations

import os
import re
from pathlib import Path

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
EDIT_JS = Path(__file__).resolve().parents[1] / "viewer" / "modes" / "edit.js"


def box(page, sel):
    return page.evaluate("""(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }""", sel)


def overlap(a, b):
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return 0 if w < 1 or h < 1 else w * h


def _open(browser, base, w, h, studio=False):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)
    page.goto(base + f"#m=designs&d={DID}")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    if studio:
        page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=240000)
    page.wait_for_function("window.planeViewer.vp && window.planeViewer.vp.state().all.length > 0")
    return page, errors


def _n_exports():
    src = EDIT_JS.read_text(encoding="utf-8")
    block = src.split("const EXPORTS = [", 1)[1].split("\n];", 1)[0]
    return len(re.findall(r"^\s*\['", block, re.M))


@pytest.mark.parametrize("w,h", SIZES)
def test_studio_actions_are_in_the_page_head(browser, studio_base, w, h):
    page, errors = _open(browser, studio_base, w, h, studio=True)
    assert page.locator("#pagehead #page-actions").count() == 1
    ids = page.evaluate("[...document.querySelectorAll('#page-actions > button.ds-btn')].map(e => e.dataset.testid)")
    assert ids == ["btn-edit", "btn-validate", "btn-propose"], ids
    for t in ids:
        assert page.is_visible(f'#page-actions [data-testid="{t}"]')
        assert page.get_attribute(f'[data-testid="{t}"]', "data-edit") is not None
    assert page.locator("#scorecard .studio-bar, #scorecard [data-testid^='btn-']").count() == 0
    more = page.locator("#page-actions details.ds-menu", has=page.locator("summary", has_text="More actions"))
    assert more.count() == 1
    dl = page.locator("#page-actions details.ds-menu", has=page.locator("summary", has_text=re.compile(r"^\s*Download")))
    assert dl.count() == 1
    assert dl.locator("a[download]").count() == _n_exports() >= 5
    # geometry
    head = box(page, "#pagehead")
    assert head["x"] + head["w"] <= w + 1 and head["h"] <= (190 if w == 390 else 60), head
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    parts = {s: box(page, s) for s in ("#page-actions", "#design-summary", "#aircraft-views", "#pagehead h1", "#pagehead .crumb")}
    names = list(parts)
    for i, a in enumerate(names):
        assert parts[a]["x"] >= head["x"] - 1 and parts[a]["x"] + parts[a]["w"] <= head["x"] + head["w"] + 1, (a, parts[a], head)
        for b in names[i + 1:]:
            assert overlap(parts[a], parts[b]) == 0, (a, b, parts[a], parts[b])
    # menus
    for menu, inner in ((more, 'button:has-text("Make a copy")'), (dl, "a[download]")):
        summ = menu.locator("summary")
        summ.click()
        panel = menu.locator(".v-menu-panel")
        pb = box(page, "#page-actions details[open] .v-menu-panel")
        assert pb["x"] >= 0 and pb["x"] + pb["w"] <= w + 1 and pb["y"] + pb["h"] <= h + 1, pb
        hit = page.evaluate("(() => { const p = document.querySelector('#page-actions details[open] .v-menu-panel'); const r = p.getBoundingClientRect(); const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return p.contains(e); })()")
        assert hit
        assert panel.locator(inner).first.is_visible()
        page.keyboard.press("Escape")
        assert page.evaluate("!document.querySelector('#page-actions details[open]')")
        assert page.evaluate("document.activeElement.tagName === 'SUMMARY'")
        summ.click()
        page.mouse.click(5, h - 5)
        assert page.evaluate("!document.querySelector('#page-actions details[open]')")
    # the secondary actions are clickable after opening More actions
    more.locator("summary").click()
    for label in ("Check again", "Make a copy", "Stress check"):
        assert more.locator(f'button:has-text("{label}")').is_visible(), label
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_pages_head_has_no_actions(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    assert page.evaluate("(document.querySelector('#page-actions')?.children.length ?? 0) === 0")
    assert page.locator("[data-edit]").count() == 0
    page.close()


def test_actions_still_drive_the_flow(browser, studio_base):
    page, errors = _open(browser, studio_base, 1440, 900, studio=True)
    page.click('[data-testid="btn-validate"]')
    page.wait_for_selector('[data-testid="validate-result"] h3', timeout=240000)
    assert page.inner_text('[data-testid="validate-result"] h3').startswith("Validation:")
    page.click('[data-testid="tab-checks"]')
    assert page.is_visible('#scorecard [data-testid="validate-result"]')
    assert page.evaluate("document.querySelector('#scorecard .sub').nextElementSibling.dataset.testid") in ("validate-result", "pr-result")
    page.click('[data-testid="btn-propose"]')
    page.wait_for_selector('[data-testid="propose-go"]', state="visible")
    page.keyboard.press("Escape")
    page.click('[data-testid="btn-edit"]')
    page.wait_for_selector("dialog.dlg", state="visible")
    assert errors == []
    page.close()


@pytest.mark.parametrize("w,h", SIZES)
def test_part_and_checks_tabs(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, w, h)
    sel = lambda t: page.get_attribute(f'[data-testid="{t}"]', "aria-selected")
    assert page.locator("#side-tabs.ds-seg").count() == 1 and page.get_attribute("#side-tabs", "role") == "tablist"
    assert page.get_attribute('[data-testid="tab-part"]', "role") == "tab" and page.get_attribute('[data-testid="tab-checks"]', "role") == "tab"
    assert page.get_attribute('[data-testid="tab-part"]', "aria-controls") == "inspector" and page.get_attribute('[data-testid="tab-checks"]', "aria-controls") == "scorecard"
    assert page.get_attribute("#inspector", "role") == "tabpanel" and page.get_attribute("#scorecard", "role") == "tabpanel"
    assert (sel("tab-part"), sel("tab-checks")) == ("false", "true")
    assert page.get_attribute("#inspector", "hidden") is not None
    ib = box(page, "#inspector")
    assert ib["w"] == 0 and ib["h"] == 0
    tabs = box(page, "#side-tabs")
    assert box(page, "#scorecard")["y"] - (tabs["y"] + tabs["h"]) <= 24
    assert not page.evaluate("[...document.querySelectorAll('#side-right *')].some(e => e.offsetParent && /Click a part/.test(e.textContent) && e.children.length === 0)")
    # count on the Checks tab
    nfail = page.evaluate("document.querySelectorAll('#scorecard .result.FAIL').length")
    txt = page.inner_text('[data-testid="tab-checks"]')
    if nfail:
        m = re.fullmatch(r"Checks\s*(\d+) failing", txt.strip())
        assert m and int(m.group(1)) == nfail, (txt, nfail)
        assert page.get_attribute("[data-testid=\"tab-checks\"]", "aria-label") == f"Checks, {nfail} failing"
    else:
        assert txt.strip() == "Checks"
    # a row click selects, shows Part
    page.click('#parts-tree li[data-id="mount_l"] > .row-main')
    page.wait_for_selector('[data-testid="part-checks"] li.pc')
    assert (sel("tab-part"), sel("tab-checks")) == ("true", "false")
    assert page.is_visible("#inspector") and page.get_attribute("#scorecard", "hidden") is not None
    assert box(page, "#scorecard")["h"] == 0
    first, side = box(page, '[data-testid="part-checks"] li.pc'), box(page, "#side-right")
    assert first["y"] >= side["y"] and first["y"] + first["h"] <= side["y"] + side["h"] + 1, (first, side)
    page.click('[data-testid="tab-checks"]')
    assert page.is_visible("#scorecard") and page.get_attribute("#inspector", "hidden") is not None
    assert page.evaluate(f"{VPJ}.state().selection") == ["mount_l"]
    # Escape in the viewport empties the selection and returns to Checks
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Escape")
    page.wait_for_function(f"{VPJ}.state().selection.length === 0")
    assert (sel("tab-part"), sel("tab-checks")) == ("false", "true")
    # keyboard
    page.focus('[data-testid="tab-checks"]')
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("document.activeElement.dataset.testid") == "tab-part" and sel("tab-part") == "true"
    assert page.get_attribute('[data-testid="tab-checks"]', "tabindex") == "-1"
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.dataset.testid") == "tab-checks" and sel("tab-checks") == "true"
    page.keyboard.press("Home")
    assert page.evaluate("document.activeElement.dataset.testid") == "tab-part"
    page.keyboard.press("End")
    assert page.evaluate("document.activeElement.dataset.testid") == "tab-checks"
    assert errors == []
    page.close()


def test_checks_row_focus_keeps_the_checks_tab(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    page.click('[data-testid="tab-checks"]')
    row = page.locator('#scorecard [data-testid="check-row"].has-parts').first
    if not row.is_visible():  # the first such row may sit in a closed fold or tier
        page.evaluate("document.querySelectorAll('#scorecard details').forEach(d => d.open = true)")
    row.click()
    page.wait_for_function(f"{VPJ}.state().selection.length > 0")
    assert page.get_attribute('[data-testid="tab-checks"]', "aria-selected") == "true"
    # a part-check in the inspector jumps to its scorecard row and switches to Checks
    page.click('#parts-tree li[data-id="mount_l"] > .row-main')
    page.click('[data-testid="tab-part"]')  # the selection was already non-empty (Checks row focus), so the tab did not follow it
    page.wait_for_selector('[data-testid="part-checks"] li.pc')
    page.click('[data-testid="part-checks"] li.pc')
    page.wait_for_selector("#scorecard .result.active")
    assert page.get_attribute('[data-testid="tab-checks"]', "aria-selected") == "true"
    a, s = box(page, "#scorecard .result.active"), box(page, "#side-right")
    assert a["y"] >= s["y"] - 1 and a["y"] + a["h"] <= s["y"] + s["h"] + 1, (a, s)
    assert errors == []
    page.close()


def test_inspector_headings_are_his_section_headings(browser, pages_base):
    page, errors = _open(browser, pages_base, 1440, 900)
    page.click('#parts-tree li[data-id="mount_l"] > .row-main')
    page.wait_for_selector('[data-testid="part-checks"] li.pc')
    info = page.evaluate("""() => {
        const dt = getComputedStyle(document.querySelector('#inspector dt')).color;
        return [...document.querySelectorAll('#inspector h4')].map(h => { const c = getComputedStyle(h); const m = h.querySelector(':scope > .ds-meta');
            return {text: h.firstChild.textContent.trim(), weight: +c.fontWeight, size: parseFloat(c.fontSize), colourDiffers: c.color !== dt, meta: m ? m.textContent : null, whole: h.textContent}; });
    }""")
    assert len(info) >= 2
    for i in info:
        assert i["weight"] >= 600 and i["size"] >= 12.5 and i["colourDiffers"], i
        assert i["meta"] and i["meta"].isdigit() and "(" not in i["whole"], i
    assert {i["text"] for i in info} >= {"Checks", "Joints"}
    borders = page.evaluate("[...document.querySelectorAll('#inspector > section')].map((s, k, a) => [k === a.length - 1, getComputedStyle(s).borderBottomWidth])")
    assert all(b == "1px" for last, b in borders if not last), borders
    assert errors == []
    page.close()

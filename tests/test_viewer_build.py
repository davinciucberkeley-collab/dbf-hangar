"""Build guide in Dillon's build-guide design (U20.16 Step 4): structure, stage navigation, geometry, read-only, old hash."""
from __future__ import annotations

import pytest

from test_viewer_static import browser, collect, pages_base, studio_base  # noqa: F401

pytestmark = pytest.mark.slow

IDS = [f"{'AB'[i % 2]}{i // 2 + 1}" + ("b" if i % 5 == 2 else "") for i in range(48)]  # letters interleave, as in the measured data


def _build(n=48):
    stages = []
    for i in range(n):
        if i == 10:
            parts = [f"f{j:02d}" for j in range(1, 13)]
        else:
            parts = [["body"], ["wing"], ["body", "wing"]][i % 3]
        line = ("Long line " * 45).strip() if i % 3 == 0 else (None if i % 3 == 1 else f"Short line {i + 1}.")
        stages.append({"step": i + 1, "id": IDS[i], "title": f"Stage {i + 1} title", "line": line,
                       "check": "Level" if i % 2 == 0 else None, "tool": "epoxy" if i % 4 == 0 else None, "parts": parts})
    return {"design": "mech-good", "stages": stages}


def _ready(page, mode="build"):
    page.wait_for_selector(f'#mode-{mode}[data-ready="1"]', timeout=60000)


def _open(browser, base, data=None, w=1440, h=900, hash_="#m=build&d=mech-good"):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)

    def index(route):
        r = route.fetch()
        j = r.json()
        if data is not None:
            for d in j["designs"]:
                if d["id"] == "mech-good":
                    d["build"] = "mech-good.build.json"
        route.fulfill(response=r, json=j)

    page.route("**/data/index.json", index)
    if data is not None:
        page.route("**/data/mech-good.build.json", lambda route: route.fulfill(json=data))
    page.goto(base + hash_)
    return page, errors


def test_build_page_is_his_structure(browser, pages_base):
    d = _build()
    page, errors = _open(browser, pages_base, d)
    _ready(page)
    assert page.locator("#mode-build #build-page.page").count() == 1
    assert page.locator("#build-page header.pagehead .crumb").inner_text().strip() == "The plan"
    assert page.locator("#build-page h1.ds-display").inner_text().strip() == "Build guide"
    assert "48 stages" in page.locator("#build-page .pagehead .summary").inner_text()
    assert page.locator('#build-page .md-wrap nav.md-toc[aria-label="Build guide sections"]').count() == 1
    assert page.locator("#build-page .md-wrap article.md").count() == 1
    links = page.locator("#build-page nav.md-toc a")
    assert [t.strip() for t in links.all_inner_texts()] == ["Steps 1-10", "Steps 11-20", "Steps 21-30", "Steps 31-40", "Steps 41-48"]
    hrefs = links.evaluate_all("els => els.map(e => e.getAttribute('href'))")
    assert hrefs == [f"#build-range-{k}" for k in range(5)], hrefs
    for k in range(5):
        sec = page.locator(f'article.md section.md-sec[id="build-range-{k}"]')
        assert sec.count() == 1 and sec.locator("h2.md-h2").count() == 1, k
    items = page.locator('[data-testid="build-stage"]')
    assert items.count() == 48
    assert items.evaluate_all("els => els.map(e => e.dataset.step)") == [str(i) for i in range(1, 49)]
    assert items.evaluate_all("els => els.map(e => e.closest('section.md-sec').id)") == [f"build-range-{(i - 1) // 10}" for i in range(1, 49)]
    for i, s in enumerate(d["stages"]):
        li = items.nth(i)
        text = li.inner_text()
        assert s["id"] in text and s["title"] in text, i
        if s["line"]:
            assert s["line"] in text, i
        if s["check"]:
            assert "Check: " + s["check"] in text, i
        if s["tool"]:
            assert "Tools: " + s["tool"] in text, i
        det = li.locator("details.md-step")
        assert det.count() == 1, i
        assert det.locator("summary").inner_text().strip() == f"Parts ({len(s['parts'])})", i
        assert det.locator("code").evaluate_all("els => els.map(e => e.textContent)") == s["parts"], i  # collapsed: textContent, not inner_text
    for tid in ("build-prev", "build-slider", "build-next", "build-current"):
        assert page.locator(f'#build-view [data-testid="{tid}"]').count() == 1, tid
    assert page.locator('[data-testid="build-current"]').inner_text().strip() == "Stage 1 of 48"
    assert page.locator("#vp-build canvas").count() == 1
    assert errors == []
    page.close()


def test_build_stage_navigation_keeps_the_viewport_semantics(browser, pages_base):
    d = _build()
    page, errors = _open(browser, pages_base, d)
    _ready(page)
    cur = lambda: page.inner_text('[data-testid="build-current"]').strip()
    st = page.evaluate("() => { const s = window.planeViewer.vp.state(); return { hidden: s.hidden, selection: s.selection }; }")
    assert "wing" in st["hidden"] and "body" not in st["hidden"] and st["selection"] == ["body"], st
    for _ in range(15):
        page.click('[data-testid="build-next"]')
    assert cur() == "Stage 16 of 48"
    assert page.locator('[data-testid="build-stage"].active').count() == 1
    assert page.locator('[aria-current="step"]').count() == 1
    assert page.locator('[data-testid="build-stage"][data-step="16"]').evaluate("e => e.classList.contains('active') && e.getAttribute('aria-current') === 'step'")
    assert page.locator('nav.md-toc a[aria-current="true"]').all_inner_texts() == ["Steps 11-20"]
    inside = page.evaluate("() => { const s = document.getElementById('stage').getBoundingClientRect(); const l = document.querySelector('[data-testid=\"build-stage\"][data-step=\"16\"]').getBoundingClientRect(); return [l.top >= s.top - 1, l.bottom <= s.bottom + 1]; }")
    assert inside == [True, True], inside
    page.click('[data-testid="build-stage"][data-step="5"]')
    assert cur() == "Stage 5 of 48"
    page.locator('[data-testid="build-stage"][data-step="3"]').focus()
    page.keyboard.press("Enter")
    assert cur() == "Stage 3 of 48"
    page.locator('[data-testid="build-stage"][data-step="7"]').focus()
    page.keyboard.press("Space")
    assert cur() == "Stage 7 of 48"
    page.locator('[data-testid="build-stage"][data-step="2"] summary').click()
    assert cur() == "Stage 2 of 48"  # the summary row of a stage is part of its card
    page.click('[data-testid="build-next"]')
    assert cur() == "Stage 3 of 48"
    page.locator('[data-testid="build-stage"][data-step="2"] details code').first.click()
    assert cur() == "Stage 3 of 48"  # a click on a part in the open list does not change the stage
    page.fill('[data-testid="build-slider"]', "20")
    assert cur() == "Stage 21 of 48"
    page.fill('[data-testid="build-slider"]', "0")
    assert cur() == "Stage 1 of 48"
    page.click('[data-testid="build-prev"]')
    assert cur() == "Stage 1 of 48"
    before = cur()
    page.click('nav.md-toc a:has-text("Steps 31-40")')
    page.wait_for_timeout(300)
    sec = page.evaluate("() => { const s = document.getElementById('stage').getBoundingClientRect(); const t = document.getElementById('build-range-3').getBoundingClientRect(); return [t.top >= s.top - 1, t.top < s.bottom]; }")
    assert sec == [True, True], sec
    assert cur() == before
    assert errors == []
    page.close()


GEOM_JS = """() => {
  const box = (e) => { const b = e.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height, r: b.right, b: b.bottom }; };
  const q = (s) => document.querySelector(s);
  const stage = q('#stage');
  return {
    doc: [document.documentElement.scrollWidth, innerWidth],
    stage: [stage.scrollWidth, stage.clientWidth],
    wide: [...document.querySelectorAll('#build-page *')].filter(e => e.scrollWidth > e.clientWidth + 1 && !e.closest('pre, code')).map(e => e.tagName + '.' + e.className),
    controls: box(q('#build-page .v-build-controls')), toc: box(q('#build-page nav.md-toc')), first: box(q('[data-testid="build-stage"]')),
    stage_box: box(stage), aside: box(q('#build-page > aside.v-split-view')), main: box(q('#build-page .v-split-main')),
    steps: [...document.querySelectorAll('[data-testid="build-stage"]')].map(li => [li.getBoundingClientRect().right, li.closest('section.md-sec').getBoundingClientRect().right]),
  };
}"""


@pytest.mark.parametrize("w,h", [(1440, 900), (1280, 720), (390, 800)])
def test_build_geometry(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, _build(), w, h)
    _ready(page)
    g = page.evaluate(GEOM_JS)
    assert g["doc"][0] <= g["doc"][1], g["doc"]
    assert g["stage"][0] <= g["stage"][1] + 1, g["stage"]
    assert g["wide"] == [], g["wide"]
    boxes = [g["controls"], g["toc"], g["first"]]
    for i in range(len(boxes)):
        assert boxes[i]["x"] >= -1 and boxes[i]["r"] <= w + 1, boxes[i]
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            area = max(0, min(a["r"], b["r"]) - max(a["x"], b["x"])) * max(0, min(a["b"], b["b"]) - max(a["y"], b["y"]))
            assert area == 0, (i, j, a, b)
    assert all(r <= right + 1 for r, right in g["steps"]), "a step runs past its section"
    if w >= 1100:
        assert g["aside"]["x"] >= g["main"]["r"] - 1, (g["aside"], g["main"])
        assert g["aside"]["w"] >= 340 and g["aside"]["h"] >= 300, g["aside"]
        head = page.evaluate("() => [document.querySelector('#build-page .pagehead').getBoundingClientRect().left, document.querySelector('#build-view').getBoundingClientRect().left]")
        assert abs(head[0] - head[1]) <= 1, ("page head is not on the panel's left edge", head)
        page.evaluate("document.getElementById('stage').scrollTop = 800")
        page.wait_for_function("document.getElementById('stage').scrollTop >= 700")
        s = page.evaluate(GEOM_JS)
        assert 0 <= s["aside"]["y"] - s["stage_box"]["y"] <= 24, (s["aside"], s["stage_box"])
        assert s["aside"]["b"] <= s["stage_box"]["b"] + 1 and s["aside"]["y"] >= s["stage_box"]["y"] - 1, s["aside"]
        assert -1 <= s["controls"]["y"] - s["stage_box"]["y"] <= 24, ("controls are not sticky", s["controls"], s["stage_box"])
    else:
        assert g["aside"]["b"] <= g["controls"]["y"] + 1, (g["aside"], g["controls"])
        assert g["aside"]["h"] >= 240, g["aside"]
    assert errors == []
    page.close()


def test_build_empty_and_readonly(browser, pages_base, studio_base):
    page, errors = _open(browser, pages_base)
    _ready(page)
    empty = page.locator('#build-page [data-testid="build-empty"]')
    assert empty.count() == 1 and empty.inner_text().strip() == "No build stages for this design."
    assert page.locator("#mode-build [data-edit]").count() == 0
    assert errors == []
    page.close()
    studio = browser.new_page()
    studio.goto(studio_base + "#m=build&d=mech-good")
    _ready(studio)
    assert studio.locator("#mode-build [data-edit]").count() == 0
    studio.close()


def test_build_old_hash(browser, pages_base):
    page, _ = _open(browser, pages_base, None, hash_="#m=build&d=mech-good")
    _ready(page)
    assert page.evaluate("document.body.dataset.mode") == "build"
    assert page.locator('[data-testid="nav-build"]').get_attribute("aria-current") == "page"
    page.close()


def test_build_parts_list_opens_by_keyboard(browser, pages_base):
    page, errors = _open(browser, pages_base, _build())
    _ready(page)
    summary = page.locator('[data-testid="build-stage"][data-step="2"] summary')
    det = page.locator('[data-testid="build-stage"][data-step="2"] details')
    summary.focus()
    page.keyboard.press("Enter")
    assert det.evaluate("e => e.open") is True, "Enter on the Parts summary does not open the list"
    page.keyboard.press("Space")
    assert det.evaluate("e => e.open") is False, "Space on the Parts summary does not close the list"
    assert errors == []
    page.close()


EXAMPLE_PARTS = ["center_body", "wing", "mount_l", "mount_r", "motor_l", "motor_r", "prop_l", "prop_r", "fin_l", "fin_r", "battery", "flight_controller"]


@pytest.mark.parametrize("w,h", [(1440, 900), (390, 800)])
def test_build_part_overlay_fits_the_view(browser, pages_base, w, h):
    build = {"design": "example-tailsitter-wing", "stages": [{"step": 1, "id": "A1", "title": "Every part", "line": None, "check": None, "tool": None, "parts": EXAMPLE_PARTS}]}

    def index(route):
        r = route.fetch()
        j = r.json()
        for d in j["designs"]:
            if d["id"] == "example-tailsitter-wing":
                d["build"] = "example-tailsitter-wing.build.json"
        route.fulfill(response=r, json=j)

    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)
    page.route("**/data/index.json", index)
    page.route("**/data/example-tailsitter-wing.build.json", lambda route: route.fulfill(json=build))
    page.goto(pages_base + "#m=build&d=example-tailsitter-wing")
    _ready(page)
    page.wait_for_function("window.planeViewer.vp.state().selection.length >= 10")
    ov = page.locator("#vp-build .vp-overlay").bounding_box()
    vp = page.locator("#vp-build").bounding_box()
    assert ov is not None and ov["y"] >= vp["y"] - 1 and ov["y"] + ov["height"] <= vp["y"] + vp["height"] + 1, (ov, vp)
    assert ov["height"] <= 0.4 * vp["height"] + 1, ("the part list covers the model", ov, vp)
    assert errors == []
    page.close()

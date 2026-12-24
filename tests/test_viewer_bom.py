"""BOM page in Dillon's BOM design (U20.16 Step 3): structure, filter, sort, vendor links, verified marks, geometry, read-only, old hashes."""
from __future__ import annotations

import re

import pytest

from test_viewer_static import browser, collect, pages_base, studio_base  # noqa: F401

pytestmark = pytest.mark.slow

SUBS = [("p", "Propulsion"), ("w", "Power and wiring"), ("v", "Avionics"), ("m", "Control surfaces"),
        ("r", "Structure and materials"), ("t", "Build materials and tooling")]
SUPPLIERS = ["AMain", "Amazon", "Carbonwebshop", "Wicks", "RDQ", "Local", "USComposites"]
VERIFIED = {"by": "A", "date": "2026-12-08", "method": "webfetch", "evidence": "https://example.com"}
ROWS_JS = "[...document.querySelectorAll('#bom-table tbody tr[data-testid=\"bom-row\"]')]"


def _usd(v):
    return f"${v:,.2f}"


def _bom(n=40):
    rows = []
    for i in range(1, n + 1):
        key = SUBS[i % len(SUBS)][0]
        qty = (i * 3) % 11 + 1
        unit = round(0.5 + i * 0.25, 2)
        if i == 1:
            url = "javascript:alert(1)"
        elif 3 <= i <= 32:
            url = f"https://vendor{i}.example.com/part-{i:02d}"
        else:
            url = None
        rows.append({
            "id": f"p{i:02d}", "subsystem": key, "part_number": "X" * 500 if i == 3 else f"BOLT-{i:03d}-A",
            "supplier": SUPPLIERS[i % len(SUPPLIERS)], "qty": qty, "unit_cost_usd": unit,
            "cost_usd": round(qty * unit, 2), "reusable": i % 3 != 0, "url": url,
            "verified": VERIFIED if i % 2 == 0 else None, "component_ids": ["wing"] if i % 5 == 0 else [],
        })
    total = round(sum(r["cost_usd"] for r in rows), 2)
    reusable = round(sum(r["cost_usd"] for r in rows if r["reusable"]), 2)
    subsystems = [{"key": k, "label": lab, "cost_usd": round(sum(r["cost_usd"] for r in rows if r["subsystem"] == k), 2)}
                  for k, lab in SUBS]
    return {"design": "mech-good", "cap_usd": 2000.0, "total_usd": total, "mvp_usd": total, "reusable_usd": reusable,
            "consumable_usd": round(total - reusable, 2), "remaining_usd": round(2000.0 - total, 2), "attempts": 2,
            "verified_count": sum(1 for r in rows if r["verified"]), "unverified_count": sum(1 for r in rows if not r["verified"]),
            "unpriced": [], "rule": "test rule", "subsystems": subsystems, "rows": rows}


def _ready(page, mode="bom"):
    page.wait_for_selector(f'#mode-{mode}[data-ready="1"]', timeout=60000)


def _open(browser, base, data=None, w=1440, h=900, hash_="#m=bom&d=mech-good"):
    page = browser.new_page(viewport={"width": w, "height": h})
    errors = collect(page)

    def index(route):
        r = route.fetch()
        j = r.json()
        if data is not None:
            for d in j["designs"]:
                if d["id"] == "mech-good":
                    d["bom"] = "mech-good.bom.json"
        route.fulfill(response=r, json=j)

    page.route("**/data/index.json", index)
    if data is not None:
        page.route("**/data/mech-good.bom.json", lambda route: route.fulfill(json=data))
    page.goto(base + hash_)
    return page, errors


def test_bom_page_is_his_structure(browser, pages_base):
    d = _bom()
    page, errors = _open(browser, pages_base, d)
    _ready(page)
    assert page.locator("#mode-bom #bom-page.page").count() == 1
    assert page.locator("#bom-page header.pagehead .crumb").inner_text().strip() == "The plan"
    assert page.locator("#bom-page h1.ds-display").inner_text().strip() == "BOM"
    assert page.locator("#bom-page .pagehead .summary").inner_text().strip() != ""
    metrics = page.locator('[data-testid="bom-summary"]')
    assert "ds-metrics" in metrics.get_attribute("class")
    assert metrics.locator(".ds-metric").count() >= 5
    expect = {"bom-total": _usd(d["total_usd"]), "bom-cap": _usd(2000), "bom-mvp": _usd(d["mvp_usd"]),
              "bom-remaining": _usd(d["remaining_usd"]), "bom-attempts": "2",
              "bom-verified-count": f"{d['verified_count']} of 40"}
    for tid, text in expect.items():
        assert page.locator(f'[data-testid="{tid}"]').inner_text().strip() == text, tid
        assert page.locator(f'[data-testid="{tid}"]').evaluate("e => e.classList.contains('v')"), tid
    lim = page.evaluate("() => document.querySelector('[data-testid=\"bom-mvp\"]').closest('.ds-metric').querySelector('.lim').textContent")
    assert _usd(d["reusable_usd"]) in lim and _usd(d["consumable_usd"]) in lim
    vlim = page.evaluate("() => document.querySelector('[data-testid=\"bom-verified-count\"]').closest('.ds-metric').querySelector('.lim').textContent")
    assert vlim == f"lines verified, {d['unverified_count']} unverified", vlim
    assert page.locator('.bom-bars [data-testid="bom-subsystem"][data-key]').count() == len(d["subsystems"])
    for s in d["subsystems"]:
        row = page.locator(f'.bom-bars [data-testid="bom-subsystem"][data-key="{s["key"]}"]')
        text = row.inner_text()
        assert s["label"] in text and _usd(s["cost_usd"]) in text, s
        got = float(re.search(r"([\d.]+) % of cap", text).group(1))  # JS toFixed and Python round a half differently
        assert abs(got - s["cost_usd"] / 2000 * 100) <= 0.06, (s, text)
        v = row.evaluate("e => e.querySelector('i').style.getPropertyValue('--v')")
        assert abs(float(v.rstrip("%")) - s["cost_usd"] / 2000 * 100) < 0.05, (s, v)
    heads = [t.strip() for t in page.locator("#bom-table.ds-table.sortable thead th").all_inner_texts()]
    assert heads == ["Line", "Item", "Group", "Vendor", "Qty", "Unit", "Cost", "Use", "Verified"], heads
    assert page.locator("#bom-table tr.total td.num").inner_text().strip() == page.locator('[data-testid="bom-total"]').inner_text().strip()
    for tid in ("bom-search", "bom-group", "bom-count"):
        assert page.locator(f'.bom-filters [data-testid="{tid}"]').count() == 1, tid
    assert page.locator("#vp-bom canvas").count() == 1 and page.locator("canvas").count() == 1
    assert page.locator('.ds-source[data-testid="bom-rule"]').inner_text().strip() == "test rule"
    assert errors == []
    page.close()


def test_bom_filter_sort_links_and_verified(browser, pages_base):
    d = _bom()
    page, errors = _open(browser, pages_base, d)
    _ready(page)
    count = page.locator('[data-testid="bom-count"]')

    def visible_ids():
        return page.evaluate(f"() => {ROWS_JS}.filter(r => !r.hidden).map(r => r.dataset.id)")

    page.locator('[data-testid="bom-search"]').fill("p0")
    want = [r["id"] for r in d["rows"] if r["id"].startswith("p0")]
    assert len(want) == 9 and visible_ids() == want
    assert "9 of 40 lines" in count.inner_text()
    page.locator('[data-testid="bom-search"]').fill("")
    page.locator('[data-testid="bom-group"]').select_option("p")
    assert visible_ids() == [r["id"] for r in d["rows"] if r["subsystem"] == "p"]
    page.locator('[data-testid="bom-group"]').select_option("")
    assert len(visible_ids()) == 40 and "40 of 40 lines" in count.inner_text()

    def aria():
        return page.evaluate("() => [...document.querySelectorAll('#bom-table thead th[aria-sort]')].map(t => [t.textContent.trim(), t.getAttribute('aria-sort')])")

    def column(idx):
        return page.evaluate(f"() => {ROWS_JS}.filter(r => !r.hidden).map(r => r.children[{idx}].textContent.trim())")

    cost = lambda: [float(x.replace("$", "").replace(",", "")) for x in column(6)]
    page.locator("#bom-table thead th").nth(6).click()
    assert aria() == [["Cost", "ascending"]]
    c = cost()
    assert c == sorted(c) and c[0] == min(c) and len(c) == 40
    page.locator("#bom-table thead th").nth(6).click()
    assert aria() == [["Cost", "descending"]]
    c = cost()
    assert c == sorted(c, reverse=True) and c[0] == max(c)
    page.locator("#bom-table thead th").nth(4).click()
    assert aria() == [["Qty", "ascending"]]
    q = [int(x) for x in column(4)]
    assert q == sorted(q) and 9 in q and 10 in q and q.index(9) < q.index(10)
    page.locator("#bom-table thead th").nth(1).click()
    assert aria() == [["Item", "ascending"]]

    links = page.evaluate(f"""() => {ROWS_JS}.map(r => {{ const a = r.querySelector('a[data-testid="bom-vendor"]');
        return {{ id: r.dataset.id, href: a ? a.getAttribute('href') : null, target: a ? a.getAttribute('target') : null,
                  rel: a ? a.getAttribute('rel') : null, text: r.children[3].textContent.trim() }}; }})""")
    by_link = {x["id"]: x for x in links}
    for r in d["rows"]:
        x = by_link[r["id"]]
        if r["url"] and r["url"].startswith("https://"):
            assert x["href"] == r["url"] and x["target"] == "_blank" and "noopener" in x["rel"], r["id"]
        else:
            assert x["href"] is None and x["text"] == r["supplier"], r["id"]
    assert by_link["p01"]["href"] is None

    marks = page.evaluate(f"""() => {ROWS_JS}.map(r => {{ const m = r.querySelector('[data-testid="bom-verified"]');
        return {{ id: r.dataset.id, status: m ? m.dataset.status : null, title: m ? m.title : null, cls: m ? m.className : null }}; }})""")
    by_mark = {x["id"]: x for x in marks}
    assert len(by_mark) == 40
    for r in d["rows"]:
        m = by_mark[r["id"]]
        assert m["cls"] and "ds-badge" in m["cls"], r["id"]
        if r["verified"]:
            assert m["status"] == "VERIFIED" and "verified" in m["title"], r["id"]
        else:
            assert m["status"] == "UNVERIFIED" and m["title"] == "No verification record", r["id"]

    sel = "window.planeViewer.vp.state().selection.join() === 'wing'"
    page.evaluate("window.planeViewer.vp.select([])")
    page.locator('#bom-table tr[data-id="p05"]').click()
    page.wait_for_function(sel)
    page.evaluate("window.planeViewer.vp.select([])")
    page.locator('#bom-table tr[data-id="p05"]').focus()
    page.keyboard.press("Enter")
    page.wait_for_function(sel)
    page.evaluate("window.planeViewer.vp.select([])")
    page.locator('#bom-table tr[data-id="p05"]').focus()
    page.keyboard.press("Space")
    page.wait_for_function(sel)
    page.evaluate("window.planeViewer.vp.select([])")
    page.evaluate("window.planeViewer.vp.select(['wing'])")
    page.wait_for_selector('#bom-table tbody tr[data-id="p05"].active')
    active = page.evaluate("() => [...document.querySelectorAll('#bom-table tr.active')].map(r => r.dataset.id).sort()")
    assert active == sorted(r["id"] for r in d["rows"] if r["component_ids"])
    assert errors == []
    page.close()


GEOM_JS = """() => {
  const box = (e) => { const b = e.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height, r: b.right, b: b.bottom }; };
  const q = (s) => document.querySelector(s);
  const stage = q('#stage');
  return {
    doc: [document.documentElement.scrollWidth, innerWidth],
    stage: [stage.scrollWidth, stage.clientWidth],
    wide: [...document.querySelectorAll('#bom-page *')].filter(e => e.scrollWidth > e.clientWidth + 1 && !e.closest('.v-scroll')).map(e => e.tagName + '.' + e.className),
    metrics: box(q('#bom-page .ds-metrics')), bars: box(q('#bom-page .bom-bars')), filters: box(q('#bom-page .bom-filters')),
    table: box(q('#bom-page .v-scroll')), main: box(q('#bom-page .v-split-main')), aside: box(q('#bom-page > aside.v-split-view')),
    stage_box: box(stage),
    rows: [...document.querySelectorAll('#bom-table tbody tr')].map(x => x.getBoundingClientRect().height),
    h1: box(q('#bom-page h1')),
  };
}"""


@pytest.mark.parametrize("w,h", [(1440, 900), (1280, 720), (390, 800)])
def test_bom_geometry(browser, pages_base, w, h):
    page, errors = _open(browser, pages_base, _bom(), w, h)
    _ready(page)
    g = page.evaluate(GEOM_JS)
    assert g["doc"][0] <= g["doc"][1], g["doc"]
    assert g["stage"][0] <= g["stage"][1] + 1, g["stage"]
    assert g["wide"] == [], g["wide"]  # only the table container (.v-scroll and what it holds) may overflow
    for k in ("metrics", "bars", "filters"):
        assert g[k]["x"] >= -0.5 and g[k]["r"] <= w + 0.5, (k, g[k])
    boxes = [g[k] for k in ("metrics", "bars", "filters", "table")]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            area = max(0, min(a["r"], b["r"]) - max(a["x"], b["x"])) * max(0, min(a["b"], b["b"]) - max(a["y"], b["y"]))
            assert area == 0, (i, j, a, b)
    if w >= 1100:
        assert g["aside"]["x"] >= g["main"]["r"] - 1, (g["aside"], g["main"])
        assert g["aside"]["w"] >= 340 and g["aside"]["h"] >= 300, g["aside"]
        page.evaluate("document.getElementById('stage').scrollTop = 600")
        page.wait_for_function("document.getElementById('stage').scrollTop >= 500")
        s = page.evaluate(GEOM_JS)
        assert 0 <= s["aside"]["y"] - s["stage_box"]["y"] <= 24, (s["aside"], s["stage_box"])
        assert s["aside"]["b"] <= s["stage_box"]["b"] + 1 and s["aside"]["y"] >= s["stage_box"]["y"] - 1, s["aside"]
    else:
        assert g["aside"]["b"] <= g["metrics"]["y"] + 1, (g["aside"], g["metrics"])
        assert g["aside"]["h"] >= 240, g["aside"]
    if w >= 1280:
        assert max(g["rows"]) <= 60, max(g["rows"])
    assert g["h1"]["h"] > 0
    if w >= 1280:
        left = page.evaluate("() => [...document.querySelectorAll('#bom-page .ds-metric')].map(c => getComputedStyle(c).borderLeftWidth)")
        assert left[0] == "0px" and left[3] == "0px", ("a row start has a left divider", left)  # the first card of row two had 1px
    if w == 1440:
        assert max(g["rows"]) <= 40, ("a BOM row wraps", max(g["rows"]))
        assert page.evaluate("() => getComputedStyle(document.querySelector('#bom-table tbody tr td:nth-child(8)')).whiteSpace") == "nowrap"
    cards = page.evaluate("() => [...document.querySelectorAll('#bom-page .ds-metric')].map(c => { const v = c.querySelector('.v'); return [c.getBoundingClientRect().top, v.getBoundingClientRect().height, parseFloat(getComputedStyle(v).fontSize)]; })")
    for _top, vh, fs in cards:
        assert vh <= 1.6 * fs, ("metric value wraps", vh, fs)  # one line
    if w >= 1280:
        tops = [round(c[0]) for c in cards]
        assert tops[:3] == [tops[0]] * 3 and tops[3:] == [tops[3]] * 3 and tops[3] > tops[0], tops  # 3 + 3, rows share a top edge
    if w >= 1100:
        head = page.evaluate("() => [document.querySelector('#bom-page .pagehead').getBoundingClientRect().left, document.querySelector('#bom-view').getBoundingClientRect().left]")
        assert abs(head[0] - head[1]) <= 1, ("page head is not on the panel's left edge", head)
        row = page.evaluate("() => [...document.querySelectorAll('#bom-page .bom-filters > .ds-search, #bom-page .bom-filters > select')].map(e => e.getBoundingClientRect().top)")
        assert max(row) - min(row) <= 2, ("filters are not on one row", row)
    gap = page.evaluate("() => document.querySelector('#bom-page h2.ds-h1').getBoundingClientRect().top - document.querySelector('#bom-page .ds-metrics').getBoundingClientRect().bottom")
    assert gap >= 12, ("no space above the heading", gap)
    item = page.evaluate("() => { const s = document.querySelector('#bom-table tr[data-id=\"p03\"] td:nth-child(2) .bom-item'); return s ? [s.getBoundingClientRect().width, getComputedStyle(s).textOverflow, s.parentElement.title.length] : null; }")
    assert item is not None and item[0] <= 240 and item[1] == "ellipsis" and item[2] == 500, item
    if w >= 1280:
        vis = page.evaluate("""() => { const s = document.querySelector('#bom-page .v-scroll'); const sb = s.getBoundingClientRect();
            const heads = Object.fromEntries([...document.querySelectorAll('#bom-table thead th')].map(t => [t.textContent.trim(), [t.getBoundingClientRect().left, t.getBoundingClientRect().right]]));
            return { scroller: [sb.left, sb.right], scrollW: s.scrollWidth, clientW: s.clientWidth, heads }; }""")
        for name in ("Cost", "Verified"):
            left, right = vis["heads"][name]
            assert left >= vis["scroller"][0] - 1 and right <= vis["scroller"][1] + 1, (name, vis)
        if w == 1440:
            content = page.evaluate("() => { const t = document.getElementById('bom-table'); t.style.width = 'max-content'; const w = t.getBoundingClientRect().width; t.style.width = ''; return w; }")
            assert content <= vis["clientW"] - 6, ("the table's content is wider than its scroller less 6 px (real data and fonts are wider)", content, vis)
    assert errors == []
    page.close()


def test_bom_sort_headers_by_keyboard(browser, pages_base):
    d = _bom()
    page, errors = _open(browser, pages_base, d)
    _ready(page)
    assert page.locator("#bom-table thead th button").count() == 9
    page.locator("#bom-table thead th button").nth(6).focus()
    page.keyboard.press("Enter")
    aria = "() => [...document.querySelectorAll('#bom-table thead th')].map(t => t.getAttribute('aria-sort'))"
    assert page.evaluate(aria)[6] == "ascending" and page.evaluate(aria).count(None) == 8, page.evaluate(aria)
    page.keyboard.press("Space")
    assert page.evaluate(aria)[6] == "descending", page.evaluate(aria)
    costs = page.evaluate("() => [...document.querySelectorAll('#bom-table tbody tr')].map(r => parseFloat(r.children[6].textContent.replace(/[$,]/g, '')))")
    assert costs == sorted(costs, reverse=True)
    assert errors == []
    page.close()


def test_nav_extra_tags_are_set_off_from_their_labels(browser, pages_base):
    def index(route):
        r = route.fetch()
        j = r.json()
        base = next(d for d in j["designs"] if d["id"] == "mech-good")
        j["designs"].append({**base, "id": "concept-a-reborn", "name": "Concept A"})  # the extras show for this id (tools.js A)
        route.fulfill(response=r, json=j)

    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = collect(page)
    page.route("**/data/index.json", index)
    page.goto(pages_base + "#m=bom&d=concept-a-reborn")
    _ready(page)
    assert page.locator("#nav-extras").is_visible()
    tags = page.locator("#nav .xtag")
    assert tags.count() >= 1
    margin = tags.first.evaluate("e => parseFloat(getComputedStyle(e).marginLeft)")
    assert margin >= 4, margin
    assert errors == []
    page.close()


def test_bom_empty_and_readonly(browser, pages_base, studio_base):
    page, errors = _open(browser, pages_base)
    _ready(page)
    empty = page.locator('#bom-page [data-testid="bom-empty"]')
    assert empty.count() == 1 and empty.inner_text().strip() == "No priced BOM for this design."
    assert page.locator("#bom-page table.ds-table").count() == 0
    assert page.locator("#mode-bom [data-edit]").count() == 0
    assert errors == []
    page.close()
    studio = browser.new_page()
    studio.goto(studio_base + "#m=bom&d=mech-good")
    _ready(studio)
    assert studio.locator("#mode-bom [data-edit]").count() == 0
    studio.close()
    d = _bom()
    d["unpriced"] = ["x1"]
    page, errors = _open(browser, pages_base, d)
    _ready(page)
    caution = page.locator("#bom-page .ds-callout.caution")
    assert caution.count() == 1 and "x1" in caution.inner_text()
    assert errors == []
    page.close()


def test_bom_old_hashes(browser, pages_base):
    page, _ = _open(browser, pages_base, None, hash_="#m=bom&d=mech-good")
    _ready(page)
    assert page.evaluate("document.body.dataset.mode") == "bom"
    assert page.locator('[data-testid="nav-bom"]').get_attribute("aria-current") == "page"
    page.close()
    page, _ = _open(browser, pages_base, None, hash_="#m=budget&d=mech-good")
    _ready(page, "designs")
    assert page.evaluate("document.body.dataset.mode") == "designs"
    page.close()

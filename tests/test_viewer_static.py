"""Browser smoke tests for the viewer (one app: Studio with modes; the Pages build is the same app read-only)."""
from __future__ import annotations

import functools
import json
import os
import shutil
import threading
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml
from click.testing import CliRunner

if os.environ.get("CI"):
    import playwright.sync_api  # noqa: F401  (a missing install must fail loudly)
else:
    pytest.importorskip("playwright.sync_api")
from playwright.sync_api import Error as PWError, expect, sync_playwright  # noqa: E402

from hangar import cli, design as design_mod, studio  # noqa: E402
from testutil import copy_live_example  # noqa: E402

pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
CDN = "https://cdn.jsdelivr.net/npm/three@0.180.0/build/three.module.js"
MODES = ["designs", "compare", "stress", "bom", "build", "ledger"]


class _Server(ThreadingHTTPServer):
    request_queue_size = 64   # default 5 overflows under Chromium's parallel requests on Windows CI (T57)


def _serve(handler):
    httpd = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def _seed(designs: Path):
    copy_live_example(designs / "example-tailsitter-wing")
    shutil.copytree(FIXTURES / "four-bar", designs / "four-bar")
    (designs / "mech-good").mkdir()
    shutil.copy(FIXTURES / "mech-good.yaml", designs / "mech-good" / "plane.yaml")


@pytest.fixture(scope="module")
def pages_base(tmp_path_factory):
    root = tmp_path_factory.mktemp("pages")
    site = root / "site"
    shutil.copytree(REPO / "viewer", site, ignore=shutil.ignore_patterns("data", "updates", "docs"))
    _seed(root / "designs")
    (root / "ledger").mkdir()
    (root / "ledger" / "items.yaml").write_text(
        "schema: ledger/1\nitems:\n  - {id: R1, kind: ruling, text: t, source: quote, status: open, evidence: secret}\n")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cli, "DESIGNS_DIR", root / "designs", raising=False)
        mp.setattr(design_mod, "DESIGNS_DIR", root / "designs", raising=False)
        res = CliRunner().invoke(cli.cli, ["build-index", "--out", str(site / "data")])
    assert res.exit_code == 0, res.output
    (site / "data" / "branches.json").write_text('{"version": 1, "branches": []}\n')
    httpd = _serve(functools.partial(SimpleHTTPRequestHandler, directory=str(site)))
    yield f"http://127.0.0.1:{httpd.server_port}/"
    httpd.shutdown()
    httpd.server_close()


def _start_studio(tmp_path, monkeypatch, seed):
    designs = tmp_path / "designs"
    seed(designs)
    for mod in (cli, design_mod, studio):
        monkeypatch.setattr(mod, "DESIGNS_DIR", designs, raising=False)
    monkeypatch.setattr(studio, "STUDIO_DIR", tmp_path / ".studio")
    monkeypatch.setattr(studio, "DATA_DIR", tmp_path / ".studio" / "data")
    monkeypatch.setattr(studio, "CACHE_FILE", tmp_path / ".studio" / "cache.json")
    httpd = _serve(studio.make_handler(studio.Studio()))
    base = f"http://127.0.0.1:{httpd.server_port}"
    t0 = time.time()
    while time.time() - t0 < 240:
        with urllib.request.urlopen(base + "/api/state", timeout=60) as r:
            if not json.loads(r.read())["busy"]:
                break
        time.sleep(0.3)
    else:
        raise AssertionError("studio jobs did not finish")
    return httpd, base + "/"


@pytest.fixture
def studio_base(tmp_path, monkeypatch):
    httpd, base = _start_studio(tmp_path, monkeypatch, _seed)
    yield base
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def concept_a_studio(tmp_path, monkeypatch):
    httpd, base = _start_studio(tmp_path, monkeypatch, lambda d: shutil.copytree(REPO / "tests" / "fixtures" / "concept-a-frozen", d / "concept-a"))
    yield base
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def browser():
    def bail(msg):
        pytest.fail(msg) if os.environ.get("CI") else pytest.skip(msg)
    try:
        urllib.request.urlopen(CDN, timeout=10).close()
    except Exception:  # noqa: BLE001
        bail("three.js CDN unreachable")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        except PWError as e:
            if "Executable doesn't exist" not in str(e):
                raise
            bail("run: python -m playwright install chromium")
        yield b
        b.close()


def collect(page):
    errors = []
    page.on("console", lambda m: errors.append(f"{m.text} {m.location.get('url', '')}".strip()) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    return errors


@pytest.mark.parametrize("mode", MODES)
def test_every_mode_renders_without_console_errors(browser, pages_base, mode):
    page = browser.new_page()
    errors = collect(page)
    page.goto(f"{pages_base}#m={mode}&d=mech-good")
    sel = f"#mode-{mode}"
    page.wait_for_selector(f"{sel}[data-ready]", state="attached", timeout=60000)
    assert page.get_attribute(sel, "data-ready") == "1", page.inner_text(sel)
    assert page.is_visible(sel) and page.inner_text(sel).strip()
    assert page.evaluate("document.body.dataset.mode") == mode
    assert errors == []
    page.close()


def test_pages_build_has_no_edit_controls(browser, pages_base, studio_base):
    page = browser.new_page()
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    page.goto(pages_base + "#m=designs")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    assert page.locator("[data-edit]").count() == 0
    assert page.locator("#nav a[data-mode]").count() == 5
    assert "studio" not in page.evaluate("fetch('data/index.json').then(r => r.json())")
    assert not any("modes/edit.js" in u for u in requests)
    assert page.locator('[data-testid="btn-edit"], [data-testid="btn-validate"], [data-testid="btn-propose"], [data-testid="save"]').count() == 0
    page.goto(studio_base + "#m=designs")
    page.wait_for_selector("[data-edit]", state="attached", timeout=30000)
    assert page.locator("[data-edit]").count() > 0
    page.wait_for_selector('[data-testid="btn-validate"]', timeout=30000)
    assert page.locator('[data-testid="btn-propose"]').count() == 1
    assert page.evaluate("document.title") == "Plane Studio"
    page.close()


def test_shell_is_his_top_bar_and_side_nav_and_old_hashes_still_resolve(browser, pages_base, studio_base, concept_a_studio):
    # New function: no existing test covers the shell (top bar, grouped side-nav, mobile drawer); it needs both fixtures (U20.16-1).
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = collect(page)
    for base, did, other in ((pages_base, "mech-good", "example-tailsitter-wing"), (studio_base, "example-tailsitter-wing", "mech-good")):
        page.set_viewport_size({"width": 1440, "height": 900})
        page.goto(base + f"#m=designs&d={did}")
        page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
        for sel in ("header.ds-topbar", "nav.side-nav#nav", '[data-testid="home-link"]', "#design-picker", '[data-testid="theme-toggle"]'):
            assert page.is_visible(sel), sel
        for sel in ("#topbar", "#modes", ".appname", "#tools-menu"):
            assert page.locator(sel).count() == 0, sel
        assert page.evaluate("document.title") == "Plane Studio"
        assert page.evaluate("document.documentElement.dataset.theme") == "dark"
        assert page.locator("#nav .ng:not([hidden]) .ngh").all_inner_texts() == ["Overview", "Prove", "The plan"]
        assert page.locator("#nav a[data-mode]").all_inner_texts() == ["Aircraft", "Structures", "Build guide", "BOM", "Status"]
        for mode in ("designs", "stress", "build", "bom", "ledger"):
            assert page.locator(f'#nav a[data-mode="{mode}"]').get_attribute("data-testid") == "nav-" + mode
        assert page.locator('#nav [aria-current="page"]').count() == 1
        assert page.locator('[data-testid="nav-designs"]').get_attribute("aria-current") == "page"
        for mode in ("designs", "stress", "build", "bom", "ledger"):
            page.click(f'#nav a[data-mode="{mode}"]')
            page.wait_for_selector(f"#mode-{mode}[data-ready]", timeout=60000)
            assert page.evaluate("location.hash") == f"#m={mode}&d={did}"
            assert page.evaluate("document.body.dataset.mode") == mode
            for m in MODES:
                assert page.is_visible(f"#mode-{m}") == (m == mode), (mode, m)
            assert page.locator('#nav [aria-current="page"]').count() == 1
            assert page.locator(f'[data-testid="nav-{mode}"]').get_attribute("aria-current") == "page"
            assert page.is_visible("#aircraft-views") == (mode == "designs"), mode
        page.click('[data-testid="nav-designs"]')
        page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
        vp = page.locator("#vp-main").bounding_box()
        nav = page.locator("#nav").bounding_box()
        assert vp["width"] >= 300 and vp["height"] >= 300, vp
        assert vp["x"] >= nav["x"] + nav["width"], (vp, nav)
        assert vp["y"] < 450 and vp["y"] + vp["height"] <= 900, vp  # the viewport sits on the first screen, not pushed below the page head
        assert all(h <= 32 for h in page.locator("#parts-tree .row-main").evaluate_all("els => els.map(e => e.getBoundingClientRect().height)")), "a parts-tree row wraps"
        # the floating toolbar takes at most two rows and leaves the view cube clickable (U20.16-1 fixes)
        assert page.locator("#vp-toolbar").bounding_box()["height"] <= 90, page.locator("#vp-toolbar").bounding_box()  # two rows
        cube = page.locator("#view-cube").bounding_box()
        assert page.evaluate("([x, y]) => !!document.elementFromPoint(x, y).closest('#view-cube')", [cube["x"] + cube["width"] / 2, cube["y"] + cube["height"] / 2])
        assert cube["y"] >= page.locator("#vp-main").bounding_box()["y"] and cube["y"] + cube["height"] <= 900
        page.click('[data-testid="compare-toggle"]')
        page.wait_for_selector("#mode-compare[data-ready]", timeout=60000)
        assert page.evaluate("location.hash").startswith("#m=compare&a=")
        assert page.locator('[data-testid="nav-designs"]').get_attribute("aria-current") == "page"
        for old, mode in ((f"#m=bom&d={did}", "bom"), (f"#m=physics&d={did}", "designs"), (f"#d={did}", "designs")):
            page.goto(base + old)
            page.reload()
            page.wait_for_selector(f"#mode-{mode}[data-ready]", timeout=60000)
            assert page.evaluate("document.body.dataset.mode") == mode, old
            assert page.locator(f'[data-testid="nav-{mode}"]').get_attribute("aria-current") == "page", old
        page.click('[data-testid="design-picker"]')
        first = page.locator("#design-list li").first
        assert first.is_visible()
        gen, pop = page.locator("#generated").bounding_box(), page.locator("#sidebar").bounding_box()
        assert gen["y"] + gen["height"] <= pop["y"] + pop["height"] + 0.5, ("picker footer cut off", gen, pop)
        box, vpt = first.bounding_box(), page.viewport_size
        assert box["y"] >= 0 and box["x"] >= 0 and box["y"] + box["height"] <= vpt["height"] and box["x"] + box["width"] <= vpt["width"], box
        before = page.locator("#design-picker").inner_text()
        page.click(f'#design-list .design-item[data-id="{other}"]')
        page.wait_for_function(f"location.hash.includes('d={other}')")
        assert page.locator("#design-picker").inner_text() != before
        for href in page.locator("#nav a[data-mode]").evaluate_all("els => els.map(e => e.getAttribute('href'))"):
            assert f"d={other}" in href, href
        assert page.locator('[data-testid="home-link"]').get_attribute("href") == f"home.html#d={other}"
        assert page.locator('[data-testid="nav-home"]').get_attribute("href") == f"home.html#d={other}"
        if base == pages_base:
            assert page.locator("[data-edit]").count() == 0
            assert page.locator('[data-testid="btn-validate"], [data-testid="btn-propose"], [data-testid="btn-edit"], [data-testid="btn-review-apply"]').count() == 0
        else:
            page.goto(base + f"#m=designs&d={did}")
            page.wait_for_selector('[data-testid="btn-validate"]', timeout=30000)
            assert page.locator("[data-edit]").count() > 0
            assert page.is_visible('#page-actions [data-testid="btn-validate"]')
        page.click('[data-testid="theme-toggle"]')
        assert page.evaluate("document.documentElement.dataset.theme") == "light"
        assert page.is_visible("#nav")
        assert page.locator('[data-testid="theme-toggle"] use').get_attribute("href") == "#i-sun"
        page.click('[data-testid="theme-toggle"]')
        assert page.locator('[data-testid="theme-toggle"] use').get_attribute("href") == "#i-moon"
        page.set_viewport_size({"width": 1000, "height": 900})
        cells = [page.locator(s).bounding_box() for s in ("#parts-tree", "#center-col", "#side-right")]
        for k, c in enumerate(cells):  # the rail is 232 px beside the stage in his two-column rule (xp/explorer.css), so it needs 200, not 300 (U20.16-2a)
            assert c["x"] >= 0 and c["x"] + c["width"] <= 1000 and c["width"] >= (200 if k == 0 else 300), cells
        for i, a in enumerate(cells):
            for b in cells[i + 1:]:
                assert a["y"] + a["height"] <= b["y"] + 1 or b["y"] + b["height"] <= a["y"] + 1 or a["x"] + a["width"] <= b["x"] + 1 or b["x"] + b["width"] <= a["x"] + 1, cells
        assert page.evaluate("document.documentElement.scrollWidth") <= 1000
        page.set_viewport_size({"width": 390, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        tb = page.locator("#theme-toggle").bounding_box()
        assert tb["x"] >= 0 and tb["x"] + tb["width"] <= 390, tb
        expect(page.locator("#nav")).to_be_hidden()
        page.click("#menu")
        expect(page.locator("#nav")).to_be_visible()
        expect(page.locator("#nav-close")).to_be_focused()
        assert "nav-open" in page.evaluate("document.body.className")
        assert page.is_visible("#nav-close")
        page.click("#nav-close")
        expect(page.locator("#nav")).to_be_hidden()
        assert "nav-open" not in page.evaluate("document.body.className")
        page.click("#menu")
        expect(page.locator("#nav")).to_be_visible()
        page.click("#scrim", position={"x": 380, "y": 400})
        expect(page.locator("#nav")).to_be_hidden()
        assert errors == []
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(pages_base + "#m=designs&d=mech-good")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    assert page.locator('[data-testid="tool-sims"]').count() == 0
    page.goto(concept_a_studio + "#m=designs&d=concept-a")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    assert page.locator("#nav .ng:not([hidden]) .ngh").all_inner_texts()[-1] == "Concept A"
    for t in ("sims", "proof", "story", "film", "reel", "explorer"):
        a = page.locator(f'#nav [data-testid="tool-{t}"]')
        assert a.count() == 1 and a.is_visible(), t
        assert "Concept A" in a.locator(".xtag").text_content(), t
    assert errors == []
    page.close()


def test_root_opens_home_and_hashed_links_open_the_app(browser, pages_base, studio_base):
    # new function: no existing test checks where the bare root leads, and it needs both fixtures
    for base, did in ((pages_base, "mech-good"), (studio_base, "example-tailsitter-wing")):
        page = browser.new_page()
        errors = collect(page)
        page.goto(base)
        page.wait_for_url("**/home.html*", timeout=30000)
        assert "#m=designs" in page.locator('[data-testid="home-go"]').get_attribute("href")
        claims = page.locator('[data-testid="home-claims"]')
        if claims.is_visible():
            assert "#m=" in claims.get_attribute("href")
        page.goto(f"{base}index.html#m=designs&d={did}")
        page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
        assert "home.html" not in page.url
        page.goto(f"{base}index.html#d={did}")
        page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
        assert "home.html" not in page.url
        page.goto(f"{base}index.html")
        page.wait_for_url("**/home.html*", timeout=30000)
        page.click('[data-testid="home-go"]')
        page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
        assert "home.html" not in page.url
        # view-transition aborts on fast back-to-back navigations are a browser notice, not a page error (D174)
        assert [e for e in errors if "Transition was aborted" not in e] == []
        page.close()


def test_studio_edit_save_validate_propose(browser, studio_base, monkeypatch):
    from hangar.ops import edit as edit_ops
    calls = []
    URL = "https://github.com/davinciucberkeley-collab/dbf-hangar/pull/999"

    def fake_run(argv, cwd):
        calls.append(list(argv))
        if "--show-toplevel" in argv:
            return str(Path(cwd).parent)
        if "status" in argv:
            return " M plane.yaml\n"
        if "--abbrev-ref" in argv:
            return "main\n"
        if "pr" in argv and "create" in argv:
            return URL + "\n"
        return ""
    monkeypatch.setattr(edit_ops, "_run", fake_run)

    page = browser.new_page()
    errors = collect(page)
    page.goto(studio_base + "#m=designs&d=example-tailsitter-wing")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=120000)

    # edit one field, first without a why (refused), then with one
    page.click('[data-testid="btn-edit"]')
    page.get_by_role("button", name="Parts", exact=True).click()
    page.fill('tr[data-q^="wing wing"] input.sm', "185")
    page.select_option('[data-testid="save-kind"]', "subtract")
    page.click('[data-testid="save"]')
    page.wait_for_selector(".dlg-err:not([hidden])", timeout=30000)
    assert page.inner_text(".dlg-err") == "Say why in one line."
    page.fill('[data-testid="save-why"]', "lighter foam")
    page.click('[data-testid="save"]')
    page.wait_for_selector("dialog.dlg", state="detached", timeout=30000)

    ddir = studio.DESIGNS_DIR / "example-tailsitter-wing"
    assert "mass_g: 185" in (ddir / "plane.yaml").read_text()
    log = yaml.safe_load((ddir / "CHANGELOG.yaml").read_text())
    assert log[-1]["key"] == "components[wing].mass_g"
    assert log[-1]["why"] == "lighter foam" and log[-1]["kind"] == "subtract"

    # wait for the re-check, then validate
    t0 = time.time()
    while time.time() - t0 < 240:
        with urllib.request.urlopen(studio_base + "api/state", timeout=60) as r:
            if not json.loads(r.read())["busy"]:
                break
        time.sleep(0.3)
    else:
        raise AssertionError("studio jobs did not finish")
    page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=120000)
    page.click('[data-testid="btn-validate"]')
    page.wait_for_selector('[data-testid="validate-result"] .result', timeout=120000)
    req = urllib.request.Request(studio_base + "api/op/design.validate",
                                 data=json.dumps({"path": str(ddir)}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        body = e.read()
    card = json.loads(body)["data"]
    expected = {(r["check_id"], r["status"]) for t in card["tiers"] for r in t["results"]}
    actual = page.eval_on_selector_all(
        '[data-testid="validate-result"] .result',
        "els => els.map(e => [e.querySelector('.cid').textContent, e.querySelector('.ds-badge').textContent, e.className.split(' ')[1]])")
    assert {(c, s) for c, s, _ in actual} == expected
    assert all(s == cls for _, s, cls in actual), "each row must show its own status"
    assert page.inner_text('[data-testid="validate-result"] h3').startswith("Validation:")

    # propose a pull request (git and gh are faked at _run)
    page.click('[data-testid="btn-propose"]')
    assert page.input_value('[data-testid="propose-title"]') == "Edit example-tailsitter-wing"
    page.fill('[data-testid="propose-title"]', "Lighter wing foam")
    page.click('[data-testid="propose-go"]')
    page.wait_for_selector('a[data-testid="pr-link"]', timeout=30000)
    assert page.get_attribute('a[data-testid="pr-link"]', "href") == URL
    assert page.inner_text('a[data-testid="pr-link"]') == URL
    assert any(c[-2:] == ["design/example-tailsitter-wing/lighter-wing-foam"]
               or ("switch" in c and "-c" in c and "design/example-tailsitter-wing/lighter-wing-foam" in c) for c in calls)
    assert any("--title" in c and c[c.index("--title") + 1] == "Lighter wing foam" for c in calls)
    assert errors == []
    page.close()


def test_timeline_plays_mechanism_sweep(browser, pages_base):
    page = browser.new_page()
    errors = collect(page)
    page.goto(f"{pages_base}#m=designs&d=mech-good")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    assert page.inner_text('[data-follower="flap_hinge"]') == "0.0"
    assert page.inner_text('[data-testid="tl-input"]') == "0"
    before = page.locator("#vp-main canvas").screenshot()
    page.click('[data-testid="tl-play"]')
    page.wait_for_function("document.querySelector('[data-testid=tl-input]').textContent === '20'", timeout=15000)
    assert page.inner_text('[data-follower="flap_hinge"]') == "20.0"
    assert page.input_value('[data-testid="tl-scrub"]') == "20"
    after = page.locator("#vp-main canvas").screenshot()
    assert before != after
    assert errors == []
    page.close()


def _wait_studio_idle(base, timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        with urllib.request.urlopen(base + "api/state", timeout=60) as r:
            if not json.loads(r.read())["busy"]:
                return
        time.sleep(0.3)
    raise AssertionError("studio jobs did not finish")


def test_home_labels_concept_a_extras_and_hides_them_for_other_designs(browser, concept_a_studio, pages_base):
    # new function: no existing test opens the home page with tool lists
    extras = ["sims", "proof", "story", "pictures", "film", "fly", "explorer", "reel"]
    core = ["model", "build", "bom", "limits", "stress"]
    page = browser.new_page()
    errors = collect(page)
    page.goto(concept_a_studio + "home.html#d=concept-a")
    page.wait_for_selector('body[data-ready="1"]', timeout=60000)
    for t in extras:
        tile = page.locator(f'[data-testid="home-tool-{t}"]')
        assert tile.count() == 1, t
        assert "Concept A" in tile.text_content(), t
    for t in core:
        tile = page.locator(f'[data-testid="home-tool-{t}"]')
        assert tile.count() == 1, t
        assert tile.locator(".xtag").count() == 0, t
    page.goto(pages_base + "home.html#d=mech-good")
    page.wait_for_selector('body[data-ready="1"]', timeout=60000)
    for t in extras:
        assert page.locator(f'[data-testid="home-tool-{t}"]').count() == 0, t
    assert page.locator('[data-testid="home-tool-model"]').count() == 1
    page.goto(concept_a_studio + "index.html#m=designs&d=concept-a")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    assert "Concept A" in page.locator('[data-testid="tool-sims"]').text_content()
    page.goto(pages_base + "index.html#m=designs&d=mech-good")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    assert page.locator('[data-testid="tool-reel"]').count() == 0
    assert errors == []
    page.close()


@pytest.mark.parametrize("case", ["home.js not fetched", "imported file not fetched", "error while filling"])
def test_home_says_so_when_it_cannot_load(browser, pages_base, case):
    # new function: no existing test opens the home page with its program or its data broken
    page = browser.new_page()
    if case == "home.js not fetched":
        page.route("**/home.js", lambda r: r.abort())
    elif case == "imported file not fetched":
        page.route("**/tools.js", lambda r: r.abort())
    else:
        page.route("**/data/index.json", lambda r: r.fulfill(json={"designs": [None]}))
    page.goto(pages_base + "home.html")
    msg = page.locator("#stage-msg")
    expect(msg).to_be_visible(timeout=30000)
    expect(msg).to_have_text("This page could not load. Reload to try again.")
    assert msg.get_attribute("role") == "alert"
    assert page.locator('[data-testid="home-go"]').is_visible()
    page.close()


def test_home_keeps_its_specific_message_when_the_index_is_missing(browser, pages_base):
    # new function: the general load message must not replace the one that names the missing file
    page = browser.new_page()
    page.route("**/data/index.json", lambda r: r.abort())
    page.goto(pages_base + "home.html")
    msg = page.locator("#stage-msg")
    expect(msg).to_be_visible(timeout=30000)
    expect(msg).to_contain_text("Could not load data/index.json")
    assert msg.get_attribute("role") == "status"
    page.close()


def test_home_late_error_says_part_is_missing_and_outlasts_the_design_note(browser, pages_base):
    # new function: an error after the design name is up, with the "No design" note and its 6 s timer running
    page = browser.new_page()
    def with_bad_claims(route):
        index = route.fetch().json()
        for d in index["designs"]:
            d["claims"] = "bad.claims.json"   # every design points at a claims file that breaks the page while it fills
        route.fulfill(json=index)
    page.route("**/data/index.json", with_bad_claims)
    page.route("**/data/bad.claims.json", lambda r: r.fulfill(json={"claims": [None]}))
    page.clock.install()   # the page's 6 s timer is then stepped past instead of waited for
    page.goto(pages_base + "home.html#d=no-such-design")
    msg = page.locator("#stage-msg")
    expect(msg).to_have_text("Some of this page could not load. Reload to try again.", timeout=30000)
    assert msg.get_attribute("role") == "alert"
    assert page.locator("#name").text_content().strip() != "Hangar"
    page.clock.fast_forward(6500)
    expect(msg).to_be_visible()
    page.close()


def test_home_late_error_wording_does_not_depend_on_the_design_name(browser, pages_base):
    # new function: a design that is itself named "Hangar" still gets the "some of this page" wording
    page = browser.new_page()
    def named_hangar(route):
        index = route.fetch().json()
        for d in index["designs"]:
            d["name"] = "Hangar"; d["morphology"] = {}; d["claims"] = "bad.claims.json"   # no kind line, so the heading reads exactly "Hangar"
        route.fulfill(json=index)
    page.route("**/data/index.json", named_hangar)
    page.route("**/data/bad.claims.json", lambda r: r.fulfill(json={"claims": [None]}))
    page.goto(pages_base + "home.html")
    msg = page.locator("#stage-msg")
    expect(msg).to_have_text("Some of this page could not load. Reload to try again.", timeout=30000)
    assert page.locator("#name").text_content().strip() == "Hangar"
    page.close()


def test_home_says_a_saved_copy_is_shown_when_fresh_data_cannot_load(browser, pages_base):
    # new function: the copy from the last visit is on screen and the program cannot be fetched again
    page = browser.new_page()
    page.goto(pages_base + "home.html")
    page.wait_for_selector("body.filled", timeout=60000)
    page.wait_for_function("Object.keys(sessionStorage).some((k) => k.startsWith('hangar-home:'))", timeout=30000)
    name = page.locator("#name").text_content().strip()
    page.route("**/home.js", lambda r: r.abort())
    page.reload()
    msg = page.locator("#stage-msg")
    expect(msg).to_have_text("Saved copy: parts of it do not work. Reload to try again.", timeout=30000)
    assert msg.get_attribute("role") == "alert"
    assert page.locator("#name").text_content().strip() == name
    page.close()


def test_home_design_note_shows_then_goes(browser, pages_base):
    # new function: the "No design" note by itself, with nothing else failing
    page = browser.new_page()
    page.clock.install()
    page.goto(pages_base + "home.html#d=no-such-design")
    msg = page.locator("#stage-msg")
    expect(msg).to_contain_text('No design "no-such-design" here. Showing ', timeout=30000)
    assert msg.get_attribute("role") == "status"
    page.wait_for_selector("body.filled", timeout=60000)
    page.clock.fast_forward(6500)
    expect(msg).to_be_hidden()
    page.close()


def test_home_model_failure_outlasts_the_design_note(browser, pages_base):
    # new function: the model cannot be fetched while the "No design" note is up; the model message replaces it and stays
    page = browser.new_page()
    page.route("**/*.glb", lambda r: r.abort())
    page.clock.install()
    page.goto(pages_base + "home.html#d=no-such-design")
    msg = page.locator("#stage-msg")
    expect(msg).to_have_text("The 3-D model could not be loaded. The tools below still work.", timeout=30000)
    page.clock.fast_forward(6500)
    expect(msg).to_be_visible()
    assert msg.get_attribute("role") == "status"
    page.close()


def test_home_model_failure_does_not_replace_a_load_failure_message(browser, pages_base):
    # new function: the page has already said that part of it could not load when the model then fails; the first message stays
    page = browser.new_page()
    held = []   # the model request is kept waiting, so the claims error comes first
    def with_bad_claims(route):
        index = route.fetch().json()
        for d in index["designs"]:
            d["claims"] = "bad.claims.json"
        route.fulfill(json=index)
    page.route("**/data/index.json", with_bad_claims)
    page.route("**/data/bad.claims.json", lambda r: r.fulfill(json={"claims": [None]}))
    page.route("**/*.glb", lambda r: held.append(r))
    page.goto(pages_base + "home.html")
    msg = page.locator("#stage-msg")
    expect(msg).to_have_text("Some of this page could not load. Reload to try again.", timeout=30000)
    assert held and page.locator("#stage").get_attribute("data-ready") != "error"
    for route in held:
        route.abort()
    page.wait_for_selector('#stage[data-ready="error"]', timeout=30000)
    expect(msg).to_have_text("Some of this page could not load. Reload to try again.")
    assert msg.get_attribute("role") == "alert"
    page.close()


def test_home_shows_no_load_message_when_it_loads(browser, pages_base):
    # new function: the other half of the case above, a normal load keeps the message slot hidden
    page = browser.new_page()
    page.goto(pages_base + "home.html")
    page.wait_for_selector("body.filled", timeout=60000)
    assert page.locator("#stage-msg").get_attribute("role") == "status"
    assert not page.locator("#stage-msg").is_visible()
    page.close()


def test_propose_link_survives_real_git_side_effects(browser, concept_a_studio, monkeypatch):
    # Real git does two things the mocked test above does not: switching back to main rewrites plane.yaml to
    # main's version (so the design changes on disk and gets re-checked), and gh prints progress before the URL.
    from hangar.ops import edit as edit_ops
    URL = "https://github.com/davinciucberkeley-collab/dbf-hangar/pull/1"
    plane = studio.DESIGNS_DIR / "concept-a" / "plane.yaml"
    main_text = plane.read_text()  # the committed file; git restores it when we switch back to main

    def fake_run(argv, cwd):
        if "--show-toplevel" in argv:
            return str(Path(cwd).parent)
        if "status" in argv:
            return " M plane.yaml\n"
        if "--abbrev-ref" in argv:
            return "main\n"
        if "switch" in argv and "-c" in argv:
            return ""
        if "switch" in argv:
            time.sleep(2)
            plane.write_text(main_text)
            return ""
        if "pr" in argv and "create" in argv:
            time.sleep(4)  # gh talks to GitHub: seconds, while the poll loop keeps running
            return ("Creating pull request for design/concept-a/avionics-plate-mass into main "
                    f"in davinciucberkeley-collab/dbf-hangar\n\n{URL}\n")
        return ""
    monkeypatch.setattr(edit_ops, "_run", fake_run)

    page = browser.new_page()
    errors = collect(page)
    page.goto(concept_a_studio + "#m=designs&d=concept-a")
    page.wait_for_selector('#mode-designs[data-ready="1"]', timeout=60000)
    page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=240000)
    page.click('[data-testid="btn-edit"]')
    page.get_by_role("button", name="Parts", exact=True).click()
    page.fill('tr[data-q^="avn-001"] input.sm', "10")
    page.fill('[data-testid="save-why"]', "heavier plate")
    page.click('[data-testid="save"]')
    page.wait_for_selector("dialog.dlg", state="detached", timeout=30000)
    _wait_studio_idle(concept_a_studio)
    page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=240000)
    page.click('[data-testid="btn-validate"]')
    page.wait_for_selector('[data-testid="validate-result"]', timeout=240000)
    page.wait_for_selector('[data-testid="btn-propose"]', timeout=60000)

    page.click('[data-testid="btn-propose"]')
    page.fill('[data-testid="propose-title"]', "Avionics plate mass")
    page.click('[data-testid="propose-go"]')
    page.wait_for_selector('a[data-testid="pr-link"]', timeout=30000)
    expect(page.locator('[data-testid="pr-result"]')).to_be_in_viewport()
    assert page.get_attribute('a[data-testid="pr-link"]', "href") == URL
    assert page.locator(f'#toasts a[href="{URL}"]').count() == 1
    # the PR panel sits above the long validation list
    assert page.evaluate(
        "() => !!(document.querySelector('[data-testid=pr-result]').compareDocumentPosition("
        "document.querySelector('[data-testid=validate-result]')) & Node.DOCUMENT_POSITION_FOLLOWING)")
    page.wait_for_timeout(6000)  # longer than a normal toast lasts: a toast with a link must stay

    _wait_studio_idle(concept_a_studio)  # the revert triggers a re-check; the link must stay
    page.wait_for_selector('[data-testid="btn-validate"]:not([disabled])', timeout=240000)
    assert page.get_attribute('a[data-testid="pr-link"]', "href") == URL
    expect(page.locator('[data-testid="pr-result"]')).to_be_in_viewport()
    assert page.locator(f'#toasts a[href="{URL}"]').count() == 1
    assert errors == []
    page.close()


def test_test_servers_listen_with_a_large_backlog():
    httpd = _serve(SimpleHTTPRequestHandler)
    try:
        assert httpd.request_queue_size >= 64
    finally:
        httpd.shutdown()
        httpd.server_close()

import json

from click.testing import CliRunner
import pytest

import hangar.cli as cli_mod


def _real_paths():
    return {p.parent.name: p for p in cli_mod.list_designs(include_archived=True)}


def _stub_entry(seen):
    def stub(design, out):
        did = str(design.data.get("id", ""))
        seen.append(did)
        return {"id": did, "name": "", "status": "", "morphology": {}}
    return stub


def test_unknown_design_is_refused_and_creates_nothing(tmp_path):
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--out", str(tmp_path / "o"), "--design", "nope"])
    assert res.exit_code != 0
    assert "unknown design(s): nope" in res.output
    assert "concept-a" in res.output
    assert not (tmp_path / "o").exists()


def test_only_the_named_design_is_built(tmp_path, monkeypatch):
    import hangar.index as index_mod
    paths = _real_paths()
    chosen = [paths["example-tailsitter-wing"], paths["concept-a"]]
    monkeypatch.setattr(cli_mod, "list_designs", lambda: chosen)
    seen = []
    monkeypatch.setattr(index_mod, "design_entry", _stub_entry(seen))
    out = tmp_path / "o"
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--out", str(out), "--design", "example-tailsitter-wing"])
    assert res.exit_code == 0, res.output
    assert seen == ["example-tailsitter-wing"]
    designs = json.loads((out / "index.json").read_text())["designs"]
    assert len(designs) == 1
    assert designs[0]["id"] == "example-tailsitter-wing"


def test_two_designs_and_default(tmp_path, monkeypatch):
    import hangar.index as index_mod
    paths = _real_paths()
    chosen = [paths["example-tailsitter-wing"], paths["concept-a"]]
    monkeypatch.setattr(cli_mod, "list_designs", lambda: chosen)
    seen = []
    monkeypatch.setattr(index_mod, "design_entry", _stub_entry(seen))
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--out", str(tmp_path / "a"),
                                           "--design", "example-tailsitter-wing", "--design", "concept-a"])
    assert res.exit_code == 0, res.output
    assert sorted(seen) == ["concept-a", "example-tailsitter-wing"]

    seen.clear()
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--out", str(tmp_path / "b")])
    assert res.exit_code == 0, res.output
    assert sorted(seen) == ["concept-a", "example-tailsitter-wing"]


def test_option_is_documented():
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--help"])
    assert res.exit_code == 0
    assert "--design" in res.output


@pytest.mark.slow
def test_real_single_design_build_is_slow_but_works(tmp_path):
    out = tmp_path / "o"
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--archived", "--out", str(out), "--design", "example-tailsitter-wing"])
    assert res.exit_code == 0, res.output   # archived (D133): --archived lets --design name it
    assert (out / "example-tailsitter-wing.glb").exists()
    index = json.loads((out / "index.json").read_text())
    assert [d["id"] for d in index["designs"]] == ["example-tailsitter-wing"]


# U19.2 brief 3: <id>.rows.json next to the scorecard

def _tailsitter():
    from hangar.design import load_design
    return load_design(_real_paths()["example-tailsitter-wing"])


def test_rows_json_written_and_aligned(tmp_path):
    import hangar.index as index_mod
    design = _tailsitter()
    entry = index_mod.design_entry(design, tmp_path)
    fid = "example-tailsitter-wing"
    assert (tmp_path / f"{fid}.rows.json").exists()
    assert entry["rows"] == f"{fid}.rows.json"
    rows = json.loads((tmp_path / f"{fid}.rows.json").read_text())
    card = json.loads((tmp_path / f"{fid}.scorecard.json").read_text())
    assert len(rows["tiers"]) == len(card["tiers"])
    for rt, ct in zip(rows["tiers"], card["tiers"]):
        assert len(rt["rows"]) == len(ct["results"])
        for rr, cr in zip(rt["rows"], ct["results"]):
            assert rr["check_id"] == cr["check_id"]
            assert rr["status"] == cr["status"]


def test_scorecard_json_unchanged_by_rows(tmp_path):
    import hangar.index as index_mod
    from hangar.checks import validate
    design = _tailsitter()
    index_mod.design_entry(design, tmp_path)
    fid = "example-tailsitter-wing"
    # text mode: Path.write_text translates "\n" to CRLF on Windows, so compare decoded text
    assert (tmp_path / f"{fid}.scorecard.json").read_text() == index_mod.dumps(validate(design).to_dict()) + "\n"


def test_rows_json_failure_does_not_break_index(tmp_path, monkeypatch):
    import hangar.index as index_mod
    fid = "example-tailsitter-wing"

    def boom(card, design):
        raise RuntimeError("text problem")
    monkeypatch.setattr(index_mod, "rows_json", boom)
    entry = index_mod.design_entry(_tailsitter(), tmp_path)
    assert entry["rows"] is None
    assert not (tmp_path / f"{fid}.rows.json").exists()
    assert entry["scorecard"] == f"{fid}.scorecard.json"


def test_rows_have_text(tmp_path):
    import hangar.index as index_mod
    fid = "example-tailsitter-wing"
    index_mod.design_entry(_tailsitter(), tmp_path)
    rows = json.loads((tmp_path / f"{fid}.rows.json").read_text())
    for tier in rows["tiers"]:
        for row in tier["rows"]:
            if row["status"] != "PASS":
                assert row["title"], row["check_id"]
                assert row["sentence"], row["check_id"]


def test_build_index_archived_entries_are_tagged(tmp_path, monkeypatch):
    import hangar.index as index_mod
    from hangar.design import archived_designs
    monkeypatch.setattr(index_mod, "design_entry",
                        lambda design, out: {"id": design.data["id"], "name": "", "status": "", "morphology": {}})
    out = tmp_path / "o"
    res = CliRunner().invoke(cli_mod.cli, ["build-index", "--out", str(out), "--archived"])
    assert res.exit_code == 0, res.output
    archived = {p.parent.name for p in archived_designs()}
    entries = json.loads((out / "index.json").read_text())["designs"]
    tagged = [e["id"] for e in entries if e["id"] in archived]
    assert tagged, "no archived entries were built"
    for entry in entries:
        if entry["id"] in archived:
            assert entry.get("archived") is True, entry["id"]
        else:
            assert "archived" not in entry, entry["id"]


def test_bom_json_concept_a_reborn_numbers():
    import hangar.index as index_mod
    from hangar.design import load_design, DESIGNS_DIR
    from hangar.ops.bom import cost_op
    path = DESIGNS_DIR / "concept-a-reborn" / "plane.yaml"
    d = load_design(path)
    b = index_mod.bom_json(d)
    assert b["design"] == "concept-a-reborn"
    assert b["cap_usd"] == 2000
    assert len(b["rows"]) == 57
    assert b["unpriced"] == []
    assert b["total_usd"] == 1421.16  # P04 / V02 / V07 page reads of 2026-12-09 (DBF-Combined D-284, D-285), 2026-12-18 re-check (D172)
    assert b["mvp_usd"] == 1421.16  # P04 / V02 / V07 page reads of 2026-12-09 (DBF-Combined D-284, D-285), 2026-12-18 re-check (D172)
    assert b["reusable_usd"] == 888.18  # after the P04 / V02 / V07 page reads (D-284, D-285), 2026-12-18 re-check (D172)
    assert b["consumable_usd"] == 532.98  # 2026-12-18 re-check (D172)
    assert b["remaining_usd"] == 578.84  # after the P04 / V02 / V07 page reads (D-284, D-285), 2026-12-18 re-check (D172)
    assert b["attempts"] == 2
    assert {s["key"]: s["cost_usd"] for s in b["subsystems"]} == {
        "p": 147.47, "w": 251.77, "v": 353.4, "m": 31.76, "r": 250.83, "t": 224.92, "g": 118.45, "b": 24.99, "other": 17.57}  # p and v after the P04 / V02 / V07 page reads (D-284, D-285), 2026-12-18 re-check (D172)
    assert round(sum(s["cost_usd"] for s in b["subsystems"]), 2) == b["total_usd"]
    by = {r["id"]: r for r in b["rows"]}
    for i in ("p01", "w01", "t9"):
        assert by[i]["reusable"] is True, i
    for i in ("p02", "r03", "t1"):
        assert by[i]["reusable"] is False, i
    p01 = by["p01"]
    assert p01["qty"] == 4 and p01["unit_cost_usd"] == 22.99 and p01["cost_usd"] == 91.96
    assert p01["component_ids"][0] == "prp-001-ll"
    assert p01["url"].startswith("https://")
    assert b["total_usd"] == cost_op(str(path)).data["total_usd"]


def test_summarize_edges():
    from hangar.budget import summarize, is_reusable, subsystem_of
    a = summarize([{"id": "r01", "qty": 1, "unit_cost_usd": 30.0}], 20)
    assert a["attempts"] == 0 and a["remaining_usd"] == -10.0
    b = summarize([{"id": "p01", "qty": 1, "unit_cost_usd": 5.0}], 100)
    assert b["attempts"] is None
    c = summarize([{"id": "r01", "qty": 2}], 100)
    assert c["unpriced"] == ["r01"] and c["total_usd"] == 0
    assert c["rows"][0]["unit_cost_usd"] is None and c["rows"][0]["cost_usd"] == 0
    e = summarize([{"id": "r01", "qty": 1, "unit_cost_usd": 30.0}], None)
    assert e["attempts"] is None and e["remaining_usd"] is None
    assert subsystem_of("zz9") == "other"
    assert is_reusable("zz9") is False
    assert is_reusable("p02") is False
    assert is_reusable("w04") is True


def test_bom_json_none_without_bom_and_entry_key(tmp_path):
    import hangar.index as index_mod
    assert index_mod.bom_json(_tailsitter()) is None
    assert index_mod.design_entry(_tailsitter(), tmp_path)["bom"] is None
    assert index_mod.error_entry("x", "boom")["bom"] is None


# U20.1-4: <id>.claims.json lists the claims that name parts (the inspector's claims list)

def test_claims_json_lists_claims_with_parts():
    from test_claims import MINI  # importing it registers the mini calcs
    from hangar.design import load_design, DESIGNS_DIR
    import hangar.index as index_mod
    r = index_mod.claims_json(load_design(MINI))
    c0 = r["claims"][0]
    assert r["design"] == "claims-mini" and len(r["claims"]) == 1
    assert (c0["id"], c0["title"], c0["status"], c0["parts"]) == ("CL-MASS-GATE", "Primary mass within cap", None, ["center_body", "wing", "battery"])
    assert c0["limit"] == {"op": "<=", "value": 500} and c0["margin_abs"] is False and c0["margin"] == pytest.approx(-0.1)
    assert c0["computed_status"] == "FAIL"   # T-201: the status of the same recompute run as the numbers; stored status stays None
    assert index_mod.claims_json(_tailsitter()) is None
    r = index_mod.claims_json(load_design(DESIGNS_DIR / "concept-a-reborn" / "plane.yaml"))
    assert r is not None
    assert all(c["parts"] for c in r["claims"])
    assert any("wng-001" in c["parts"] for c in r["claims"])


def test_claims_json_carries_graph_numbers():
    """T-194: each exported claim carries the claims graph's value, limit, margin, margin_abs and unit unchanged."""
    from hangar.design import load_design, DESIGNS_DIR
    from hangar.claims.graph import load_claims
    import hangar.index as index_mod
    d = load_design(DESIGNS_DIR / "concept-a-reborn" / "plane.yaml")
    g = load_claims(d)
    res = {r.id: r for r in g.recompute()}
    out = {c["id"]: c for c in index_mod.claims_json(d)["claims"]}
    assert out
    for cid, c in out.items():
        r = res[cid]
        assert (c["value"], c["limit"], c["margin"], c["margin_abs"]) == (r.value, r.limit, r.margin, r.margin_abs)
        assert c["computed_status"] == r.status   # T-201: same run as the numbers
        assert c["status"] == g.nodes[cid].get("status")   # stored status kept separate
        assert c["unit"] == g.nodes[cid].get("unit", "")
    c = out["CL-A-MASS-PRED"]
    assert c["limit"]["op"] == "<=" and isinstance(c["limit"]["value"], (int, float)) and c["unit"] == "kg"   # no fixed limit or sign: both moved with the PR #16 re-import and with mtow_g 1470 -> 1979 (dde1797, D171)


def test_design_links_exported_unchanged_or_none(tmp_path):
    """T-194: index entries carry the design's links list as written, None when it has none."""
    from hangar.design import Design
    import hangar.index as index_mod
    d = _tailsitter()
    assert index_mod.design_entry(d, tmp_path)["links"] is None
    links = [{"label": "Build film", "url": "https://example.org/film"}]
    d2 = Design({**d.data, "links": links}, d.path)
    assert index_mod.design_entry(d2, tmp_path)["links"] == links
    assert index_mod.error_entry("x", "boom")["links"] is None


def test_claims_key_in_entries(tmp_path):
    import hangar.index as index_mod
    assert index_mod.design_entry(_tailsitter(), tmp_path)["claims"] is None
    assert index_mod.error_entry("x", "boom")["claims"] is None
    assert index_mod.design_entry(_tailsitter(), tmp_path)["build"] is None
    assert index_mod.error_entry("x", "boom")["build"] is None


# U20.1-5-1: <id>.build.json, the build stages read from assembly.sequence (Build mode)

def test_build_json_stages():
    from types import SimpleNamespace as NS
    import hangar.index as index_mod
    comps = [{"id": "wing", "geometry": {"box": [1, 1, 1]}}, {"id": "bolt", "geometry": {"point_mass": {"distributed": True, "reason": "x"}}}]
    d = NS(data={"id": "t", "assembly": {"sequence": [{"step": 2, "add": ["bolt"], "note": "proxies"}, {"step": 1, "add": ["wing", "gone"], "tool": "epoxy", "note": "A1: Wing core | ShopBot the core. | Check: straight"}]}}, components=comps)
    assert index_mod.build_json(d) == {"design": "t", "stages": [{"step": 1, "id": "A1", "title": "Wing core", "line": "ShopBot the core.", "check": "straight", "tool": "epoxy", "parts": ["wing"]}]}
    d.data["assembly"]["sequence"][1]["note"] = "A2: Spar through the core"
    s = index_mod.build_json(d)["stages"][0]
    assert s["id"] == "A2" and s["title"] == "Spar through the core" and s["line"] is None and s["check"] is None
    d.data["assembly"]["sequence"][1]["note"] = "mass proxies stuff"
    s = index_mod.build_json(d)["stages"][0]
    assert s["id"] is None and s["title"] == "mass proxies stuff"
    assert index_mod.build_json(NS(data={"id": "t"}, components=comps)) is None
    from hangar.design import load_design, DESIGNS_DIR
    r = index_mod.build_json(load_design(DESIGNS_DIR / "concept-a-reborn" / "plane.yaml"))
    assert len(r["stages"]) == 48
    assert r["stages"][0]["id"] == "A1"
    assert r["stages"][0]["parts"][0] == "wng-001"
    assert r["stages"][2]["id"] == "A2b" and r["stages"][2]["parts"] == ["wng-002"]
    assert r["stages"][6]["id"] == "A2"
    assert all(s["parts"] for s in r["stages"])
    # U20.13: stage text by step id from DBF-Combined a77e7de4 (D164, D167)
    assert r["stages"][0]["title"] == "Wing core on the bench"
    assert r["stages"][0]["line"].startswith("ShopBot the S5010 core")
    assert r["stages"][0]["check"].startswith("Core straight within 1 mm")
    assert r["stages"][0]["tool"].startswith("ShopBot CNC")
    assert all(s["line"] and s["check"] and s["tool"] for s in r["stages"])

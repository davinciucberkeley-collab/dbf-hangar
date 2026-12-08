from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("select_tests", ROOT / "harness/ci/select_tests.py")
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)


@pytest.fixture
def areas():
    return st.load_areas(ROOT / "tests/areas.yaml")


_D, _V, _DO, _K = "designs", "viewer", "docs", "knowledge"
_SELECT_ROWS = [
    (["designs/c172-rc/plane.yaml"], False, ["base", _D], "designs/c172-rc"),
    (["designs/concept-a/plane.yaml", "designs/c172-rc/x/y.yaml"], False, ["base", _D], "designs/c172-rc designs/concept-a"),
    (["viewer/index.html"], False, ["base", _V], "none"),
    (["viewer/app.js", "designs/c172-rc/plane.yaml"], False, ["base", _V, _D], "designs/c172-rc"),
    (["docs/team-guide.md"], False, ["base", _DO], "none"),
    (["knowledge/concepts/a.md"], False, ["base", _K], "none"),
    (["tests/test_gates.py"], False, ["base", "tests/test_gates.py"], "none"),
    (["tests/test_gates.py", "viewer/a.js"], False, ["base", _V, "tests/test_gates.py"], "none"),
    (["tests/test_zzz_deleted.py"], False, ["base"], "none"),
    (["plans/x.md", "PROGRESS.md", "reviews/y.md", "ledger/z.md"], False, ["base"], "none"),
    ([], False, ["base"], "none"),
    (["designs\\c172-rc\\plane.yaml"], False, ["base", _D], "designs/c172-rc"),
    (["designs/not-a-design/plane.yaml"], False, ["base", _D], "all"),
    (["core/hangar/checks.py"], True, [], "all"),
    (["schema/x.json"], True, [], "all"),
    (["standards/tiers.yaml"], True, [], "all"),
    (["pyproject.toml"], True, [], "all"),
    (["pytest.ini"], True, [], "all"),
    ([".github/workflows/validate.yml"], True, [], "all"),
    (["harness/ci/select_tests.py"], True, [], "all"),
    (["tests/conftest.py"], True, [], "all"),
    (["tests/areas.yaml"], True, [], "all"),
    (["tests/fixtures/design-verdicts.json"], True, [], "all"),
    (["README.md"], True, [], "all"),
    (["designs/README.md"], True, [], "all"),
    (["skills/a/SKILL.md"], True, [], "all"),
    (["designs/c172-rc/plane.yaml", "core/hangar/a.py"], True, [], "all"),
    (["viewer/a.js", "bench/x"], True, [], "all"),
]


@pytest.mark.parametrize("changed,full,files_from,baseline", _SELECT_ROWS)
def test_select_table(areas, changed, full, files_from, baseline):
    got = st.select(changed, areas)
    assert got["full"] is full
    if full:
        assert got["files"] == []
        assert got["baseline"] == "all"
        return
    want: set[str] = set()
    for item in files_from:
        if item == "base":
            want |= set(areas["base"])
        elif item in areas["areas"]:
            want |= set(areas["areas"][item]["tests"])
        else:
            want.add(item)
    for c in changed:  # D150: tests naming a changed design id ride along
        parts = c.replace("\\", "/").split("/")
        if parts[0] == "designs" and len(parts) > 2:
            want |= st.tests_naming(parts[1])
    assert got["files"] == sorted(want)
    assert got["baseline"] == baseline


@pytest.mark.parametrize("event,ref_name,dispatch_full,forced", [
    ("push", "main", "true", True),
    ("push", "std/u20-4-s2-5", "true", False),
    ("push", "std/integration-w35-3", "true", True),
    ("pull_request", "std/integration-w36-1", "true", True),
    ("pull_request", "std/u20-4-s2-5", "true", False),
    ("schedule", "main", "true", True),
    ("workflow_dispatch", "std/u20-4-s2-5", "true", True),
    ("workflow_dispatch", "std/u20-4-s2-5", "false", False),
])
def test_force_reason_table(event, ref_name, dispatch_full, forced):
    got = st.force_reason(event, ref_name, dispatch_full)
    if forced:
        assert isinstance(got, str) and got
    else:
        assert got is None


@pytest.mark.parametrize("pattern,path,ok", [
    ("designs/*/**", "designs/a/b/c.yaml", True),
    ("designs/*/**", "designs/a/x", True),
    ("designs/*/**", "designs/a", False),
    ("designs/*/**", "designs/README.md", False),
    ("core/**", "core/hangar/x.py", True),
    ("pyproject.toml", "pyproject.toml", True),
    ("*.md", "docs/a.md", False),
    ("tests/test_*.py", "tests/test_a.py", True),
    ("tests/test_*.py", "tests/fixtures/test_a.py", False),
])
def test_glob_match_table(pattern, path, ok):
    assert st.glob_match(pattern, path) is ok


def test_every_mapped_test_file_exists(areas):
    # separate from test_select_table: this asserts over the data, not over select()
    lists = [areas["base"]] + [a["tests"] for a in areas["areas"].values()]
    for names in lists:
        assert len(names) == len(set(names))
        for n in names:
            assert (ROOT / n).is_file(), n


def test_cli_reads_changed_file_and_prints_four_lines(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    f = tmp_path / "changed.txt"
    f.write_text("designs/c172-rc/plane.yaml\n", encoding="utf-8")
    assert st.main(["--event", "push", "--ref-name", "std/x", "--changed-file", str(f)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "full=false"
    assert lines[1] == "reason=scoped"
    assert lines[2].startswith("files=tests/test_applicability.py")
    assert lines[3] == "baseline=designs/c172-rc"
    assert st.main(["--event", "push", "--ref-name", "main", "--changed-file", str(f)]) == 0
    assert capsys.readouterr().out.splitlines()[0] == "full=true"


def test_design_id_selects_the_tests_that_name_it(areas):
    # D150: a changed designs/<id>/ path adds every tests/test_*.py whose text names <id>
    got = st.select(["designs/concept-a/plane.yaml"], areas)["files"]
    assert "tests/test_calcs_concept_a.py" in got
    assert "tests/test_concept_a_param.py" in got
    assert "tests/test_viewer_model.py" not in got


def test_diff_uses_no_renames_so_a_rename_out_of_a_full_glob_forces_full(monkeypatch, capsys):
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return st.subprocess.CompletedProcess(cmd, 0, stdout="core/a.py\ndocs/a.py\n", stderr="")

    monkeypatch.setattr(st.subprocess, "run", fake_run)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    assert st.main(["--event", "push", "--ref-name", "std/x"]) == 0
    assert "--no-renames" in seen["cmd"]
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "full=true" and "core/a.py" in out[1]

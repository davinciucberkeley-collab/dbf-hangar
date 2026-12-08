from pathlib import Path
import yaml

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "pages.yml"

def _wf():
    d = yaml.safe_load(WF.read_text(encoding="utf-8"))
    d["on"] = d.get("on", d.get(True))   # PyYAML reads the bare key `on` as True
    return d

def test_pages_triggers_main_dispatch_schedule_and_any_branch_push():
    on = _wf()["on"]
    assert on["push"]["branches"] == ["**"]
    assert on["push"]["paths-ignore"] == ["plans/**", "reviews/**", "ledger/**", "PROGRESS.md"]
    assert on["schedule"] == [{"cron": "17 3 * * *"}]
    assert "workflow_dispatch" in on

def test_pages_build_reads_all_branches_but_builds_main():
    steps = _wf()["jobs"]["build"]["steps"]
    co = next(s for s in steps if s.get("uses", "").startswith("actions/checkout"))
    assert co["with"] == {"ref": "main", "fetch-depth": 0, "lfs": True}
    runs = [s.get("run", "") for s in steps]
    i = next(k for k, r in enumerate(runs) if r == "plane build-index --out viewer/data")
    assert runs[i + 1] == "plane build-branches --out viewer/data --base origin/main"
    bb = steps[i + 1]
    assert bb["continue-on-error"] is True
    assert "branches.json" in runs[i + 2] and "test -f" in runs[i + 2]
    assert not any("lfs fetch" in r for r in runs)
    check = runs[i + 3]
    assert "branches.json" in check and "d['version']==2" in check and "'studio' not in d" in check

def test_pages_branch_pushes_only_dispatch_and_never_deploy_from_the_branch():
    jobs = _wf()["jobs"]
    cond = "github.event_name != 'push' || github.ref == 'refs/heads/main'"
    assert jobs["build"]["if"] == cond
    assert jobs["deploy"]["needs"] == "build"
    kick = jobs["kick"]
    assert kick["if"] == "github.event_name == 'push' && github.ref != 'refs/heads/main'"
    assert kick["permissions"] == {"actions": "write"}
    assert any("gh workflow run pages.yml --ref main" in s.get("run", "") for s in kick["steps"])

def test_pages_concurrency_is_one_group_that_never_cancels_a_deploy():
    assert _wf()["concurrency"] == {"group": "pages", "cancel-in-progress": False}

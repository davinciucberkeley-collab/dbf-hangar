import json, subprocess, threading, time, types, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import pytest, yaml
from click.testing import CliRunner
import hangar.branches as br
import hangar.cli as cli_mod
from hangar import studio


def _git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=Test Author", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                           "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout


def _write(repo, rel, text):
    p = repo / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "work"; r.mkdir()
    _git(r, "init", "-b", "main")
    _write(r, "designs/a/plane.yaml", "id: a\nname: A\nstatus: concept\n")
    _write(r, "designs/b/plane.yaml", "id: b\nname: B\nstatus: concept\n")
    _write(r, "README.md", "x\n")
    _git(r, "add", "."); _git(r, "commit", "-m", "base")
    _git(r, "checkout", "-b", "feat/x")
    _write(r, "designs/a/plane.yaml", "id: a\nname: A changed\nstatus: concept\n")
    _write(r, "designs/new/plane.yaml", "id: new\nname: New\nstatus: concept\n")
    _git(r, "add", "."); _git(r, "commit", "-m", "change a, add new")
    _git(r, "checkout", "main"); _git(r, "checkout", "-b", "docs-only")
    _write(r, "README.md", "y\n"); _git(r, "add", "."); _git(r, "commit", "-m", "docs")
    _git(r, "checkout", "main")
    return r


@pytest.fixture
def clone(repo, tmp_path):
    bare = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-b", "main", str(bare))
    _git(repo, "remote", "add", "origin", str(bare))
    _git(repo, "push", "origin", "main", "feat/x", "docs-only")
    c = tmp_path / "clone"
    _git(tmp_path, "clone", str(bare), str(c))
    return c


@pytest.fixture
def stubs(monkeypatch):
    seen = []
    def load(p):
        p = Path(p); return types.SimpleNamespace(data=yaml.safe_load(p.read_text(encoding="utf-8")), base_dir=p.parent)
    def entry(design, out):
        out = Path(out); out.mkdir(parents=True, exist_ok=True)
        did = design.data["id"]; seen.append(did)
        return {"id": did, "name": design.data["name"], "glb": f"{did}.glb", "scorecard": f"{did}.scorecard.json", "rows": None, "error": None}
    monkeypatch.setattr(br, "load_design", load)
    monkeypatch.setattr(br, "design_entry", entry)
    return seen


def test_slugify_is_url_safe_and_unique():
    assert br.slugify("feat/x") == "feat-x"
    assert br.slugify("a b:c") == "a-b-c"
    assert br.slugify("feat-x", {"feat-x"}) == "feat-x-2"
    assert br.slugify("feat-x", {"feat-x", "feat-x-2"}) == "feat-x-3"
    assert br.slugify("///") == "branch"
    assert br.slugify("con") == "branch-con" and br.slugify("NUL.txt") == "branch-NUL.txt" and br.slugify("com1") == "branch-com1" and br.slugify("com0") == "branch-com0" and br.slugify("LPT0.log") == "branch-LPT0.log"   # Windows device names
    assert br.slugify("console") == "console" and br.slugify("feat/con") == "feat-con"


def test_list_branches_keeps_only_non_main_branches_that_change_designs(repo, monkeypatch):
    got = br.list_branches(repo, "main", include_local=True)
    assert [g["ref"] for g in got] == ["feat/x"]
    assert got[0]["changed"] == ["a", "new"]
    assert got[0]["author"] == "Test Author"
    assert len(got[0]["sha"]) == 40
    assert br.list_branches(repo, "main") == []
    # sorted by instant, not by the date text: 10:00-05:00 is 15:00Z, later than 12:00+00:00 (T201)
    for name, when in (("late-west", "2026-01-01T10:00:00-0500"), ("early-utc", "2026-01-01T12:00:00+0000")):
        monkeypatch.setenv("GIT_COMMITTER_DATE", when)
        monkeypatch.setenv("GIT_AUTHOR_DATE", when)
        _git(repo, "checkout", "-b", name, "main")
        _write(repo, "designs/b/plane.yaml", f"id: b\nname: {name}\nstatus: concept\n")
        _git(repo, "add", "."); _git(repo, "commit", "-m", name)
    _git(repo, "checkout", "main")
    assert [g["ref"] for g in br.list_branches(repo, "main", include_local=True)] == ["feat/x", "late-west", "early-utc"]


def test_list_branches_reads_remote_refs_of_a_clone(clone):
    assert br.default_base(clone) == "origin/main"
    assert [g["ref"] for g in br.list_branches(clone)] == ["feat/x"]
    with pytest.raises(ValueError, match="nope"):
        br.list_branches(clone, "nope")


def test_build_branches_writes_files_and_builds_only_changed_designs(clone, tmp_path, stubs):
    out = tmp_path / "o"; work = tmp_path / "w"
    res = br.build_branches(clone, out, work_dir=work)
    assert sorted(stubs) == ["a", "new"]
    assert res == json.loads((out / "branches.json").read_text())
    assert res["version"] == 1 and res["base"] == "origin/main"
    assert len(res["branches"]) == 1
    b = res["branches"][0]
    assert b["ref"] == "feat/x" and b["slug"] == "feat-x" and b["changed_designs"] == ["a", "new"]
    assert b["index"] == "branches/feat-x/index.json" and b["error"] is None and b["author"] == "Test Author"
    ix = json.loads((out / "branches/feat-x/index.json").read_text())
    assert ix["version"] == 2 and ix["slug"] == "feat-x"
    assert ix["sha"] == b["sha"]
    assert len(ix["base_sha"]) == 40
    assert [d["id"] for d in ix["designs"]] == ["a", "new"]
    assert all(d["ref"] == "feat-x" for d in ix["designs"])
    assert ix["designs"][0]["glb"] == "branches/feat-x/a.glb"
    assert ix["designs"][0]["rows"] is None
    assert list(work.iterdir()) == []
    assert _git(clone, "worktree", "list").strip().count("\n") == 0


def test_build_branches_removes_stale_branch_folders_and_can_reuse(clone, tmp_path, stubs):
    out = tmp_path / "o"; work = tmp_path / "w"
    (out / "branches" / "old").mkdir(parents=True)
    (out / "branches" / "old" / "x.txt").write_text("x")
    br.build_branches(clone, out, work_dir=work)
    assert not (out / "branches" / "old").exists()
    stubs.clear()
    res = br.build_branches(clone, out, work_dir=work, reuse=True)
    assert stubs == []
    assert res["branches"][0]["slug"] == "feat-x" and res["branches"][0]["changed_designs"] == ["a", "new"]
    assert json.loads((out / "branches.json").read_text())["branches"][0]["changed_designs"] == ["a", "new"]
    br.build_branches(clone, out, work_dir=work)
    assert sorted(stubs) == ["a", "new"]


def test_one_failing_design_is_an_error_entry_and_the_rest_still_builds(clone, tmp_path, stubs, monkeypatch):
    good = br.design_entry
    def entry(d, o):
        if d.data["id"] == "a":
            raise RuntimeError("boom")
        return good(d, o)
    monkeypatch.setattr(br, "design_entry", entry)
    out = tmp_path / "o"
    br.build_branches(clone, out, work_dir=tmp_path / "w")
    ix = json.loads((out / "branches/feat-x/index.json").read_text())
    by = {d["id"]: d for d in ix["designs"]}
    assert by["a"]["error"] == "boom" and by["a"]["glb"] is None
    assert by["new"]["error"] is None
    # a branch design whose id is not a slug is refused before design_entry (it would write outside branches/<slug>/)
    real_load = br.load_design
    def evil_load(p):
        d = real_load(p)
        if d.data["id"] == "new":
            d.data["id"] = "../x"
        return d
    monkeypatch.setattr(br, "load_design", evil_load)
    stubs.clear()
    out2 = tmp_path / "o2" / "deep"
    br.build_branches(clone, out2, work_dir=tmp_path / "w2")
    ix2 = json.loads((out2 / "branches/feat-x/index.json").read_text())
    bad = [d for d in ix2["designs"] if "not a slug" in (d["error"] or "")]
    assert [d["id"] for d in bad] == ["new"] and bad[0]["glb"] is None
    assert "../x" not in stubs
    assert sorted(p.name for p in (tmp_path / "o2").iterdir()) == ["deep"]
    assert sorted(p.name for p in out2.iterdir()) == ["branches", "branches.json"]


def test_licensed_overlay_design_is_not_built_into_a_tracked_folder(clone, tmp_path, stubs, monkeypatch):
    roots = []
    def refuse(out, root=None):
        roots.append(root)
        return False, "tracked"
    monkeypatch.setattr(br.overlay, "output_allowed", refuse)
    monkeypatch.setattr(br.overlay, "design_overlay_parts", lambda d: ["lic"] if d.data["id"] == "a" else [])
    out = tmp_path / "o"
    br.build_branches(clone, out, work_dir=tmp_path / "w")
    assert stubs == ["new"]
    ix = json.loads((out / "branches/feat-x/index.json").read_text())
    a = [d for d in ix["designs"] if d["id"] == "a"][0]
    assert "licensed CAD overlay" in a["error"]
    assert None in roots and clone in roots   # judged against the running checkout and against --repo


def test_branch_that_cannot_be_checked_out_is_listed_with_an_error(clone, tmp_path, stubs, monkeypatch):
    real = br._git
    def fake(repo, *args):
        if args[0:2] == ("worktree", "add"):
            raise subprocess.CalledProcessError(1, "git")
        return real(repo, *args)
    monkeypatch.setattr(br, "_git", fake)
    out = tmp_path / "o"
    res = br.build_branches(clone, out, work_dir=tmp_path / "w")
    assert res["branches"][0]["index"] is None and res["branches"][0]["error"]
    assert (out / "branches.json").is_file()


def test_build_branches_cli(repo, tmp_path, stubs):
    out = tmp_path / "o"
    result = CliRunner().invoke(cli_mod.cli, ["build-branches", "--out", str(out), "--repo", str(repo), "--base", "main", "--local"])
    assert result.exit_code == 0, result.output
    assert "branches.json" in result.output
    assert [b["ref"] for b in json.loads((out / "branches.json").read_text())["branches"]] == ["feat/x"]
    result = CliRunner().invoke(cli_mod.cli, ["build-branches", "--out", str(out), "--repo", str(repo), "--base", "nope"])
    assert result.exit_code != 0 and "nope" in result.output


@pytest.fixture
def studio_env(clone, tmp_path, monkeypatch):
    (tmp_path / "designs").mkdir()
    monkeypatch.setattr(studio, "DESIGNS_DIR", tmp_path / "designs")
    monkeypatch.setattr(studio, "STUDIO_DIR", tmp_path / ".studio")
    monkeypatch.setattr(studio, "DATA_DIR", tmp_path / ".studio" / "data")
    monkeypatch.setattr(studio, "CACHE_FILE", tmp_path / ".studio" / "cache.json")
    monkeypatch.setattr(studio, "REPO_ROOT", clone)
    return clone


def _wait(st, job, secs=60):
    t0 = time.time()
    while time.time() - t0 < secs:
        j = next(x for x in st.jobs if x["id"] == job["id"])
        if j["state"] in ("done", "error"):
            return j
        time.sleep(0.05)
    raise AssertionError("branches job did not finish")


def test_studio_branches_job_builds_into_the_data_dir_and_cleans_up(studio_env, tmp_path, stubs):
    st = studio.Studio()
    j = _wait(st, st.submit("branches", "", "Update branch views"))
    assert j["state"] == "done", j
    assert j["message"] == "1 branch view(s)"
    data = json.loads((studio.DATA_DIR / "branches.json").read_text())
    assert [b["ref"] for b in data["branches"]] == ["feat/x"]
    assert (studio.DATA_DIR / "branches" / "feat-x" / "index.json").is_file()
    assert list((tmp_path / ".studio" / "branch-work").iterdir()) == []
    assert _git(studio_env, "worktree", "list").strip().count("\n") == 0
    stubs.clear()
    j = _wait(st, st.submit("branches", "", "Update branch views"))
    assert j["state"] == "done" and stubs == []          # tip and base unchanged: nothing rebuilt


def test_studio_branches_route_queues_a_job(studio_env, stubs):
    st = studio.Studio()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), studio.make_handler(st))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def post():
        req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_port}/api/branches", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    try:
        a = post()
        assert a["kind"] == "branches" and a["label"] == "Update branch views"
        assert _wait(st, a)["state"] == "done"
        assert post()["id"] != a["id"]                    # a finished job does not block a new one
    finally:
        httpd.shutdown()
        httpd.server_close()

"""Read-only views of branches that change designs/ (branches.json + branches/<slug>/index.json).

Computation uses the code and standards of the checkout that runs the command (main in CI);
only the design folders come from each branch's temporary worktree.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .design import load_design
from .geom import overlay
from .ids import ID_RE
from .index import design_entry, error_entry, dumps

FILE_KEYS = ("glb", "scorecard", "rows", "mass", "parts", "mechanisms", "fea", "bom", "claims", "build")


def _git(repo, *args) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout


_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(0, 10)), *(f"LPT{i}" for i in range(0, 10))}  # device names: a folder of this name fails on Windows


def slugify(ref: str, taken: set[str] | None = None) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", ref).strip("-.") or "branch"
    if base.split(".")[0].upper() in _WIN_RESERVED:
        base = f"branch-{base}"
    slug, n = base, 2
    while taken and slug in taken:
        slug = f"{base}-{n}"
        n += 1
    return slug


def default_base(repo: Path) -> str:
    try:
        _git(repo, "rev-parse", "--verify", "-q", "origin/main")
        return "origin/main"
    except subprocess.CalledProcessError:
        return "main"


def list_branches(repo: Path, base: str | None = None, include_local: bool = False) -> list[dict]:
    base = base or default_base(repo)
    try:
        _git(repo, "rev-parse", "--verify", "-q", base)
    except subprocess.CalledProcessError:
        raise ValueError(f"base {base} not found") from None
    fmt = "--format=%(refname)%1f%(objectname)%1f%(authorname)%1f%(committerdate:iso-strict)%1f%(committerdate:unix)"
    prefixes = ["refs/remotes/origin/"] + (["refs/heads/"] if include_local else [])
    stamp: dict[str, int] = {}
    found: dict[str, dict] = {}
    for prefix in prefixes:  # local last, so a name present in both takes the local one
        for line in _git(repo, "for-each-ref", "--sort=-committerdate", fmt, prefix.rstrip("/")).splitlines():
            parts = line.split("\x1f")
            if len(parts) != 5 or not parts[0].startswith(prefix):
                continue
            ref = parts[0][len(prefix):]
            if ref in ("main", "HEAD"):
                continue
            found[ref] = {"ref": ref, "sha": parts[1], "author": parts[2], "date": parts[3]}
            stamp[ref] = int(parts[4])
    out = []
    for info in found.values():
        names = set()
        for path in _git(repo, "diff", "--name-only", f"{base}...{info['sha']}", "--", "designs/").splitlines():
            segs = path.split("/")
            if len(segs) >= 3:
                names.add(segs[1])
        if names:
            out.append({**info, "changed": sorted(names)})
    out.sort(key=lambda i: stamp[i["ref"]], reverse=True)
    return out


def _prefixed(entry: dict, slug: str) -> dict:
    entry = dict(entry)
    for k in FILE_KEYS:
        if isinstance(entry.get(k), str):
            entry[k] = f"branches/{slug}/{entry[k]}"
    entry["ref"] = slug
    return entry


def build_branches(repo: Path, out: Path, *, base: str | None = None, include_local: bool = False, fetch: bool = False,
                   max_branches: int = 20, work_dir: Path | None = None, reuse: bool = False,
                   log=lambda m: None) -> dict:
    repo, out = Path(repo), Path(out)
    if fetch:
        try:
            _git(repo, "fetch", "--prune", "origin")
        except subprocess.CalledProcessError as e:
            log(f"fetch failed: {e}")
    base = base or default_base(repo)
    infos = list_branches(repo, base, include_local)[:max_branches]
    base_sha = _git(repo, "rev-parse", base).strip()
    taken: set[str] = set()
    for info in infos:
        info["slug"] = slugify(info["ref"], taken)
        taken.add(info["slug"])
    bdir = out / "branches"
    bdir.mkdir(parents=True, exist_ok=True)
    for child in bdir.iterdir():
        if child.is_dir() and child.name not in taken:
            shutil.rmtree(child, ignore_errors=True)
    temp = work_dir is None
    work = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="plane-branches-"))
    work.mkdir(parents=True, exist_ok=True)
    for child in work.iterdir():
        shutil.rmtree(child, ignore_errors=True)
    _git(repo, "worktree", "prune")
    listed = []
    try:
        for info in infos:
            slug, sha = info["slug"], info["sha"]
            row = {"ref": info["ref"], "slug": slug, "sha": sha, "author": info["author"], "date": info["date"],
                   "changed_designs": info["changed"], "index": f"branches/{slug}/index.json", "error": None}
            ipath = bdir / slug / "index.json"
            wt = work / slug
            try:
                if reuse and ipath.is_file():
                    try:
                        old = json.loads(ipath.read_text(encoding="utf-8"))
                    except ValueError:
                        old = {}
                    if old.get("sha") == sha and old.get("base_sha") == base_sha:
                        row["changed_designs"] = [d["id"] for d in old.get("designs", [])]
                        listed.append(row)
                        continue
                shutil.rmtree(bdir / slug, ignore_errors=True)
                _git(repo, "worktree", "add", "--detach", str(wt), sha)
                bout = bdir / slug
                bout.mkdir(parents=True, exist_ok=True)
                checks = [overlay.output_allowed(bout), overlay.output_allowed(bout, root=repo)]  # the running checkout and the --repo clone: either may track bout
                allowed = all(ok for ok, _why in checks)
                entries = []
                for name in info["changed"]:
                    plane = wt / "designs" / name / "plane.yaml"
                    if not plane.is_file():
                        continue
                    try:
                        design = load_design(plane)
                    except Exception as e:  # noqa: BLE001
                        entries.append(_prefixed(error_entry(name, str(e)), slug))
                        continue
                    did = str(design.data.get("id", name))
                    if not ID_RE.fullmatch(did):
                        entries.append(_prefixed(error_entry(name, f"design id {did!r} is not a slug; not built"), slug))
                        continue
                    if not allowed and overlay.design_overlay_parts(design):
                        entries.append(_prefixed(error_entry(did, "uses licensed CAD overlay parts; not published",
                                                             design.data), slug))
                        continue
                    try:
                        entry = design_entry(design, bout)
                    except Exception as e:  # noqa: BLE001
                        entry = error_entry(did, str(e), design.data)
                    entries.append(_prefixed(entry, slug))
                ipath.write_text(dumps({"version": 2, "ref": info["ref"], "slug": slug, "sha": sha, "base_sha": base_sha,
                                        "designs": entries}) + "\n", encoding="utf-8")
                row["changed_designs"] = [e["id"] for e in entries]
            except (subprocess.CalledProcessError, OSError) as e:
                log(f"branch {info['ref']} failed: {e}")
                row["index"], row["error"] = None, str(e)
            finally:
                try:
                    _git(repo, "worktree", "remove", "--force", str(wt))
                except (subprocess.CalledProcessError, OSError):
                    pass
                shutil.rmtree(wt, ignore_errors=True)
            listed.append(row)
    finally:
        try:
            _git(repo, "worktree", "prune")
        except (subprocess.CalledProcessError, OSError):
            pass
        if temp:
            shutil.rmtree(work, ignore_errors=True)
    res = {"version": 1, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "base": base,
           "branches": listed}
    out.mkdir(parents=True, exist_ok=True)
    (out / "branches.json").write_text(dumps(res) + "\n", encoding="utf-8")
    return res

"""CI rule (D143): pick the test files a std/** push or PR must run, from tests/areas.yaml.

Prints full=, reason=, files=, baseline= (and appends them to $GITHUB_OUTPUT when set). Always exits 0.
Any doubt (unmapped path, core change, git failure) means a full run.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
_TEST_FILE = re.compile(r"tests/test_[^/]*\.py")


def glob_match(pattern: str, path: str) -> bool:
    out = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.fullmatch("".join(out), path) is not None


def load_areas(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _norm(p: str) -> str:
    p = p.strip().replace("\\", "/")
    return p[2:] if p.startswith("./") else p


def _full(reason: str) -> dict:
    return {"full": True, "reason": reason, "files": [], "baseline": "all"}


def tests_naming(design_id: str) -> set[str]:
    """D150: every tests/test_*.py whose text names the design id (whole word, so `c172-rc` never matches `c172-rc2`)."""
    pat = re.compile(r"(?<![\w-])" + re.escape(design_id) + r"(?![\w-])")
    out = set()
    for f in sorted((ROOT / "tests").glob("test_*.py")):
        if pat.search(f.read_text(encoding="utf-8", errors="replace")):
            out.add(f"tests/{f.name}")
    return out


def select(changed: list[str], areas: dict, exists=None) -> dict:
    exists = exists or (lambda p: (ROOT / p).is_file())
    added: set[str] = set()
    ids: set[str] = set()
    for raw in changed:
        path = _norm(raw)
        hit = next((g for g in areas.get("full", []) if glob_match(g, path)), None)
        if hit:
            return _full(f"{path} matches full glob {hit}")
        if any(glob_match(g, path) for g in areas.get("ignore", [])):
            continue
        if _TEST_FILE.fullmatch(path):
            if exists(path):
                added.add(path)
            continue
        matched = False
        for name, area in areas.get("areas", {}).items():
            if any(glob_match(g, path) for g in area["paths"]):
                matched = True
                added.update(area["tests"])
                if name == "designs":
                    ids.add(path.split("/")[1])
                    added |= tests_naming(path.split("/")[1])
        if not matched:
            return _full(f"{path} matches no area")
    if not ids:
        baseline = "none"
    elif all((ROOT / "designs" / i).is_dir() for i in ids):
        baseline = " ".join(f"designs/{i}" for i in sorted(ids))
    else:
        baseline = "all"
    return {"full": False, "reason": "scoped", "files": sorted(set(areas.get("base", [])) | added), "baseline": baseline}


def force_reason(event: str, ref_name: str, dispatch_full: str = "true") -> str | None:
    if event == "schedule":
        return "nightly schedule runs everything"
    if event == "push" and ref_name == "main":
        return "push to main runs everything"
    if ref_name.startswith("std/integration-"):
        return "integration head runs everything"
    if event == "workflow_dispatch" and dispatch_full != "false":
        return "dispatch with full=true runs everything"
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--event", required=True)
    ap.add_argument("--ref-name", required=True)
    ap.add_argument("--dispatch-full", default="true")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--changed-file")
    ap.add_argument("--areas", default=str(ROOT / "tests/areas.yaml"))
    a = ap.parse_args(argv)

    result = None
    why = force_reason(a.event, a.ref_name, a.dispatch_full)
    if why is not None:
        result = _full(why)
    else:
        changed = None
        if a.changed_file:
            changed = Path(a.changed_file).read_text(encoding="utf-8").splitlines()
        else:
            p = subprocess.run(["git", "diff", "--name-only", "--no-renames", f"{a.base}...HEAD"], cwd=ROOT, capture_output=True, text=True)
            if p.returncode == 0:
                changed = p.stdout.splitlines()
        if changed is None:
            result = _full("git diff failed")
        else:
            result = select([c for c in changed if c.strip()], load_areas(Path(a.areas)))
    lines = [f"full={'true' if result['full'] else 'false'}", f"reason={result['reason']}",
             f"files={' '.join(result['files'])}", f"baseline={result['baseline']}"]
    print("\n".join(lines))
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

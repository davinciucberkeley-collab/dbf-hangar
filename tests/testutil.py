"""Plain helpers shared by the validator tests. Not a conftest, so importing it never collides with tests/harness/conftest.py."""
import re
import shutil
from pathlib import Path

from hangar.design import DESIGNS_DIR, Scorecard

EXAMPLE_PATH = DESIGNS_DIR / "example-tailsitter-wing" / "plane.yaml"


def copy_live_example(dst: Path) -> None:
    """Copy the example as a live design. The repo copy is archived (status: retired, D133); Studio and the viewer picker give archived
    designs no checks, so tests that drive the live path un-retire the sandbox copy only. The archived behaviour is covered by test_archived_designs."""
    shutil.copytree(EXAMPLE_PATH.parent, dst)
    p = dst / "plane.yaml"
    text, n = re.subn(r"(?m)^status: retired$", "status: concept", p.read_text(encoding="utf-8"))
    assert n == 1, "the example no longer has one `status: retired` line; update copy_live_example"
    p.write_text(text, encoding="utf-8")


def statuses(scorecard: Scorecard, check_id: str) -> list[str]:
    """Statuses of every result with this check_id, across all tiers."""
    return [r.status for t in scorecard.tiers for r in t.results if r.check_id == check_id]

# PDL 1.0 designs that predate generators; new designs are not listed on purpose
LEGACY_DESIGNS = ("c0-a1", "c0-a2", "c0-a3", "c0-lift-cruise", "concept-a", "example-tailsitter-wing", "tiltwing-cakir")

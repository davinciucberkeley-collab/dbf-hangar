"""viewer/lib.js verifiedMark: pure helper behind the BOM mode's verified marker (T-190). Needs node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

LIB = (Path(__file__).resolve().parents[1] / "viewer" / "lib.js").as_uri()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_verified_mark_helper():
    code = (f"import {{ verifiedMark }} from '{LIB}';"
            "console.log(JSON.stringify([verifiedMark(null), verifiedMark(undefined), verifiedMark({}),"
            "verifiedMark({by:'A',date:'2026-12-08',method:'webfetch'})]));")
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout
    none, undef, empty, full = json.loads(out)
    assert none == undef and none["label"] == "-" and none["verified"] is False
    assert empty["verified"] is True and empty["title"] == "verified"
    assert full == {"label": "verified", "verified": True, "title": "verified 2026-12-08, by webfetch, checked by A"}

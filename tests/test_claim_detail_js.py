"""viewer/lib.js claimNumbers: pure formatting behind the inspector's claim value, limit and margin (T-194). Needs node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

LIB = (Path(__file__).resolve().parents[1] / "viewer" / "lib.js").as_uri()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_claim_numbers_helper():
    code = (f"import {{ claimNumbers }} from '{LIB}';"
            "console.log(JSON.stringify([claimNumbers({value:1.9183274319,limit:{op:'<=',value:1.47},margin:-0.3049846,margin_abs:false,unit:'kg'}),"
            "claimNumbers({value:2,limit:{op:'>=',value:0},margin:2,margin_abs:true,unit:'mm'}),"
            "claimNumbers({value:null,limit:null,margin:null}),claimNumbers({}),claimNumbers(null)]));")
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout
    a, b, c, d, e = json.loads(out)
    assert a == {"value": "1.918 kg", "limit": "<= 1.47 kg", "margin": "-30.5%"}
    assert b == {"value": "2 mm", "limit": ">= 0 mm", "margin": "+2 mm abs"}
    assert c == d == e == {"value": None, "limit": None, "margin": None}

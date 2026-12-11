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


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_claim_status_helper_pairs_status_with_numbers():
    """T-201: the status shown is the computed one (same run as the numbers); the stored one is labelled only when it differs."""
    code = (f"import {{ claimStatus }} from '{LIB}';"
            "console.log(JSON.stringify([claimStatus({status:null,computed_status:'FAIL'}),"
            "claimStatus({status:'PASS',computed_status:'PASS'}),"
            "claimStatus({status:'PASS',computed_status:'FAIL'}),"
            "claimStatus({status:'PASS',computed_status:null}),"
            "claimStatus({status:null,computed_status:null}),claimStatus(null)]));")
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout
    a, b, c, d, e, f = json.loads(out)
    assert a == {"status": "FAIL", "stored": None}
    assert b == {"status": "PASS", "stored": None}
    assert c == {"status": "FAIL", "stored": "stored: PASS"}
    assert d == {"status": "PASS", "stored": None}   # no computed status: the stored one is the only one
    assert e == f == {"status": None, "stored": None}

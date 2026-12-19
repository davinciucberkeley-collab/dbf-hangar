"""viewer/lib.js jointsOf: the joints a part sits in, with method, rating and connection as parts.json holds them (T-199 A). Needs node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

LIB = (Path(__file__).resolve().parents[1] / "viewer" / "lib.js").as_uri()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_joints_of_helper():
    parts = {"attachments": [
        {"label": "E-1", "parent": "a", "child": "b", "method": "glued", "rated_load_n": 5.2, "rating_basis": "derived", "connection": "CT-EPOXY", "seat": "pod recess"},
        {"label": "b->c", "parent": "b", "child": "c"},  # old index: no joint fields
        {"label": "E-3", "parent": "x", "child": "y", "method": "bolted", "rated_load_n": 0.2, "rating_basis": "placeholder"},
    ]}
    code = (f"import {{ jointsOf }} from '{LIB}';"
            f"const p={json.dumps(parts)};"
            "console.log(JSON.stringify([jointsOf(p,'b'),jointsOf(p,'a'),jointsOf(p,'x'),jointsOf(p,'zz'),jointsOf(null,'a')]));")
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout
    b, a, x, zz, none = json.loads(out)
    assert [j["label"] for j in b] == ["E-1", "b->c"]
    assert b[0] == {"label": "E-1", "other": "a", "role": "child", "method": "glued", "rating": "5.2 N (derived)",
                    "connection": "CT-EPOXY", "seat": "pod recess"}
    assert b[1] == {"label": "b->c", "other": "c", "role": "parent", "method": None, "rating": None, "connection": None, "seat": None}
    assert a[0]["role"] == "parent" and a[0]["other"] == "b"
    assert x[0]["rating"] == "0.2 N (placeholder)" and x[0]["connection"] is None
    assert zz == [] and none == []

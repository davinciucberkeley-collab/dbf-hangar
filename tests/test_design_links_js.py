"""viewer/lib.js designLinks: only http(s) urls become links, anything else stays text (T-194). Needs node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

LIB = (Path(__file__).resolve().parents[1] / "viewer" / "lib.js").as_uri()


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_design_links_helper():
    code = (f"import {{ designLinks }} from '{LIB}';"
            "console.log(JSON.stringify([designLinks([{label:'Film',url:'https://a.org/x'},{label:'Old',url:'http://a.org'},"
            "{label:'Bad',url:'javascript:alert(1)'},{label:'',url:'https://b.org'},{url:'https://c.org'},null,7]),"
            "designLinks(null),designLinks('https://a.org'),designLinks([])]));")
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout
    a, n, s, e = json.loads(out)
    assert a == [{"label": "Film", "href": "https://a.org/x", "text": "https://a.org/x"},
                 {"label": "Old", "href": "http://a.org", "text": "http://a.org"},
                 {"label": "Bad", "href": None, "text": "javascript:alert(1)"},
                 {"label": "https://b.org", "href": "https://b.org", "text": "https://b.org"},
                 {"label": "https://c.org", "href": "https://c.org", "text": "https://c.org"}]
    assert n == s == e == []

"""viewer/ safe to publish: no ?base= override of the media host, no local user path, no unfinished home claim (U20.15 S3, S4, S7)."""
import re
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
LOCAL_PATH = re.compile(r"C:\\{1,4}Users\\{1,4}(?!\\{0,4}you\b)", re.I)


@pytest.mark.parametrize("name", ["film.js", "pictures.js"])
def test_film_and_pictures_take_no_base_from_the_address(name):
    assert "q.get('base')" not in (VIEWER / name).read_text(encoding="utf-8")


def test_no_local_user_path_under_viewer():
    hits = []
    for f in VIEWER.rglob("*"):
        if f.is_file() and f.suffix in {".json", ".js", ".html", ".css"}:
            text = f.read_text(encoding="utf-8", errors="replace")
            if LOCAL_PATH.search(text):
                hits.append(f.relative_to(VIEWER).as_posix())
    assert not hits, "local user path in: " + ", ".join(hits[:5])


def test_home_lede_does_not_say_the_aircraft_is_built():
    home = (VIEWER / "home.js").read_text(encoding="utf-8")
    assert "to be built by four students" in home
    assert not re.search(r"(?<!to be )built by four students", home)

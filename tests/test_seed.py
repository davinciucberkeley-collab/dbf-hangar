import importlib.metadata
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

def test_package_is_hangar_and_cli_still_plane():
    import hangar
    assert hangar.__version__.startswith("1.0.0.dev")
    # primary check: the declaration in pyproject.toml, independent of any install or PATH
    declared = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
    assert declared["plane"] == "hangar.cli:main"
    # optional check: the installed entry point loads to hangar.cli.main; skipped only when the package is not installed
    try:
        importlib.metadata.distribution("dbf-hangar")
    except importlib.metadata.PackageNotFoundError:
        pytest.skip("dbf-hangar is not installed; the pyproject declaration above was checked")
    from hangar import cli as cli_module
    eps = [e for e in importlib.metadata.entry_points(group="console_scripts") if e.name == "plane"]
    assert eps and eps[0].value == "hangar.cli:main"
    assert eps[0].load() is cli_module.main

def test_no_aircraft_platform_package_left():
    assert not (REPO / "core" / "aircraft_platform").exists()
    assert (REPO / "core" / "hangar" / "cli.py").exists()

def test_provenance_lists_every_imported_top_level_path():
    prov = (REPO / "PROVENANCE.md").read_text(encoding="utf-8")
    for p in ["core/", "schema/", "standards/", "tests/", "designs/", "knowledge/", "skills/", "viewer/", "docs/", ".github/"]:
        assert p in prov
    assert "f462468" in prov
    assert "viewer/shell.css" in prov and "redesign/site/app.html" in prov
    assert "viewer/ui/statusbar.js" in prov and "viewer/ui/tree.js" in prov and "viewer/ui/sidetabs.js" in prov
    assert "i-stop" in prov or "ds-callout" in prov
    for p in ["viewer/xp/", "viewer/xp/proofs/vendor/", "viewer/reel/", "viewer/film/concept-a.json", "viewer/pictures/concept-a.json", "9157cb07"]:
        assert p in prov, p
    assert (REPO / "viewer" / "reel" / "img" / "opencae-bracket-von-mises.webp").exists()
    assert "opencae-bracket-von-mises.webp" in prov and "permission" in prov
    assert "a80570e3" in prov
    assert "D-287" in prov and "D-288" in prov
    assert "viewer/modes/bom.js" in prov
    assert "viewer/modes/build.js" in prov

def test_meshes_are_lfs_tracked():
    attrs = (REPO / ".gitattributes").read_text(encoding="utf-8")
    assert "*.stl filter=lfs" in attrs and "*.sh text eol=lf" in attrs

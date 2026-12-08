"""Importer pinch separation and the coincident-pair pass: U13.5 re-import identity, U13.5-3 pinch pairs, U13.5-4 STL weld, U13.7 (T148 C2) pair_pass parameter. Merged from four files (U20.4 S2-4)."""
import hashlib
import inspect
import json
from pathlib import Path

import numpy as np
import pytest
import trimesh
from scipy.spatial import cKDTree

from hangar.importers import dbf as D, dbf_geometry as geo

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE = REPO_ROOT / "tests/fixtures/dbf-xmount-comp.json"


def _comp():
    with open(REPO_ROOT / "tests/fixtures/dbf-xmount-comp.json") as fh:
        return json.load(fh)


def _split_cube():
    """A closed cube whose faces own their vertices (24 vertices, 8 coincident groups): reloads closed once welded."""
    c = trimesh.creation.box((1, 1, 1))
    tri = c.vertices[c.faces]
    return tri.reshape(-1, 3).astype(float), np.arange(len(c.faces) * 3).reshape(-1, 3)


def _two_cubes():
    a = trimesh.creation.box(extents=(1, 1, 1))
    a.apply_translation((0.5, 0.5, 0.5))
    b = trimesh.creation.box(extents=(1, 1, 1))
    b.apply_translation((1.5, 1.5, 0.5))
    m = trimesh.util.concatenate([a, b])
    return trimesh.Trimesh(m.vertices, m.faces, process=False)


def test_xmount_fixture_rebuilds_closed():
    mesh, info = geo.part_mesh(_comp())
    assert geo._closed(mesh)
    assert info["bodies"] == 7
    assert mesh.volume == pytest.approx(1657.559, rel=1e-4)


def test_union_has_no_coincident_vertices():
    comp = _comp()
    placed = [geo._place(geo.body_mesh(b), comp["matrix"]) for b in comp["bodies"]]
    u = geo._boolean("union", placed)
    assert cKDTree(u.vertices).query_pairs(1e-6) == set()


def test_separate_pinches_is_identity_without_pairs():
    cube = trimesh.creation.box((1, 1, 1))
    v, f = cube.vertices, cube.faces
    assert np.array_equal(geo._separate_pinches(v, f), v)


def test_separate_pinches_moves_one_vertex_per_coincident_pair():
    a = trimesh.creation.box((1, 1, 1))
    a.apply_translation((0.5, 0.5, 0.5))
    b = trimesh.creation.box((1, 1, 1))
    b.apply_translation((1.5, 1.5, 0.5))
    m = trimesh.util.concatenate([a, b])
    m = trimesh.Trimesh(m.vertices, m.faces, process=False)
    out = geo._separate_pinches(m.vertices, m.faces)
    assert cKDTree(out).query_pairs(1e-6) == set()
    assert np.linalg.norm(out - m.vertices, axis=1).max() <= 2 * geo.PINCH_MM + 1e-12


def test_two_cubes_touching_on_an_edge_reload_watertight(tmp_path):
    m = _two_cubes()
    assert m.is_watertight and m.is_volume
    D._write_stl(m, tmp_path / "x.stl")
    r = trimesh.load(tmp_path / "x.stl", force="mesh")
    assert r.is_watertight and r.is_volume
    assert r.volume == pytest.approx(2.0, abs=1e-3)
    assert len(r.faces) == len(m.faces)


def test_no_vertex_pair_is_left_coincident():
    c = D._canonical(_two_cubes())
    assert len(cKDTree(c.vertices).query_pairs(1e-6)) == 0
    assert abs(c.volume - 2.0) < 1e-3


def test_mesh_without_pairs_is_unchanged(tmp_path):
    box = trimesh.creation.box(extents=(1, 1, 1))
    c = D._canonical(box)
    corners = np.array([[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)])
    assert np.array_equal(c.vertices[np.lexsort(c.vertices.T[::-1])], corners[np.lexsort(corners.T[::-1])])
    D._write_stl(box, tmp_path / "b.stl")
    assert (tmp_path / "b.stl").stat().st_size == 84 + 50 * 12


def test_fixture_needs_and_gets_the_pair_pass(monkeypatch):
    seen = []
    real = geo._part_mesh

    def spy(comp, pair_pass=True):
        seen.append(pair_pass)
        return real(comp, pair_pass)

    monkeypatch.setattr(geo, "_part_mesh", spy)
    comp = json.load(open(FIXTURE))
    mesh, _ = geo.part_mesh(comp)  # first attempt (no pair pass) fails, the retry succeeds
    assert seen == [False, True]
    assert geo._closed(mesh)


def test_canonical_leaves_clean_roundtrip_untouched():
    v, f = _split_cube()
    m = D._canonical(trimesh.Trimesh(v, f, process=False))
    assert len(np.unique(m.vertices, axis=0)) == 8  # still coincident groups, not separated


def test_canonical_still_separates_failing_roundtrip():
    a = trimesh.creation.box((1, 1, 1)); a.apply_translation((0.5, 0.5, 0.5))
    b = trimesh.creation.box((1, 1, 1)); b.apply_translation((1.5, 1.5, 0.5))
    m = trimesh.util.concatenate([a, b])
    m = D._canonical(trimesh.Trimesh(m.vertices, m.faces, process=False))
    assert len(np.unique(m.vertices, axis=0)) == len(m.vertices)


def test_flag_is_gone():
    assert not hasattr(geo, "_PAIR_PASS")


def test_signatures():
    for fn in (geo._separate_pinches, geo._from_manifold, geo._boolean, geo._part_mesh):
        p = inspect.signature(fn).parameters.get("pair_pass")
        assert p is not None, fn.__name__
        assert p.default is True, fn.__name__


def test_pair_pass_false_skips_the_second_pass():
    v, f = _split_cube()
    off = geo._separate_pinches(v, f, pair_pass=False)
    on = geo._separate_pinches(v, f, pair_pass=True)
    assert off.shape == v.shape and on.shape == v.shape

    # two coincident vertices at the origin whose faces pull in opposite directions (zero move direction), so the
    # first pass leaves them coincident and only the second pass separates them
    pts = np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0),
                    (0, 0, 0), (10, 0, 0), (0, 10, 0), (-10, 0, 0), (0, -10, 0)], dtype=float)
    fac = np.array([(0, 1, 2), (0, 3, 4), (5, 6, 7), (5, 8, 9)])
    off = geo._separate_pinches(pts, fac, pair_pass=False)
    on = geo._separate_pinches(pts, fac, pair_pass=True)
    assert len(np.unique(np.round(off / 1e-6), axis=0)) < len(off)
    assert len(np.unique(np.round(on / 1e-6), axis=0)) == len(on)
    assert not np.array_equal(off, on)


def test_part_mesh_byte_identical_to_main():
    comp = json.load(open(FIXTURE))
    mesh, _ = geo.part_mesh(comp)
    assert len(mesh.vertices) == 1253 and len(mesh.faces) == 2654
    digest = hashlib.sha256(mesh.vertices.tobytes() + mesh.faces.tobytes()).hexdigest()
    assert digest == "5a128d9ce354c02db9169612a0d3edd00b02f41230474d4dab58f40ea1049a05"


def test_first_attempt_never_runs_the_pair_pass_for_any_body(monkeypatch):
    # the old module flag was off for the whole first attempt, bodies included (prism/revolve/loft call the pass too)
    seen = []
    real = geo._separate_pinches

    def spy(vertices, faces, pair_pass=True):
        seen.append(pair_pass)
        return real(vertices, faces, pair_pass)

    monkeypatch.setattr(geo, "_separate_pinches", spy)
    comp = json.load(open(FIXTURE))
    try:
        geo._part_mesh(comp, pair_pass=False)
    except geo.GeometryError:
        pass
    assert seen and not any(seen)

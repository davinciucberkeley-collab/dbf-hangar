"""ES3054HV library mesh: shaft on the 28.4 x 13 face (estimate, T167)."""
from pathlib import Path

import numpy as np
import trimesh
import yaml

PART = Path(__file__).resolve().parents[1] / "knowledge" / "parts" / "emax-es3054hv-servo"
STUB_H = 3.92


def _load():
    mesh = trimesh.load(PART / "mesh.stl", force="mesh")
    spec = yaml.safe_load((PART / "part.yaml").read_text(encoding="utf-8"))
    return mesh, spec


def test_servo_body_is_28_4_x_13_x_26_7():
    mesh, spec = _load()
    top = spec["frames"]["mount_face"]["point"][2]
    body = mesh.vertices[mesh.vertices[:, 2] <= top + 1e-6]
    ext = body.max(axis=0) - body.min(axis=0)
    assert np.allclose(ext, (28.4, 13.0, 26.7), atol=0.01), ext


def test_shaft_exits_small_face():
    mesh, spec = _load()
    out = spec["frames"]["output"]
    assert out["axis"] == [0, 0, 1]
    top = spec["frames"]["mount_face"]["point"][2]
    stub = mesh.vertices[mesh.vertices[:, 2] > top + 1e-6]
    ext = stub.max(axis=0) - stub.min(axis=0)
    ext[2] = stub[:, 2].max() - top  # stub vertices above the box top are its top face only
    assert np.allclose(ext, (4.0, 4.0, STUB_H), atol=0.01), ext
    centre = (stub.max(axis=0) + stub.min(axis=0)) / 2
    assert np.allclose(centre[:2], out["point"][:2], atol=0.01)


def test_mesh_is_watertight_and_centred():
    mesh, _ = _load()
    assert mesh.is_watertight
    centre = mesh.bounds.mean(axis=0)
    assert np.allclose(centre, 0, atol=0.01), centre
    expected = 28.4 * 13.0 * 26.7 + 4.0 * 4.0 * STUB_H
    assert abs(mesh.volume - expected) / expected < 0.01


def test_part_yaml_matches_mesh():
    mesh, spec = _load()
    ext = [round(float(e), 1) for e in mesh.extents]
    assert np.allclose(spec["dimensions_mm"], ext, atol=0.05)  # yaml keeps 30.62 for z
    top = float(mesh.bounds[1][2])
    assert abs(spec["frames"]["output"]["point"][2] - top) < 0.01
    assert abs(spec["frames"]["mount_face"]["point"][2] - (top - STUB_H)) < 0.01

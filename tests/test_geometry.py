"""Geometry and integration tests.  Run:  python tests/test_geometry.py"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lumen.geometry import box, hit_scene, plane, poly, rect, sphere
from lumen.render import camera_rays, render, trace
from lumen.scene import compile_scene


def _rays(o, d):
    return (np.asarray(o, np.float32).reshape(-1, 3),
            np.asarray(d, np.float32).reshape(-1, 3))


def test_sphere_hit_and_miss():
    o, d = _rays([[0, 0, -3], [0, 0, -3]], [[0, 0, 1], [0, 5, 1]])
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    t, n = sphere(o, d, np.array([0, 0, 0], np.float32), 1.0)
    assert abs(t[0] - 2.0) < 1e-4
    assert np.isinf(t[1])
    # 法线朝向射线
    assert np.dot(n[0], d[0]) < 0


def test_sphere_inside():
    o, d = _rays([[0, 0, 0]], [[0, 0, 1]])
    t, n = sphere(o, d, np.zeros(3, np.float32), 1.0)
    assert abs(t[0] - 1.0) < 1e-4


def test_plane_bounds():
    p = np.array([0, 0, 0], np.float32)
    n = np.array([0, 1, 0], np.float32)
    o, d = _rays([[0, 2, 0], [9, 2, 0]], [[0, -1, 0], [0, -1, 0]])
    t, _ = plane(o, d, p, n, (np.array([-1, -1, -1], np.float32),
                              np.array([1, 1, 1], np.float32)))
    assert abs(t[0] - 2.0) < 1e-4
    assert np.isinf(t[1])          # 出界


def test_box_entry_face():
    lo = np.array([-1, -1, -1], np.float32)
    hi = np.array([1, 1, 1], np.float32)
    o, d = _rays([[0, 0, -5]], [[0, 0, 1]])
    t, n = box(o, d, lo, hi)
    assert abs(t[0] - 4.0) < 1e-4
    assert n[0][2] < 0             # 从 -z 侧进入


def test_rect_clip():
    c = np.array([0, 1, 0], np.float32)
    o, d = _rays([[0, 3, 0], [5, 3, 0]], [[0, -1, 0], [0, -1, 0]])
    t, _ = rect(o, d, c, 1, 0.5, 0.5)
    assert abs(t[0] - 2.0) < 1e-4
    assert np.isinf(t[1])


def test_hit_scene_picks_closest():
    scene = {
        "materials": {"m": {"type": "diffuse", "albedo": [0.5, 0.5, 0.5]}},
        "primitives": [
            {"type": "sphere", "c": [0, 0, 0], "r": 1.0, "mat": "m"},
            {"type": "sphere", "c": [0, 0, 3], "r": 1.0, "mat": "m"},
        ],
    }
    packed = compile_scene(scene)
    o, d = _rays([[0, 0, -5]], [[0, 0, 1]])
    t, n, pid = hit_scene(o, d, packed["prims"])
    assert pid[0] == 0 and abs(t[0] - 4.0) < 1e-3


def test_camera_rays_are_normalised():
    cam = {"from": np.array([0, 0, 5], np.float32), "at": np.zeros(3, np.float32),
           "up": np.array([0, 1, 0], np.float32), "vfov": 40.0,
           "aperture": 0.0, "focus": 5.0}
    rng = np.random.default_rng(0)
    o, d = camera_rays(cam, 32, 24, 0, 0, 8, 8, rng)
    assert d.shape == (64, 3)
    assert np.allclose(np.linalg.norm(d, axis=1), 1.0, atol=1e-5)
    # 画面中心的光线大致朝 -z
    center = d.reshape(8, 8, 3)[4, 4]
    assert center[2] < -0.9


def test_trace_is_finite():
    scene = {
        "materials": {"m": {"type": "diffuse", "albedo": [0.5, 0.5, 0.5]},
                      "l": {"type": "emit", "emission": [5, 5, 5]}},
        "sky": {"zenith": [0.1, 0.1, 0.2], "horizon": [0.3, 0.3, 0.4]},
        "primitives": [
            {"type": "sphere", "c": [0, 0, 0], "r": 1.0, "mat": "m"},
            {"type": "sphere", "c": [0, 3, 0], "r": 0.3, "mat": "l"},
        ],
        "camera": {"from": [0, 0, 4], "at": [0, 0, 0]},
    }
    packed = compile_scene(scene)
    rng = np.random.default_rng(1)
    o, d = _rays([[0, 0, 4], [0, 4, 0]], [[0, 0, -1], [0, -1, 0]])
    rad = trace(o, d, packed, rng)
    assert rad.shape == (2, 3)
    assert np.all(np.isfinite(rad))
    assert np.all(rad >= 0)


def test_render_small_is_finite():
    scene = {
        "materials": {"m": {"type": "diffuse", "albedo": [0.7, 0.7, 0.7]}},
        "sky": {"zenith": [0.2, 0.4, 0.8], "horizon": [0.9, 0.9, 1.0]},
        "primitives": [{"type": "sphere", "c": [0, 0, 0], "r": 1.0, "mat": "m"}],
        "camera": {"from": [0, 0, 4], "at": [0, 0, 0], "vfov": 40},
    }
    img = render(scene, 16, 12, spp=2, workers=1, tile=8)
    assert img.shape == (12, 16, 3)
    assert np.all(np.isfinite(img))
    assert img.max() > 0


def test_poly_box_matches_box():
    """凸多面体的盒子定义应当和内置 box 求交结果一致。"""
    from scenes.solids import box as box_planes

    planes = np.asarray(box_planes((1.0, 1.0, 1.0)), dtype=np.float32)
    o, d = _rays([[0, 0, -5], [0.5, 0.5, -5], [3, 0, -5]],
                 [[0, 0, 1], [0, 0, 1], [0, 0, 1]])
    t_box, _ = box(o, d, np.array([-1, -1, -1], np.float32), np.array([1, 1, 1], np.float32))
    t_poly, n = poly(o, d, planes)
    assert np.allclose(np.where(np.isfinite(t_box), t_box, 0),
                       np.where(np.isfinite(t_poly), t_poly, 0), atol=1e-4)
    assert np.isinf(t_poly[2])          # 第三条射线打空
    assert abs(np.dot(n[0], d[0])) > 0.99


def test_poly_ray_starts_inside():
    from scenes.solids import octahedron

    planes = np.asarray(octahedron(1.0), dtype=np.float32)
    o, d = _rays([[0, 0, 0]], [[0, 0, 1]])
    t, n = poly(o, d, planes)
    assert abs(t[0] - 1.0) < 1e-3       # 从内部射出，取出口


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  PASS  {name}")
            except AssertionError as exc:
                failed += 1
                print(f"  FAIL  {name}: {exc}")
            except Exception as exc:                     # noqa: BLE001
                failed += 1
                print(f"  ERROR {name}: {type(exc).__name__}: {exc}")
    print("\nall good" if not failed else f"\n{failed} failed")
    sys.exit(1 if failed else 0)

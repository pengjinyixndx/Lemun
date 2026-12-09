"""Scene description, compilation and the sky model.

A scene is plain data (dicts and lists) so it can be pickled and sent to
worker processes.  ``compile_scene`` turns it into numpy arrays once.
"""
from __future__ import annotations

import numpy as np

from .mathutil import normalize

KIND_DIFFUSE, KIND_METAL, KIND_GLASS, KIND_EMIT, KIND_CHECKER, KIND_PLASTIC = range(6)

_KIND_BY_NAME = {
    "diffuse": KIND_DIFFUSE,
    "metal": KIND_METAL,
    "glass": KIND_GLASS,
    "emit": KIND_EMIT,
    "checker": KIND_CHECKER,
    "plastic": KIND_PLASTIC,
}


def _v3(value) -> np.ndarray:
    return np.asarray(value, dtype=np.float32).reshape(3)


def compile_scene(scene: dict) -> dict:
    """Validate a scene dict and pre-convert everything into arrays."""
    materials = scene.get("materials", {})
    names = list(materials.keys())
    index = {name: i for i, name in enumerate(names)}
    count = len(names)

    kind = np.zeros(count, dtype=np.int8)
    albedo = np.zeros((count, 3), dtype=np.float32)
    albedo_b = np.zeros((count, 3), dtype=np.float32)
    fuzz = np.zeros(count, dtype=np.float32)
    ior = np.full(count, 1.5, dtype=np.float32)
    emit = np.zeros((count, 3), dtype=np.float32)
    scale = np.ones(count, dtype=np.float32)
    f0 = np.full(count, 0.04, dtype=np.float32)

    for name, mat in materials.items():
        i = index[name]
        kind[i] = _KIND_BY_NAME[mat["type"]]
        if mat["type"] == "diffuse":
            albedo[i] = _v3(mat.get("albedo", (0.8, 0.8, 0.8)))
        elif mat["type"] == "metal":
            albedo[i] = _v3(mat.get("albedo", (0.9, 0.9, 0.9)))
            fuzz[i] = float(mat.get("fuzz", 0.0))
        elif mat["type"] == "glass":
            albedo[i] = _v3(mat.get("tint", (1.0, 1.0, 1.0)))
            ior[i] = float(mat.get("ior", 1.5))
        elif mat["type"] == "emit":
            emit[i] = _v3(mat.get("emission", (10, 10, 10)))
        elif mat["type"] == "plastic":
            albedo[i] = _v3(mat.get("albedo", (0.8, 0.8, 0.8)))
            f0[i] = float(mat.get("f0", 0.04))
        elif mat["type"] == "checker":
            albedo[i] = _v3(mat.get("a", (0.9, 0.9, 0.9)))
            albedo_b[i] = _v3(mat.get("b", (0.1, 0.1, 0.1)))
            scale[i] = float(mat.get("scale", 1.0))
        else:
            raise ValueError(f"unknown material type {mat['type']!r}")

    prims = []
    for p in scene["primitives"]:
        t = p["type"]
        mat = index[p["mat"]]
        if t == "sphere":
            prims.append(("sphere", (_v3(p["c"]), np.float32(p["r"])), mat))
        elif t == "plane":
            bounds = p.get("bounds")
            b = None if bounds is None else (_v3(bounds[0]), _v3(bounds[1]))
            prims.append(("plane", (_v3(p["p"]), normalize(_v3(p["n"])), b), mat))
        elif t == "box":
            prims.append(("box", (_v3(p["lo"]), _v3(p["hi"])), mat))
        elif t == "poly":
            planes = np.asarray(p["planes"], dtype=np.float32).reshape(-1, 4)
            prims.append(("poly", (planes,), mat))
        elif t == "rect":
            prims.append(("rect", (_v3(p["c"]), int(p["axis"]),
                                   np.float32(p["hu"]), np.float32(p["hv"])), mat))
        else:
            raise ValueError(f"unknown primitive type {t!r}")

    # ---- 直接光采样用的矩形光源
    centers, us, vs, normals, areas, emits = [], [], [], [], [], []
    nee_light = np.zeros(len(prims), dtype=bool)
    for i, (pk, params, mat) in enumerate(prims):
        if pk != "rect" or kind[mat] != KIND_EMIT:
            continue
        center, axis, hu, hv = params
        e_u = np.zeros(3, np.float32)
        e_v = np.zeros(3, np.float32)
        e_n = np.zeros(3, np.float32)
        e_u[(axis + 1) % 3] = 1.0
        e_v[(axis + 2) % 3] = 1.0
        e_n[axis] = 1.0
        centers.append(center)
        us.append(e_u * hu)
        vs.append(e_v * hv)
        normals.append(e_n)
        areas.append(4.0 * hu * hv)
        emits.append(emit[mat])
        nee_light[i] = True

    lights = {
        "count": len(centers),
        "center": np.asarray(centers, np.float32).reshape(-1, 3),
        "u": np.asarray(us, np.float32).reshape(-1, 3),
        "v": np.asarray(vs, np.float32).reshape(-1, 3),
        "normal": np.asarray(normals, np.float32).reshape(-1, 3),
        "area": np.asarray(areas, np.float32).reshape(-1),
        "emit": np.asarray(emits, np.float32).reshape(-1, 3),
    }

    cam = scene.get("camera", {})
    camera = {
        "from": _v3(cam.get("from", (0, 1, 4))),
        "at": _v3(cam.get("at", (0, 0, 0))),
        "up": normalize(_v3(cam.get("up", (0, 1, 0)))),
        "vfov": float(cam.get("vfov", 40.0)),
        "aperture": float(cam.get("aperture", 0.0)),
        "focus": float(cam.get("focus", 1.0)),
    }

    sky = scene.get("sky", {})
    sky_c = {
        "horizon": _v3(sky.get("horizon", (0.9, 0.95, 1.0))),
        "zenith": _v3(sky.get("zenith", (0.25, 0.45, 0.9))),
        "ground": _v3(sky.get("ground", (0.08, 0.07, 0.06))),
        "sun_dir": normalize(_v3(sky.get("sun_dir", (0.4, 0.8, 0.3)))),
        "sun_color": _v3(sky.get("sun_color", (1.0, 0.92, 0.8))),
        "sun_power": float(sky.get("sun_power", 300.0)),
        "sun_gain": float(sky.get("sun_gain", 0.0)),
    }

    return {
        "prims": prims,
        "mat_of_prim": np.asarray([p[2] for p in prims], dtype=np.int32),
        "nee_light": nee_light,
        "lights": lights,
        "mats": {
            "kind": kind, "albedo": albedo, "albedo_b": albedo_b,
            "fuzz": fuzz, "ior": ior, "emit": emit, "scale": scale, "f0": f0,
        },
        "camera": camera,
        "sky": sky_c,
        "max_depth": int(scene.get("max_depth", 8)),
        "background": _v3(scene.get("background", (0.0, 0.0, 0.0))),
        "exposure": float(scene.get("exposure", 1.0)),
        "firefly_clamp": float(scene.get("firefly_clamp", 0.0)),
        "use_nee": bool(scene.get("nee", True)),
    }


def sky_color(d: np.ndarray, sky: dict) -> np.ndarray:
    """Gradient sky plus an optional sun glow."""
    up = d[:, 1:2]
    t = np.clip(up, 0.0, 1.0) ** 0.55
    col = sky["horizon"] * (1.0 - t) + sky["zenith"] * t
    down = np.clip(-up, 0.0, 1.0) ** 0.7
    col = col * (1.0 - down) + sky["ground"] * down
    if sky["sun_gain"] > 0.0:
        cosang = np.clip(d @ sky["sun_dir"], 0.0, 1.0)
        glow = cosang ** sky["sun_power"]
        col = col + sky["sun_color"] * (glow * sky["sun_gain"])[:, None]
    return col.astype(np.float32)

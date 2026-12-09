"""Path tracer: camera, sampling loop, and multiprocess tile rendering.

The integrator uses next-event estimation (direct light sampling) for
diffuse bounces, which removes most of the noise you would otherwise get
from trying to randomly hit a small light source.
"""
from __future__ import annotations

import math
import multiprocessing as mp
import time
from typing import Callable

import numpy as np

from .geometry import hit_scene
from .mathutil import (
    EPS, cosine_hemisphere, fresnel_schlick, normalize, reflect, refract,
    uniform_sphere,
)
from .scene import (
    KIND_CHECKER, KIND_DIFFUSE, KIND_EMIT, KIND_GLASS, KIND_METAL,
    KIND_PLASTIC, sky_color,
)


def camera_rays(cam: dict, width: int, height: int, x0: int, y0: int,
                w: int, h: int, rng: np.random.Generator):
    """Primary rays for a w×h block of pixels, with jitter and depth of field."""
    origin = cam["from"]
    w_dir = normalize(origin - cam["at"])
    u_dir = normalize(np.cross(cam["up"], w_dir))
    v_dir = np.cross(w_dir, u_dir)

    tan_half = math.tan(math.radians(cam["vfov"]) * 0.5)
    aspect = width / height

    xs = np.arange(x0, x0 + w, dtype=np.float32) + rng.random(w, dtype=np.float32)
    ys = np.arange(y0, y0 + h, dtype=np.float32) + rng.random(h, dtype=np.float32)
    sx = (2.0 * xs / width - 1.0) * tan_half * aspect
    sy = (1.0 - 2.0 * ys / height) * tan_half
    dirs = (
        u_dir[None, None, :] * sx[None, :, None]
        + v_dir[None, None, :] * sy[:, None, None]
        - w_dir[None, None, :]
    ).reshape(-1, 3)
    dirs = normalize(dirs)
    origins = np.broadcast_to(origin, dirs.shape).copy()

    if cam["aperture"] > 0.0:
        focus = cam["from"] + dirs * cam["focus"]
        r = cam["aperture"] * np.sqrt(rng.random(dirs.shape[0], dtype=np.float32))
        phi = 2.0 * math.pi * rng.random(dirs.shape[0], dtype=np.float32)
        off = (r * np.cos(phi))[:, None] * u_dir + (r * np.sin(phi))[:, None] * v_dir
        origins = origins + off
        dirs = normalize(focus - origins)
    return origins.astype(np.float32), dirs.astype(np.float32)


def _sample_lights(pts, normals, albedo, throughput, packed, rng, out, targets):
    """Direct lighting: pick a light, sample a point, shadow-test, add.

    ``targets`` maps the local indices of ``pts`` back to rays in ``out``.
    """
    lights = packed["lights"]
    count = lights["count"]
    k = pts.shape[0]
    pick = rng.integers(0, count, k)
    u = rng.random((k, 2), dtype=np.float32) * 2.0 - 1.0
    target = (lights["center"][pick]
              + lights["u"][pick] * u[:, 0:1]
              + lights["v"][pick] * u[:, 1:2])
    to_light = target - pts
    dist2 = np.einsum("ni,ni->n", to_light, to_light)
    dist = np.sqrt(np.maximum(dist2, 1e-12))
    w = to_light / dist[:, None]

    cos_s = np.einsum("ni,ni->n", normals, w)
    cos_l = np.abs(np.einsum("ni,ni->n", lights["normal"][pick], w))
    valid = (cos_s > 1e-4) & (cos_l > 1e-4)

    vi = np.nonzero(valid)[0]
    if vi.size == 0:
        return
    origin = pts[vi] + normals[vi] * (EPS * 4.0)
    t, _, _ = hit_scene(origin, w[vi], packed["prims"])
    visible = t >= dist[vi] - 1e-3

    idx = vi[visible]
    if idx.size == 0:
        return
    emit = lights["emit"][pick[idx]]
    area = lights["area"][pick[idx]][:, None]
    contrib = (
        throughput[idx]
        * albedo[idx]
        * (1.0 / math.pi)
        * emit
        * (cos_s[idx] * cos_l[idx] / dist2[idx])[:, None]
        * area
        * float(count)
    )
    out[targets[idx]] += contrib


def trace(o: np.ndarray, d: np.ndarray, packed: dict, rng: np.random.Generator) -> np.ndarray:
    """Trace a batch of rays through the scene (iterative, masked)."""
    prims = packed["prims"]
    mats = packed["mats"]
    sky = packed["sky"]
    max_depth = packed["max_depth"]
    mat_of_prim = packed["mat_of_prim"]
    nee_light = packed["nee_light"]
    has_lights = packed["lights"]["count"] > 0 and packed.get("use_nee", True)

    n = o.shape[0]
    radiance = np.zeros((n, 3), dtype=np.float32)
    throughput = np.ones((n, 3), dtype=np.float32)
    active = np.ones(n, dtype=bool)
    specular = np.ones(n, dtype=bool)      # 相机路径的第一次碰撞算“镜面”
    o = o.copy()
    d = d.copy()

    for depth in range(max_depth):
        idx = np.nonzero(active)[0]
        if idx.size == 0:
            break
        if depth >= 3:
            q = np.clip(throughput[idx].max(axis=1), 0.05, 0.95)
            keep = rng.random(idx.size) < q
            dead = idx[~keep]
            if dead.size:
                active[dead] = False
            idx = idx[keep]
            if idx.size == 0:
                break
            throughput[idx] /= q[keep][:, None]

        t, nrm, pid = hit_scene(o[idx], d[idx], prims)

        miss = pid < 0
        if np.any(miss):
            mi = idx[miss]
            radiance[mi] += throughput[mi] * sky_color(d[mi], sky)
            active[mi] = False

        hi = idx[~miss]
        if hi.size == 0:
            break
        th = t[~miss]
        nh = nrm[~miss]
        ph = pid[~miss]
        p = o[hi] + th[:, None] * d[hi]
        nd = np.einsum("ni,ni->n", d[hi], nh)
        face = np.where(nd[:, None] > 0.0, -nh, nh)
        mat_id = mat_of_prim[ph]
        kind = mats["kind"][mat_id]

        # ---- 光源：直接看到（或镜面反射看到）才算发光
        em = kind == KIND_EMIT
        if np.any(em):
            sel = hi[em]
            ph_em = ph[em]
            if has_lights:
                add = specular[sel] | (~nee_light[ph_em])
            else:
                add = np.ones(sel.size, dtype=bool)   # 没开 NEE 时直接看到就算
            sel = sel[add]
            if sel.size:
                radiance[sel] += throughput[sel] * mats["emit"][mat_of_prim[ph[em]][add]]
                active[sel] = False

        # ---- 漫反射 / 棋盘格
        dif = (kind == KIND_DIFFUSE) | (kind == KIND_CHECKER)
        if np.any(dif):
            sel = hi[dif]
            m_dif = mat_id[dif]
            alb = mats["albedo"][m_dif].copy()
            chk = kind[dif] == KIND_CHECKER
            if np.any(chk):
                sc = mats["scale"][m_dif][chk]
                pts = p[dif][chk]
                cell = np.floor(pts[:, 0] * sc) + np.floor(pts[:, 2] * sc)
                odd = np.mod(cell, 2.0) >= 1.0
                alb[chk] = np.where(odd[:, None], mats["albedo_b"][m_dif][chk], alb[chk])

            if has_lights:
                _sample_lights(p[dif], face[dif], alb, throughput[sel], packed, rng,
                               radiance, sel)

            throughput[sel] *= alb
            o[sel] = p[dif] + face[dif] * EPS
            d[sel] = cosine_hemisphere(face[dif], rng)
            specular[sel] = False

        # ---- 金属
        met = kind == KIND_METAL
        if np.any(met):
            sel = hi[met]
            m_met = mat_id[met]
            fz = mats["fuzz"][m_met][:, None]
            rdir = normalize(reflect(d[hi][met], face[met])
                             + fz * uniform_sphere(rng, int(met.sum())))
            ok = np.einsum("ni,ni->n", rdir, face[met]) > 0.0
            if np.any(ok):
                throughput[sel[ok]] *= mats["albedo"][m_met][ok]
                o[sel[ok]] = p[met][ok] + face[met][ok] * EPS
                d[sel[ok]] = rdir[ok]
                specular[sel[ok]] = True
            if np.any(~ok):
                active[sel[~ok]] = False

        # ---- 玻璃
        gla = kind == KIND_GLASS
        if np.any(gla):
            sel = hi[gla]
            m_gla = mat_id[gla]
            dg = d[hi][gla]
            n_face = face[gla]
            ior = mats["ior"][m_gla]
            cos_i = np.clip(-np.einsum("ni,ni->n", dg, n_face), 0.0, 1.0)
            entering = np.einsum("ni,ni->n", dg, nh[gla]) < 0.0
            eta = np.where(entering, 1.0 / ior, ior)
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            tir = sin2_t > 1.0
            fres = fresnel_schlick(cos_i, 1.0, ior)
            do_reflect = (rng.random(sel.size) < fres) | tir
            rdir = reflect(dg, n_face)
            tdir = normalize(refract(dg, n_face, eta))
            ndir = np.where(do_reflect[:, None], rdir, tdir)
            throughput[sel] *= mats["albedo"][m_gla]
            o[sel] = p[gla] + ndir * EPS
            d[sel] = ndir
            specular[sel] = True

        # ---- 塑料：菲涅尔决定这一次走镜面还是漫反射
        pla = kind == KIND_PLASTIC
        if np.any(pla):
            sel = hi[pla]
            m_pla = mat_id[pla]
            dp = d[hi][pla]
            n_face = face[pla]
            cos_i = np.clip(-np.einsum("ni,ni->n", dp, n_face), 0.0, 1.0)
            f0 = mats["f0"][m_pla]
            fres = f0 + (1.0 - f0) * (1.0 - cos_i) ** 5
            is_spec = rng.random(sel.size) < fres
            rdir = reflect(dp, n_face)
            ddir = cosine_hemisphere(n_face, rng)
            ndir = np.where(is_spec[:, None], rdir, ddir)
            alb = mats["albedo"][m_pla]
            throughput[sel] *= np.where(is_spec[:, None], np.float32(1.0), alb)
            o[sel] = p[pla] + ndir * EPS
            d[sel] = ndir
            specular[sel] = is_spec

    return radiance


# ------------------------------------------------------------------ 分块渲染
_CTX: dict = {}


def _init_worker(packed, width, height, spp, seed):
    _CTX.update(packed=packed, width=width, height=height, spp=spp, seed=seed)


def _render_tile(tile):
    x0, y0, w, h = tile
    ctx = _CTX
    rng = np.random.default_rng(ctx["seed"] + x0 * 7919 + y0 * 104729)
    acc = np.zeros((h, w, 3), dtype=np.float32)
    for _ in range(ctx["spp"]):
        o, d = camera_rays(ctx["packed"]["camera"], ctx["width"], ctx["height"],
                           x0, y0, w, h, rng)
        sample = trace(o, d, ctx["packed"], rng).reshape(h, w, 3)
        clamp = ctx["packed"].get("firefly_clamp", 0.0)
        if clamp > 0.0:
            sample = np.minimum(sample, clamp)
        acc += sample
    acc /= float(ctx["spp"])
    return tile, acc


def make_tiles(width, height, size):
    return [(x, y, min(size, width - x), min(size, height - y))
            for y in range(0, height, size)
            for x in range(0, width, size)]


def render(scene, width, height, spp=64, workers=None, seed=1, tile=64, progress=None):
    """Render a scene.  Returns an (H, W, 3) float image in linear space."""
    from .scene import compile_scene

    packed = compile_scene(scene)
    tiles = make_tiles(width, height, tile)
    image = np.zeros((height, width, 3), dtype=np.float32)
    workers = workers or mp.cpu_count()
    started = time.perf_counter()

    if workers <= 1:
        _init_worker(packed, width, height, spp, seed)
        for done, t in enumerate(tiles, 1):
            (x0, y0, w, h), acc = _render_tile(t)
            image[y0:y0 + h, x0:x0 + w] = acc
            if progress:
                progress(done, len(tiles), time.perf_counter() - started)
    else:
        with mp.Pool(workers, initializer=_init_worker,
                     initargs=(packed, width, height, spp, seed)) as pool:
            done = 0
            for (x0, y0, w, h), acc in pool.imap_unordered(_render_tile, tiles):
                image[y0:y0 + h, x0:x0 + w] = acc
                done += 1
                if progress:
                    progress(done, len(tiles), time.perf_counter() - started)
    return image

# ------------------------------------------------------------------ 渐进式渲染
def _render_chunk(job):
    """Render one tile for a chunk of samples and return the raw sum."""
    tile, n, chunk = job
    x0, y0, w, h = tile
    ctx = _CTX
    rng = np.random.default_rng(ctx["seed"] + x0 * 7919 + y0 * 104729 + chunk * 15485863)
    acc = np.zeros((h, w, 3), dtype=np.float32)
    for _ in range(n):
        o, d = camera_rays(ctx["packed"]["camera"], ctx["width"], ctx["height"],
                           x0, y0, w, h, rng)
        acc += trace(o, d, ctx["packed"], rng).reshape(h, w, 3)
    return tile, acc, n


def render_progressive(scene, width, height, spp=64, workers=None, chunks=12,
                       seed=1, tile=64, on_frame=None):
    """Render in ``chunks`` passes, reporting the image after each pass.

    ``on_frame(samples_done, image)`` is called with a linear-space image
    averaged over the samples finished so far.
    """
    from .scene import compile_scene

    packed = compile_scene(scene)
    tiles = make_tiles(width, height, tile)
    workers = workers or mp.cpu_count()
    acc = np.zeros((height, width, 3), dtype=np.float32)
    done = 0
    base, rem = divmod(spp, chunks)

    with mp.Pool(workers, initializer=_init_worker,
                 initargs=(packed, width, height, 0, seed)) as pool:
        for c in range(chunks):
            n = base + (1 if c < rem else 0)
            if n <= 0:
                continue
            for (x0, y0, w, h), part, cnt in pool.imap_unordered(
                    _render_chunk, [(t, n, c) for t in tiles]):
                acc[y0:y0 + h, x0:x0 + w] += part
            done += n
            if on_frame is not None:
                on_frame(done, acc / float(done))
    return acc / float(max(done, 1))

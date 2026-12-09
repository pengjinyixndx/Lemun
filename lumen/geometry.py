"""Ray / primitive intersections, vectorised over a batch of rays.

Every routine takes ``o`` and ``d`` of shape ``(N, 3)`` and returns
``(t, normal)`` of shape ``(N,)`` and ``(N, 3)``.  Misses are reported as
``t = inf``.  Normals are always flipped to face the incoming ray.
"""
from __future__ import annotations

import numpy as np

from .mathutil import EPS, normalize

INF = np.float32(np.inf)


def sphere(o, d, center, radius):
    oc = o - center
    b = np.einsum("ni,ni->n", oc, d)
    c = np.einsum("ni,ni->n", oc, oc) - radius * radius
    disc = b * b - c
    hit = disc > 0.0
    sq = np.sqrt(np.where(hit, disc, 0.0))
    t0 = -b - sq
    t1 = -b + sq
    t = np.where(t0 > EPS, t0, t1)
    valid = hit & (t > EPS)
    t = np.where(valid, t, INF)
    p = o + np.where(valid, t, 0.0)[:, None] * d
    n = normalize(p - center)
    n = np.where((np.einsum("ni,ni->n", n, d) > 0.0)[:, None], -n, n)
    return t, n


def plane(o, d, point, normal, bounds=None):
    denom = d @ normal
    t = np.where(np.abs(denom) > 1e-8, ((point - o) @ normal) / np.where(denom == 0, 1, denom), INF)
    t = np.where(t > EPS, t, INF)
    p = o + np.where(np.isfinite(t), t, 0.0)[:, None] * d
    if bounds is not None:
        lo, hi = bounds
        inside = np.all((p >= lo) & (p <= hi), axis=1)
        t = np.where(inside, t, INF)
    n = np.broadcast_to(normal, d.shape).copy()
    n = np.where((np.einsum("ni,ni->n", n, d) > 0.0)[:, None], -n, n)
    return t, n


def box(o, d, lo, hi):
    """Axis-aligned box (slab method)."""
    inv = 1.0 / np.where(np.abs(d) < 1e-12, 1e-12, d)
    t_lo = (lo - o) * inv
    t_hi = (hi - o) * inv
    tmin = np.minimum(t_lo, t_hi)
    tmax = np.maximum(t_lo, t_hi)
    t0 = np.max(tmin, axis=1)
    t1 = np.min(tmax, axis=1)
    hit = (t1 > np.maximum(t0, EPS))
    t = np.where(t0 > EPS, t0, t1)
    valid = hit & (t > EPS)
    p = o + np.where(np.isfinite(t), t, 0.0)[:, None] * d
    # which slab did we enter through?
    axis = np.argmax(tmin, axis=1)
    n = np.zeros_like(d)
    rows = np.arange(d.shape[0])
    n[rows, axis] = -np.sign(d[rows, axis])
    t = np.where(valid, t, INF)
    return t, n


def rect(o, d, center, axis, half_u, half_v):
    """Axis-aligned rectangle: infinite plane clipped to a window."""
    n_vec = np.zeros(3, dtype=np.float32)
    n_vec[axis] = 1.0
    denom = d @ n_vec
    t = np.where(np.abs(denom) > 1e-8, ((center - o) @ n_vec) / np.where(denom == 0, 1, denom), INF)
    t = np.where(t > EPS, t, INF)
    p = o + np.where(np.isfinite(t), t, 0.0)[:, None] * d
    u = (axis + 1) % 3
    v = (axis + 2) % 3
    inside = (np.abs(p[:, u] - center[u]) <= half_u) & (np.abs(p[:, v] - center[v]) <= half_v)
    t = np.where(inside, t, INF)
    n = np.broadcast_to(n_vec, d.shape).copy()
    n = np.where((np.einsum("ni,ni->n", n, d) > 0.0)[:, None], -n, n)
    return t, n


def poly(o, d, planes):
    """Convex polyhedron = intersection of half-spaces ``n·x + d <= 0``.

    ``planes`` is a (K, 4) array.  Handles rays that start inside the solid.
    """
    normals = planes[:, :3]
    offsets = planes[:, 3]
    denom = d @ normals.T                    # (N, K)
    num = o @ normals.T + offsets            # (N, K)
    parallel = np.abs(denom) < 1e-9
    outside = np.any(parallel & (num > 0.0), axis=1)      # ray misses for sure

    with np.errstate(divide="ignore", invalid="ignore"):
        t = -num / denom

    enter = denom < 0.0
    t_enter = np.where(enter & ~parallel, t, -INF).max(axis=1)
    i_enter = np.where(enter & ~parallel, t, -INF).argmax(axis=1)
    t_exit = np.where((~enter) & ~parallel, t, INF).min(axis=1)
    i_exit = np.where((~enter) & ~parallel, t, INF).argmin(axis=1)

    hit = (~outside) & (t_exit > np.maximum(t_enter, EPS))
    from_in = t_enter <= EPS
    t_hit = np.where(from_in, t_exit, t_enter)
    valid = hit & (t_hit > EPS)

    idx = np.where(from_in, i_exit, i_enter)
    n = normals[idx]
    n = np.where((np.einsum("ni,ni->n", n, d) > 0.0)[:, None], -n, n)
    t = np.where(valid, t_hit, INF)
    return t, n


def intersect(o, d, prim):
    """Dispatch on the compiled primitive tuple ``(kind, params, mat)``."""
    kind, params = prim[0], prim[1]
    if kind == "sphere":
        return sphere(o, d, params[0], params[1])
    if kind == "plane":
        return plane(o, d, params[0], params[1], params[2])
    if kind == "box":
        return box(o, d, params[0], params[1])
    if kind == "rect":
        return rect(o, d, params[0], params[1], params[2], params[3])
    if kind == "poly":
        return poly(o, d, params[0])
    raise ValueError(f"unknown primitive {kind!r}")


def hit_scene(o, d, prims):
    """Closest hit over all primitives.  Returns (t, normal, prim_index)."""
    n_rays = d.shape[0]
    best_t = np.full(n_rays, INF, dtype=np.float32)
    best_n = np.zeros((n_rays, 3), dtype=np.float32)
    best_id = np.full(n_rays, -1, dtype=np.int32)
    for i, prim in enumerate(prims):
        t, n = intersect(o, d, prim)
        mask = t < best_t
        if not np.any(mask):
            continue
        best_t[mask] = t[mask]
        best_n[mask] = n[mask]
        best_id[mask] = i
    return best_t, best_n, best_id

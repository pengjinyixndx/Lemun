"""Small vector helpers built on numpy.

All vectors are stored as ``(N, 3)`` float32 arrays ("rays"), or plain
3-element sequences when they describe scene data.
"""
from __future__ import annotations

import numpy as np

EPS = 1e-4


def vec3(*args) -> np.ndarray:
    """Build a float32 3-vector from three numbers or one sequence."""
    if len(args) == 1:
        return np.asarray(args[0], dtype=np.float32)
    return np.asarray(args, dtype=np.float32)


def normalize(v: np.ndarray, axis: int = -1) -> np.ndarray:
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-12)


def dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("...i,...i->...", a, b)


def reflect(d: np.ndarray, n: np.ndarray) -> np.ndarray:
    return d - 2.0 * dot(d, n)[..., None] * n


def refract(d: np.ndarray, n: np.ndarray, eta):
    """Refraction direction.  ``eta`` may be a scalar or one value per ray."""
    eta = np.asarray(eta, dtype=np.float32)
    e = eta[:, None] if eta.ndim == 1 else eta
    cos_i = -dot(d, n)[..., None]
    sin2_t = e * e * (1.0 - cos_i * cos_i)
    cos_t = np.sqrt(np.maximum(1.0 - sin2_t, 0.0))
    return e * d + (e * cos_i - cos_t) * n


def fresnel_schlick(cos_theta: np.ndarray, n1: float, n2: float) -> np.ndarray:
    r0 = ((n1 - n2) / (n1 + n2)) ** 2
    return r0 + (1.0 - r0) * (1.0 - cos_theta) ** 5


def orthonormal_basis(n: np.ndarray):
    """Return two tangents perpendicular to ``n`` (n may be (N,3) or (3,))."""
    up = np.where(np.abs(n[..., 2:3]) < 0.9, vec3(0, 0, 1), vec3(0, 1, 0))
    t = normalize(np.cross(up, n))
    b = np.cross(n, t)
    return t, b


def cosine_hemisphere(n: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Cosine-weighted direction around ``n`` — (N,3) normals and directions."""
    u1 = rng.random(n.shape[0]).astype(np.float32)
    u2 = rng.random(n.shape[0]).astype(np.float32)
    r = np.sqrt(u1)[:, None]
    phi = (2.0 * np.pi * u2)[:, None]
    t, b = orthonormal_basis(n)
    return normalize(
        r * np.cos(phi) * t + r * np.sin(phi) * b + np.sqrt(1.0 - u1)[:, None] * n
    )


def uniform_sphere(rng: np.random.Generator, count: int) -> np.ndarray:
    z = rng.uniform(-1.0, 1.0, count).astype(np.float32)
    phi = rng.uniform(0.0, 2.0 * np.pi, count).astype(np.float32)
    r = np.sqrt(np.maximum(0.0, 1.0 - z * z))
    return np.stack([r * np.cos(phi), r * np.sin(phi), z], axis=1)

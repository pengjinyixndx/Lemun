"""Helpers for building convex polyhedra (the ``poly`` primitive).

A polyhedron is a list of planes ``[nx, ny, nz, d]``; the solid is the region
where every plane satisfies ``n·x + d <= 0``.
"""
from __future__ import annotations

import math


def _plane(n, d):
    return [float(n[0]), float(n[1]), float(n[2]), float(d)]


def translate(planes, offset):
    ox, oy, oz = offset
    return [[n[0], n[1], n[2], n[3] - (n[0] * ox + n[1] * oy + n[2] * oz)]
            for n in planes]


def rotate_y(planes, angle, center=(0.0, 0.0, 0.0)):
    """Rotate a solid by ``angle`` radians around the y axis through ``center``."""
    if abs(angle) < 1e-12:
        return planes
    c, s = math.cos(angle), math.sin(angle)
    cx, cy, cz = center
    out = []
    for nx, ny, nz, d in planes:
        rx = c * nx - s * nz          # n' = Rᵀ n
        rz = s * nx + c * nz
        d2 = d + (nx * cx + ny * cy + nz * cz) - (rx * cx + ny * cy + rz * cz)
        out.append([rx, ny, rz, d2])
    return out


def box(half, center=(0.0, 0.0, 0.0), rot=0.0):
    hx, hy, hz = half
    cx, cy, cz = center
    planes = [
        _plane((-1, 0, 0), cx - hx), _plane((1, 0, 0), -(cx + hx)),
        _plane((0, -1, 0), cy - hy), _plane((0, 1, 0), -(cy + hy)),
        _plane((0, 0, -1), cz - hz), _plane((0, 0, 1), -(cz + hz)),
    ]
    return rotate_y(planes, rot, center)


def prism(sides=6, radius=1.0, height=1.0, center=(0.0, 0.0, 0.0), rot=0.0):
    """Regular n-gon prism standing on the y axis, from ``cy`` to ``cy+height``."""
    cx, cy, cz = center
    apothem = radius * math.cos(math.pi / sides)
    planes = []
    for k in range(sides):
        a = 2.0 * math.pi * k / sides
        nx, nz = math.cos(a), math.sin(a)
        # n·(x - c_xz) <= apothem
        planes.append([nx, 0.0, nz, -(nx * cx + nz * cz) - apothem])
    planes.append(_plane((0, -1, 0), cy))
    planes.append(_plane((0, 1, 0), -(cy + height)))
    return rotate_y(planes, rot, (cx, cy, cz))


def octahedron(radius=1.0, center=(0.0, 0.0, 0.0), rot=0.0):
    """|x| + |y| + |z| <= radius."""
    planes = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                planes.append(_plane((sx, sy, sz), -radius))
    return rotate_y(translate(planes, center), rot, center)


def pyramid(sides=4, radius=1.0, height=1.0, center=(0.0, 0.0, 0.0), rot=0.0):
    """Regular n-gon pyramid, apex at ``cy + height``."""
    cx, cy, cz = center
    planes = []
    for k in range(sides):
        a0 = 2.0 * math.pi * k / sides
        p0 = (cx + radius * math.cos(a0), cz + radius * math.sin(a0))
        a1 = 2.0 * math.pi * (k + 1) / sides
        p1 = (cx + radius * math.cos(a1), cz + radius * math.sin(a1))
        # side plane through the base edge and the apex
        ex, ez = p1[0] - p0[0], p1[1] - p0[1]
        # outward horizontal normal
        mx, mz = (p0[0] + p1[0]) * 0.5 - cx, (p0[1] + p1[1]) * 0.5 - cz
        nx, nz = mz, -mx          # rotate edge direction by 90°
        ln = math.hypot(nx, nz) or 1.0
        nx, nz = nx / ln, nz / ln
        # plane: nx*(x-p0x) + nz*(z-p0z) + ny*(y-cy) <= 0, passing through apex
        ny = -height / max(radius, 1e-6) * 0.0  # placeholder, computed below
        # solve ny from: nx*(0) + nz*(0) + ny*height = nx*px + nz*pz (apex condition)
        ny = (nx * (p0[0] - cx) + nz * (p0[1] - cz)) / max(height, 1e-6)
        d = -(nx * p0[0] + nz * p0[1] + ny * cy)
        planes.append([nx, ny, nz, d])
    planes.append(_plane((0, -1, 0), cy))
    return rotate_y(planes, rot, center)

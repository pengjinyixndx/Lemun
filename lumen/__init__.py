"""Lumen — a path tracer written in plain Python + numpy."""
from __future__ import annotations

__version__ = "1.0.0"
__all__ = ["render", "compile_scene", "trace", "save_png", "to_display"]


def render(*args, **kwargs):
    from .render import render as _render
    return _render(*args, **kwargs)


def compile_scene(scene):
    from .scene import compile_scene as _compile
    return _compile(scene)


def trace(*args, **kwargs):
    from .render import trace as _trace
    return _trace(*args, **kwargs)


def save_png(*args, **kwargs):
    from .imaging import save_png as _save
    return _save(*args, **kwargs)


def to_display(*args, **kwargs):
    from .imaging import to_display as _display
    return _display(*args, **kwargs)

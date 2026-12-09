"""Command line entry point: ``python -m lumen.cli --scene ... --out ...``."""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
import time

from .imaging import save_png
from .render import render


def load_scene(path: str) -> dict:
    path = os.path.abspath(path)
    scene_dir = os.path.dirname(path)
    if scene_dir not in sys.path:          # 允许场景文件 import 同目录的辅助模块
        sys.path.insert(0, scene_dir)
    spec = importlib.util.spec_from_file_location("lumen_scene", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load scene: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "SCENE"):
        raise SystemExit(f"scene module must expose SCENE: {path}")
    return module.SCENE


def _bar(done: int, total: int, elapsed: float) -> None:
    frac = done / total
    width = 28
    filled = int(width * frac)
    eta = (elapsed / frac - elapsed) if frac > 0 else 0.0
    sys.stdout.write(
        f"\r[{'#' * filled}{'.' * (width - filled)}] {done:>4}/{total}  "
        f"{elapsed:6.1f}s  ETA {eta:5.1f}s"
    )
    sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lumen", description="A path tracer in plain Python.")
    ap.add_argument("--scene", required=True, help="python file exposing SCENE")
    ap.add_argument("--out", required=True, help="output png")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--spp", type=int, default=64, help="samples per pixel")
    ap.add_argument("--workers", type=int, default=0, help="0 = all cores")
    ap.add_argument("--tile", type=int, default=64)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--exposure", type=float, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    scene = load_scene(args.scene)
    workers = args.workers or os.cpu_count() or 1
    exposure = args.exposure if args.exposure is not None else scene.get("exposure", 1.0)

    if not args.quiet:
        print(f"scene   : {os.path.basename(args.scene)}")
        print(f"size    : {args.width}x{args.height}  spp={args.spp}  workers={workers}")
        print(f"objects : {len(scene.get('primitives', []))}  max_depth={scene.get('max_depth', 8)}")

    started = time.perf_counter()
    progress = None if args.quiet else (lambda d, t, e: _bar(d, t, e))
    image = render(scene, args.width, args.height, spp=args.spp,
                   workers=workers, seed=args.seed, tile=args.tile, progress=progress)
    elapsed = time.perf_counter() - started

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    save_png(args.out, image, exposure)
    if not args.quiet:
        print(f"\nsaved   : {args.out}  ({elapsed:.1f}s, {elapsed / max(args.spp, 1):.3f}s/spp)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

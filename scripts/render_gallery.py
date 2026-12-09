"""Render the gallery: final images, a convergence strip, and index.html.

Usage:  python scripts/render_gallery.py  [--quick]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from lumen.cli import load_scene           # noqa: E402
from lumen.imaging import convergence_strip, save_png  # noqa: E402
from lumen.render import render            # noqa: E402

SCENES = [
    ("stilllife", "静物", "玻璃 · 金属 · 哑光，磨砂地面上的三种材质"),
    ("cornell", "康奈尔盒", "红色和绿色的墙面把光“渗”到白色地板上——全局光照的经典验证"),
    ("neon", "霓虹", "暗场里的两条发光灯管，金属球把它们映在地面上"),
]

STEPS = [1, 4, 16, 64, 256]


def build_html(meta: list[dict], strip: dict, quick: bool) -> str:
    cards = []
    for m in meta:
        cards.append(f"""
      <figure class="card">
        <img src="img/{m['name']}.png" alt="{html.escape(m['title'])}" loading="lazy">
        <figcaption>
          <h3>{html.escape(m['title'])}</h3>
          <p>{html.escape(m['desc'])}</p>
          <div class="meta">
            <span>{m['width']}×{m['height']}</span>
            <span>{m['spp']} spp</span>
            <span>{m['seconds']:.1f}s</span>
            <span>{m['workers']} workers</span>
          </div>
        </figcaption>
      </figure>""")

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lumen · 纯 Python 路径追踪渲染器</title>
<style>
  :root {{
    --ink: #0b0a09; --paper: #e8e2d4; --dim: #9a9284; --line: rgba(232,226,212,.12);
    --accent: #d8843c; --serif: "Songti SC","STSong","Noto Serif SC",serif;
    --mono: ui-monospace,"Cascadia Mono",monospace;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: radial-gradient(1200px 700px at 20% -10%, #1a1611, #0b0a09 60%);
    color: var(--paper); font-family: var(--serif); -webkit-font-smoothing: antialiased;
  }}
  header {{ max-width: 1080px; margin: 0 auto; padding: 72px 24px 28px; }}
  .kicker {{ font-family: var(--mono); font-size: 11px; letter-spacing: .32em; color: var(--accent); }}
  h1 {{ font-size: clamp(30px, 5vw, 52px); margin: 14px 0 10px; letter-spacing: .06em; font-weight: 600; }}
  .lede {{ color: var(--dim); font-size: 15px; line-height: 1.9; max-width: 620px; }}
  .stats {{ display: flex; gap: 34px; margin-top: 26px; flex-wrap: wrap; }}
  .stats div {{ font-family: var(--mono); font-size: 11px; color: var(--dim); letter-spacing: .1em; }}
  .stats b {{ display: block; font-size: 20px; color: var(--paper); margin-bottom: 3px; font-weight: 500; }}
  main {{ max-width: 1080px; margin: 0 auto; padding: 20px 24px 80px; }}
  .card {{ margin: 46px 0; border-top: 1px solid var(--line); padding-top: 22px; }}
  .card img {{ width: 100%; display: block; border-radius: 2px; box-shadow: 0 40px 80px -40px #000; }}
  h3 {{ font-size: 19px; font-weight: 600; letter-spacing: .14em; margin: 18px 0 6px; }}
  .card p {{ color: var(--dim); font-size: 13.5px; line-height: 1.8; margin: 0 0 12px; }}
  .meta {{ display: flex; gap: 18px; font-family: var(--mono); font-size: 10.5px; color: #6b6459; letter-spacing: .06em; }}
  .strip {{ margin: 56px 0; border-top: 1px solid var(--line); padding-top: 22px; }}
  .strip img {{ width: 100%; display: block; border-radius: 2px; }}
  footer {{ max-width: 1080px; margin: 0 auto; padding: 0 24px 80px; color: #6b6459; font-family: var(--mono); font-size: 11px; line-height: 2; }}
  a {{ color: var(--accent); text-decoration: none; }}
</style>
</head>
<body>
<header>
  <div class="kicker">PURE PYTHON PATH TRACER</div>
  <h1>Lumen</h1>
  <p class="lede">
    一个用 Python + numpy 从零写出来的路径追踪渲染器。没有 OpenGL，没有着色器，
    每个像素都在 CPU 上用蒙特卡洛方法反复采样：光线求交、材质散射、直接光采样、
    俄罗斯轮盘，最后经过 ACES 色调映射输出。
  </p>
  <div class="stats">
    <div><b>{len(meta)}</b>张成图</div>
    <div><b>{sum(m['spp'] * m['width'] * m['height'] for m in meta) / 1e6:.0f}M</b>条采样光线</div>
    <div><b>{meta[0]['workers']}</b>进程并行</div>
    <div><b>{sum(m['seconds'] for m in meta):.0f}s</b>总渲染时间</div>
  </div>
</header>
<main>
{''.join(cards)}
  <section class="strip">
    <h3>收敛过程</h3>
    <p class="card p">同一场景、同一视角，采样数从 1 增加到 {STEPS[-1]}。右边的图就是左边那些噪点被平均掉的结果。</p>
    <img src="convergence.png" alt="convergence">
    <div class="meta"><span>320×240</span><span>{' · '.join(str(s) + ' spp' for s in STEPS)}</span></div>
  </section>
</main>
<footer>
  lumen {meta[0].get('version', '1.0')} · rendered on CPU · images are linear-space path tracing output
</footer>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="small/fast settings for testing")
    ap.add_argument("--workers", type=int, default=24)
    args = ap.parse_args()

    width, height, spp = (400, 300, 32) if args.quick else (800, 600, 200)
    os.makedirs(os.path.join(ROOT, "gallery", "img"), exist_ok=True)

    meta = []
    for name, title, desc in SCENES:
        scene = load_scene(os.path.join(ROOT, "scenes", f"{name}.py"))
        t0 = time.perf_counter()
        image = render(scene, width, height, spp=spp, workers=args.workers)
        seconds = time.perf_counter() - t0
        save_png(os.path.join(ROOT, "gallery", "img", f"{name}.png"), image,
                 scene.get("exposure", 1.0))
        meta.append({
            "name": name, "title": title, "desc": desc,
            "width": width, "height": height, "spp": spp,
            "workers": args.workers, "seconds": round(seconds, 1),
        })
        print(f"[{name}] {width}x{height} {spp}spp  {seconds:.1f}s")

    # 收敛序列
    scene = load_scene(os.path.join(ROOT, "scenes", "stilllife.py"))
    images, labels = [], []
    for step in STEPS:
        im = render(scene, 320, 240, spp=step, workers=args.workers)
        images.append(im)
        labels.append(f"{step} spp")
        print(f"[strip] {step} spp done")
    strip = convergence_strip(images, labels, scene.get("exposure", 1.0))
    strip.save(os.path.join(ROOT, "gallery", "convergence.png"))

    with open(os.path.join(ROOT, "gallery", "scenes.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    page = build_html(meta, {}, args.quick)
    with open(os.path.join(ROOT, "gallery", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print("gallery written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

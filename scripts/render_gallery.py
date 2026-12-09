"""Render everything the gallery needs: scenes, comparisons, turntable, HTML.

Usage:  python scripts/render_gallery.py [--quick]
"""
from __future__ import annotations

import argparse
import copy
import html
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from lumen.cli import load_scene                                  # noqa: E402
from lumen.imaging import convergence_strip, make_gif, save_png   # noqa: E402
from lumen.render import render                                   # noqa: E402

SCENES = [
    dict(name="stilllife", title="静物", w=800, h=600, spp=200,
         desc="玻璃 · 金属 · 哑光，磨砂地面上的三种材质"),
    dict(name="cornell", title="康奈尔盒", w=800, h=600, spp=200,
         desc="红绿墙把颜色渗到白地板上——全局光照的经典验证"),
    dict(name="neon", title="霓虹", w=800, h=600, spp=160,
         desc="暗场里的两条发光灯管，金属球把它们映在地面上"),
    dict(name="chart", title="材质图", w=900, h=320, spp=200,
         desc="十一个物体：漫反射、塑料、金/铜/粗金属、玻璃、发光、棱柱、八面体"),
]

COMPARISONS = [
    dict(key="nee", scene="cornell", w=400, h=300, spp=96,
         title="直接光采样（NEE）",
         desc="同一次弹射之后主动采样光源，而不是等光线随机撞上去。",
         a=("关闭", {}), b=("开启", {})),
    dict(key="depth", scene="stilllife", w=400, h=300, spp=64,
         title="路径深度",
         desc="只算一次弹射，还是让光线一直在场景里反弹。",
         a=("只算一次", {"max_depth": 1}), b=("完整全局光照", {})),
    dict(key="dof", scene="stilllife", w=400, h=300, spp=64,
         title="景深",
         desc="光圈开大之后，焦点以外的物体逐渐虚化。",
         a=("光圈 0", {"aperture": 0.0}), b=("光圈 0.14", {"aperture": 0.14})),
]

TURNTABLE = dict(scene="stilllife", frames=18, w=320, h=240, spp=24, radius=5.2, height=1.3)


def build_html(meta, comps, gif_name, quick):
    cards = []
    for m in meta:
        cards.append(f"""
      <figure class="card">
        <img src="img/{m['name']}.png" alt="{html.escape(m['title'])}" loading="lazy">
        <figcaption>
          <h3>{html.escape(m['title'])}</h3>
          <p>{html.escape(m['desc'])}</p>
          <div class="meta"><span>{m['width']}×{m['height']}</span><span>{m['spp']} spp</span>
          <span>{m['seconds']:.0f}s</span><span>{m['workers']} workers</span></div>
        </figcaption>
      </figure>""")

    comp_html = []
    for c in comps:
        comp_html.append(f"""
      <figure class="card compare">
        <img src="compare_{c['key']}.png" alt="{html.escape(c['title'])}" loading="lazy">
        <figcaption>
          <h3>{html.escape(c['title'])}</h3>
          <p>{html.escape(c['desc'])}</p>
          <div class="meta"><span>{c['width']}×{c['height']}</span><span>{c['spp']} spp</span>
          <span>{c['a']} ↔ {c['b']}</span></div>
        </figcaption>
      </figure>""")

    total_samples = sum(m["spp"] * m["width"] * m["height"] for m in meta) / 1e6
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
  body {{ margin: 0; background: radial-gradient(1200px 700px at 20% -10%, #1a1611, #0b0a09 60%);
    color: var(--paper); font-family: var(--serif); -webkit-font-smoothing: antialiased; }}
  header {{ max-width: 1080px; margin: 0 auto; padding: 72px 24px 28px; }}
  .kicker {{ font-family: var(--mono); font-size: 11px; letter-spacing: .32em; color: var(--accent); }}
  h1 {{ font-size: clamp(30px, 5vw, 52px); margin: 14px 0 10px; letter-spacing: .06em; font-weight: 600; }}
  .lede {{ color: var(--dim); font-size: 15px; line-height: 1.9; max-width: 640px; }}
  .stats {{ display: flex; gap: 34px; margin-top: 26px; flex-wrap: wrap; }}
  .stats div {{ font-family: var(--mono); font-size: 11px; color: var(--dim); letter-spacing: .1em; }}
  .stats b {{ display: block; font-size: 20px; color: var(--paper); margin-bottom: 3px; font-weight: 500; }}
  main {{ max-width: 1080px; margin: 0 auto; padding: 20px 24px 80px; }}
  h2 {{ margin: 64px 0 6px; font-size: 13px; letter-spacing: .3em; color: var(--accent);
    font-family: var(--mono); border-top: 1px solid var(--line); padding-top: 26px; }}
  .card {{ margin: 34px 0; }}
  .card img {{ width: 100%; display: block; border-radius: 2px; box-shadow: 0 40px 80px -40px #000; }}
  h3 {{ font-size: 19px; font-weight: 600; letter-spacing: .12em; margin: 16px 0 6px; }}
  .card p {{ color: var(--dim); font-size: 13.5px; line-height: 1.8; margin: 0 0 10px; }}
  .meta {{ display: flex; gap: 18px; font-family: var(--mono); font-size: 10.5px; color: #6b6459; letter-spacing: .06em; }}
  .compare img {{ border: 1px solid var(--line); }}
  footer {{ max-width: 1080px; margin: 0 auto; padding: 0 24px 80px; color: #6b6459;
    font-family: var(--mono); font-size: 11px; line-height: 2; }}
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
    <div><b>{total_samples:.0f}M</b>条采样光线</div>
    <div><b>{meta[0]['workers']}</b>进程并行</div>
    <div><b>{sum(m['seconds'] for m in meta):.0f}s</b>总渲染时间</div>
  </div>
</header>
<main>
  <h2>SCENES</h2>
  {''.join(cards)}
  <h2>TECHNIQUES</h2>
  {''.join(comp_html)}
  <h2>TURNTABLE</h2>
  <figure class="card">
    <img src="{gif_name}" alt="turntable" loading="lazy">
    <figcaption><p>围着静物转一圈。每一帧都是独立渲染出来的，不是后期变形。</p></figcaption>
  </figure>
  <h2>CONVERGENCE</h2>
  <figure class="card">
    <img src="convergence.png" alt="convergence" loading="lazy">
    <figcaption><p>同一场景，每像素采样 1 → 4 → 16 → 64 → 256。噪点是被平均掉的，不是降噪滤镜。</p></figcaption>
  </figure>
</main>
<footer>lumen · rendered on CPU · linear-space path tracing output</footer>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--skip-turntable", action="store_true")
    args = ap.parse_args()

    os.makedirs(os.path.join(ROOT, "gallery", "img"), exist_ok=True)
    scale = 0.5 if args.quick else 1.0
    spp_scale = 0.16 if args.quick else 1.0

    meta = []
    for s in SCENES:
        w, h = int(s["w"] * scale), int(s["h"] * scale)
        spp = max(1, int(s["spp"] * spp_scale))
        scene = load_scene(os.path.join(ROOT, "scenes", f"{s['name']}.py"))
        t0 = time.perf_counter()
        image = render(scene, w, h, spp=spp, workers=args.workers)
        dt = time.perf_counter() - t0
        save_png(os.path.join(ROOT, "gallery", "img", f"{s['name']}.png"), image,
                 scene.get("exposure", 1.0))
        meta.append(dict(name=s["name"], title=s["title"], desc=s["desc"],
                         width=w, height=h, spp=spp, workers=args.workers,
                         seconds=round(dt, 1)))
        print(f"[scene] {s['name']} {w}x{h} {spp}spp {dt:.1f}s")

    comps = []
    for c in COMPARISONS:
        base = load_scene(os.path.join(ROOT, "scenes", f"{c['scene']}.py"))
        w, h = int(c["w"] * scale), int(c["h"] * scale)
        spp = max(1, int(c["spp"] * spp_scale))
        labels, panels = [], []
        for label, override in (c["a"], c["b"]):
            sc = copy.deepcopy(base)
            sc.update(override)
            panels.append(render(sc, w, h, spp=spp, workers=args.workers))
            labels.append(label)
        strip = convergence_strip(panels, labels, base.get("exposure", 1.0))
        strip.save(os.path.join(ROOT, "gallery", f"compare_{c['key']}.png"))
        comps.append(dict(key=c["key"], title=c["title"], desc=c["desc"],
                          width=w, height=h, spp=spp,
                          a=c["a"][0], b=c["b"][0]))
        print(f"[compare] {c['key']} done")

    gif_name = "turntable.gif"
    if not args.skip_turntable:
        scene = load_scene(os.path.join(ROOT, "scenes", TURNTABLE["scene"] + ".py"))
        frames = []
        n = TURNTABLE["frames"]
        w = int(TURNTABLE["w"] * scale)
        h = int(TURNTABLE["h"] * scale)
        spp = max(1, int(TURNTABLE["spp"] * spp_scale))
        for i in range(n):
            a = 2.0 * math.pi * i / n
            sc = copy.deepcopy(scene)
            sc["camera"]["from"] = [TURNTABLE["radius"] * math.sin(a),
                                    TURNTABLE["height"],
                                    TURNTABLE["radius"] * math.cos(a)]
            frames.append(render(sc, w, h, spp=spp, workers=args.workers))
            print(f"[turntable] frame {i + 1}/{n}")
        make_gif(frames, os.path.join(ROOT, "gallery", gif_name),
                 scene.get("exposure", 1.0))

    scene = load_scene(os.path.join(ROOT, "scenes", "stilllife.py"))
    steps = [1, 4, 16, 64, 256] if not args.quick else [1, 4, 16]
    images, labels = [], []
    for step in steps:
        images.append(render(scene, 320, 240, spp=step, workers=args.workers))
        labels.append(f"{step} spp")
        print(f"[strip] {step} spp")
    convergence_strip(images, labels, scene.get("exposure", 1.0)).save(
        os.path.join(ROOT, "gallery", "convergence.png"))

    with open(os.path.join(ROOT, "gallery", "scenes.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(ROOT, "gallery", "index.html"), "w", encoding="utf-8") as f:
        f.write(build_html(meta, comps, gif_name, args.quick))
    print("gallery written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Lumen Studio — a local web app for rendering with Lumen, progressively.

Start:  python studio/app.py          (opens http://127.0.0.1:8620)

The page lets you pick a scene, tweak the settings, and watch the picture
appear sample by sample.  Rendering happens in the Python process; frames
are streamed to the browser as base64 PNGs over NDJSON.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np                                           # noqa: E402
from PIL import Image                                        # noqa: E402

from lumen.cli import load_scene                             # noqa: E402
from lumen.imaging import to_display, to_uint8               # noqa: E402
from lumen.render import render_progressive                  # noqa: E402

STUDIO = os.path.join(ROOT, "studio")

SCENES = [
    ("stilllife", "静物", "玻璃 / 金属 / 哑光，磨砂地面"),
    ("cornell", "康奈尔盒", "全局光照与颜色渗透"),
    ("neon", "霓虹", "面光源与镜面反射"),
    ("chart", "材质图", "十一种材质与形状"),
    ("my_scene", "我的场景", "可以自己改的场景模板"),
]

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}


def encode_png(image: np.ndarray, exposure: float) -> str:
    buf = io.BytesIO()
    Image.fromarray(to_uint8(to_display(image, exposure))).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class ChunkWriter:
    def __init__(self, wfile):
        self.wfile = wfile
        self.dead = False

    def send(self, payload: dict) -> None:
        if self.dead:
            return
        data = (json.dumps(payload) + "\n").encode("utf-8")
        try:
            self.wfile.write(b"%X\r\n" % len(data) + data + b"\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            self.dead = True

    def close(self) -> None:
        if self.dead:
            return
        try:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "LumenStudio/1.0"

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path == "/api/scenes":
                self.send_json([{"id": s, "title": t, "desc": d} for s, t, d in SCENES])
            elif url.path == "/api/render":
                self.api_render(parse_qs(url.query))
            elif url.path in ("/", ""):
                self.serve_file("index.html")
            else:
                self.serve_file(url.path.lstrip("/"))
        except (BrokenPipeError, ConnectionResetError):
            pass

    def serve_file(self, rel: str):
        rel = rel.replace("\\", "/").lstrip("/")
        if ".." in rel:
            self.send_error(403)
            return
        path = os.path.join(STUDIO, *rel.split("/"))
        if not os.path.isfile(path):
            self.send_error(404)
            return
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(os.path.splitext(path)[1].lower(),
                                                  "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # -------------------------------------------------- 渲染流
    def api_render(self, qs):
        def q(name, default, cast):
            try:
                return cast(qs.get(name, [default])[0])
            except (TypeError, ValueError):
                return default

        scene_id = qs.get("scene", ["stilllife"])[0]
        allowed = {s for s, _, _ in SCENES}
        if scene_id not in allowed:
            self.send_json({"error": f"unknown scene {scene_id}"}, 400)
            return

        width = max(80, min(800, q("w", "480", int)))
        height = max(60, min(600, q("h", "360", int)))
        spp = max(1, min(512, q("spp", "64", int)))
        workers = max(1, min(64, q("workers", str(min(32, os.cpu_count() or 4)), int)))
        chunks = max(1, min(24, q("chunks", "12", int)))

        scene = load_scene(os.path.join(ROOT, "scenes", f"{scene_id}.py"))
        if qs.get("nee", ["1"])[0] == "0":
            scene["nee"] = False
        scene["max_depth"] = max(1, min(16, q("depth", str(scene.get("max_depth", 8)), int)))
        if "aperture" in qs:
            scene.setdefault("camera", {})["aperture"] = max(0.0, min(0.4, q("aperture", "0", float)))
        if "exposure" in qs:
            scene["exposure"] = max(0.05, min(8.0, q("exposure", "1", float)))
        exposure = float(scene.get("exposure", 1.0))

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        writer = ChunkWriter(self.wfile)
        import time
        started = time.perf_counter()
        writer.send({"t": "start", "scene": scene_id, "w": width, "h": height,
                     "spp": spp, "workers": workers})

        def on_frame(done, image):
            writer.send({
                "t": "frame", "spp": done, "total": spp,
                "ms": int((time.perf_counter() - started) * 1000),
                "img": encode_png(image, exposure),
            })

        try:
            final = render_progressive(scene, width, height, spp=spp, workers=workers,
                                       chunks=chunks, on_frame=on_frame)
        except Exception as exc:                                  # noqa: BLE001
            writer.send({"t": "error", "msg": f"{type(exc).__name__}: {exc}"})
            writer.close()
            return

        writer.send({"t": "done", "spp": spp, "total": spp,
                     "ms": int((time.perf_counter() - started) * 1000),
                     "rays": width * height * spp,
                     "img": encode_png(final, exposure)})
        writer.close()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8620
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    url = f"http://127.0.0.1:{port}"
    print(f"Lumen Studio: {url}")
    if not os.environ.get("LUMEN_NO_BROWSER"):
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()

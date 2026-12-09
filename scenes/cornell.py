"""康奈尔盒：检验全局光照（颜色渗透）的标准场景。"""

SCENE = {
    "name": "cornell",
    "max_depth": 10,
    "firefly_clamp": 7.0,
    "exposure": 1.0,
    "camera": {"from": [0.0, 1.0, 3.4], "at": [0.0, 1.0, 0.0], "vfov": 38.0},
    "sky": {"zenith": [0, 0, 0], "horizon": [0, 0, 0], "ground": [0, 0, 0]},
    "materials": {
        "white": {"type": "diffuse", "albedo": [0.75, 0.75, 0.73]},
        "red": {"type": "diffuse", "albedo": [0.68, 0.07, 0.06]},
        "green": {"type": "diffuse", "albedo": [0.10, 0.58, 0.16]},
        "light": {"type": "emit", "emission": [22.0, 21.0, 19.0]},
    },
    "primitives": [
        {"type": "rect", "c": [0, 0, 0], "axis": 1, "hu": 1.0, "hv": 1.0, "mat": "white"},
        {"type": "rect", "c": [0, 2, 0], "axis": 1, "hu": 1.0, "hv": 1.0, "mat": "white"},
        {"type": "rect", "c": [0, 1, -1], "axis": 2, "hu": 1.0, "hv": 1.0, "mat": "white"},
        {"type": "rect", "c": [-1, 1, 0], "axis": 0, "hu": 1.0, "hv": 1.0, "mat": "red"},
        {"type": "rect", "c": [1, 1, 0], "axis": 0, "hu": 1.0, "hv": 1.0, "mat": "green"},
        {"type": "rect", "c": [0, 1.995, 0], "axis": 1, "hu": 0.28, "hv": 0.28, "mat": "light"},
        {"type": "box", "lo": [-0.62, 0.0, -0.62], "hi": [-0.15, 0.95, -0.15], "mat": "white"},
        {"type": "box", "lo": [0.18, 0.0, 0.05], "hi": [0.62, 0.55, 0.5], "mat": "white"},
    ],
}

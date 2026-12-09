"""经典静物：玻璃 / 金属 / 哑光，棋盘地面，顶部柔光箱。"""

SCENE = {
    "name": "classic",
    "max_depth": 9,
    "exposure": 1.15,
    "camera": {
        "from": [0.0, 1.15, 5.0],
        "at": [0.0, 0.6, 0.0],
        "vfov": 34.0,
        "aperture": 0.05,
        "focus": 5.0,
    },
    "sky": {
        "zenith": [0.22, 0.28, 0.50],
        "horizon": [0.52, 0.55, 0.62],
        "ground": [0.06, 0.06, 0.07],
        "sun_dir": [0.35, 0.75, 0.45],
        "sun_color": [1.0, 0.93, 0.78],
        "sun_power": 160.0,
        "sun_gain": 2.5,
    },
    "materials": {
        "ground": {"type": "checker", "a": [0.90, 0.88, 0.84], "b": [0.07, 0.07, 0.08], "scale": 0.75},
        "glass": {"type": "glass", "ior": 1.52, "tint": [0.97, 1.0, 0.99]},
        "gold": {"type": "metal", "albedo": [1.0, 0.76, 0.33], "fuzz": 0.05},
        "silver": {"type": "metal", "albedo": [0.92, 0.94, 0.97], "fuzz": 0.02},
        "red": {"type": "diffuse", "albedo": [0.80, 0.18, 0.15]},
        "bone": {"type": "diffuse", "albedo": [0.86, 0.83, 0.76]},
        "softbox": {"type": "emit", "emission": [11.0, 10.2, 9.0]},
    },
    "primitives": [
        {"type": "plane", "p": [0, 0, 0], "n": [0, 1, 0], "mat": "ground",
         "bounds": [[-24, 0, -24], [24, 0, 24]]},
        {"type": "sphere", "c": [-1.30, 0.64, 0.05], "r": 0.64, "mat": "glass"},
        {"type": "sphere", "c": [0.05, 0.56, 0.55], "r": 0.56, "mat": "gold"},
        {"type": "sphere", "c": [1.32, 0.48, -0.10], "r": 0.48, "mat": "red"},
        {"type": "sphere", "c": [2.25, 0.30, 0.80], "r": 0.30, "mat": "silver"},
        {"type": "sphere", "c": [-2.30, 0.28, 0.80], "r": 0.28, "mat": "bone"},
        {"type": "rect", "c": [0, 3.6, 0.2], "axis": 1, "hu": 2.6, "hv": 2.6, "mat": "softbox"},
    ],
}

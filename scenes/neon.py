"""霓虹：暗场里的两条发光灯管，金属球把它们映在地面上。"""

SCENE = {
    "name": "neon",
    "max_depth": 10,
    "firefly_clamp": 7.0,
    "exposure": 1.5,
    "camera": {
        "from": [0.0, 1.05, 4.4],
        "at": [0.0, 0.75, 0.0],
        "vfov": 38.0,
        "aperture": 0.05,
        "focus": 4.4,
    },
    "sky": {
        "zenith": [0.03, 0.035, 0.06],
        "horizon": [0.06, 0.06, 0.09],
        "ground": [0.004, 0.004, 0.005],
        "sun_dir": [0.0, 1.0, 0.0],
        "sun_color": [0, 0, 0],
        "sun_power": 1.0,
        "sun_gain": 0.0,
    },
    "materials": {
        "floor": {"type": "metal", "albedo": [0.22, 0.22, 0.25], "fuzz": 0.07},
        "chrome": {"type": "metal", "albedo": [0.95, 0.95, 0.97], "fuzz": 0.01},
        "gun": {"type": "metal", "albedo": [0.30, 0.31, 0.34], "fuzz": 0.10},
        "matte": {"type": "diffuse", "albedo": [0.62, 0.60, 0.58]},
        "pink": {"type": "emit", "emission": [26.0, 1.6, 7.0]},
        "cyan": {"type": "emit", "emission": [0.6, 12.0, 22.0]},
        "warm": {"type": "emit", "emission": [9.0, 5.2, 1.6]},
    },
    "primitives": [
        {"type": "plane", "p": [0, 0, 0], "n": [0, 1, 0], "mat": "floor",
         "bounds": [[-40, 0, -40], [40, 0, 40]]},
        {"type": "rect", "c": [-1.55, 1.55, -2.6], "axis": 2, "hu": 0.17, "hv": 1.55, "mat": "pink"},
        {"type": "rect", "c": [1.45, 1.55, -2.6], "axis": 2, "hu": 0.17, "hv": 1.55, "mat": "cyan"},
        {"type": "sphere", "c": [-0.95, 0.52, 0.35], "r": 0.52, "mat": "chrome"},
        {"type": "sphere", "c": [0.35, 0.42, 0.05], "r": 0.42, "mat": "gun"},
        {"type": "sphere", "c": [1.35, 0.34, 0.55], "r": 0.34, "mat": "matte"},
        {"type": "sphere", "c": [-0.05, 0.20, 1.25], "r": 0.20, "mat": "chrome"},
    ],
}

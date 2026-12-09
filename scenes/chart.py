"""材质图：一排物体，从左到右展示渲染器支持的材质与形状。"""
from solids import box, octahedron, prism

# 从左到右 11 个物体，x 从 -5 到 5
X = [-5.0, -4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
R = 0.44

PRIMS = [
    # 1-4 漫反射与塑料
    {"type": "sphere", "c": [X[0], R, 0.0], "r": R, "mat": "clay_red"},
    {"type": "sphere", "c": [X[1], R, 0.0], "r": R, "mat": "clay_teal"},
    {"type": "sphere", "c": [X[2], R, 0.0], "r": R, "mat": "plastic_white"},
    {"type": "sphere", "c": [X[3], R, 0.0], "r": R, "mat": "plastic_black"},
    # 5-7 金属：镜面 / 铜 / 粗糙
    {"type": "sphere", "c": [X[4], R, 0.0], "r": R, "mat": "gold"},
    {"type": "sphere", "c": [X[5], R, 0.0], "r": R, "mat": "copper"},
    {"type": "sphere", "c": [X[6], R, 0.0], "r": R, "mat": "rough_metal"},
    # 8 玻璃
    {"type": "sphere", "c": [X[7], R, 0.0], "r": R, "mat": "glass"},
    # 9 发光
    {"type": "sphere", "c": [X[8], R, 0.0], "r": R, "mat": "lamp"},
    # 10 六棱柱（凸多面体）
    {"type": "poly", "planes": prism(6, 0.52, 0.88, (X[9], 0, 0), rot=0.3), "mat": "stone"},
    # 11 八面体
    {"type": "poly", "planes": octahedron(0.56, (X[10], 0.56, 0), rot=0.35), "mat": "chrome"},
]

SCENE = {
    "name": "chart",
    "max_depth": 8,
    "exposure": 1.0,
    "firefly_clamp": 8.0,
    "camera": {
        "from": [0.0, 0.98, 8.6],
        "at": [0.0, 0.52, 0.0],
        "vfov": 30.0,
        "aperture": 0.02,
        "focus": 8.6,
    },
    "sky": {
        "zenith": [0.10, 0.11, 0.14],
        "horizon": [0.18, 0.18, 0.20],
        "ground": [0.06, 0.06, 0.07],
        "sun_dir": [0.0, 1.0, 0.0],
        "sun_color": [0, 0, 0],
        "sun_power": 1.0,
        "sun_gain": 0.0,
    },
    "materials": {
        "floor": {"type": "plastic", "albedo": [0.46, 0.46, 0.47], "f0": 0.02},
        "backdrop": {"type": "diffuse", "albedo": [0.50, 0.50, 0.52]},
        "clay_red": {"type": "diffuse", "albedo": [0.78, 0.16, 0.13]},
        "clay_teal": {"type": "diffuse", "albedo": [0.09, 0.42, 0.44]},
        "plastic_white": {"type": "plastic", "albedo": [0.86, 0.86, 0.85], "f0": 0.05},
        "plastic_black": {"type": "plastic", "albedo": [0.05, 0.05, 0.055], "f0": 0.05},
        "gold": {"type": "metal", "albedo": [1.0, 0.76, 0.32], "fuzz": 0.03},
        "copper": {"type": "metal", "albedo": [0.95, 0.50, 0.32], "fuzz": 0.06},
        "rough_metal": {"type": "metal", "albedo": [0.72, 0.74, 0.78], "fuzz": 0.32},
        "glass": {"type": "glass", "ior": 1.52, "tint": [0.97, 1.0, 0.99]},
        "lamp": {"type": "emit", "emission": [14.0, 9.5, 4.0]},
        "stone": {"type": "plastic", "albedo": [0.70, 0.68, 0.64], "f0": 0.03},
        "chrome": {"type": "metal", "albedo": [0.93, 0.94, 0.97], "fuzz": 0.02},
        "softbox": {"type": "emit", "emission": [8.0, 8.1, 8.6]},
        "fill": {"type": "emit", "emission": [2.0, 2.1, 2.4]},
    },
    "primitives": [
        {"type": "plane", "p": [0, 0, 0], "n": [0, 1, 0], "mat": "floor",
         "bounds": [[-30, 0, -12], [30, 0, 30]]},
        {"type": "rect", "c": [0, 1.9, -3.2], "axis": 2, "hu": 12.0, "hv": 2.6, "mat": "backdrop"},
        {"type": "rect", "c": [0, 3.6, 2.4], "axis": 1, "hu": 2.0, "hv": 4.2, "mat": "softbox"},
        *PRIMS,
    ],
}

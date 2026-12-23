"""Gera o cenário (posições, obstáculos e perturbação) de uma missão a partir da semente."""
from __future__ import annotations
import json
import math
import zlib

import numpy as np

BASE = [1.0, 1.0]
WAYPOINTS = [(2.5, 2.5), (7.5, 2.5), (7.5, 7.5), (2.5, 7.5), (5.0, 5.0)]
COLORS = {"bottle": [50, 140, 40], "cup": [50, 60, 210], "chair": [60, 100, 150], "cell phone": [190, 110, 60],
          "laptop": [120, 120, 120], "umbrella": [180, 60, 140], "scissors": [40, 40, 230], "clock": [90, 90, 90],
          "vase": [40, 110, 200]}


def load_missions(path: str = "config/missions.json") -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _box_dist(p, box) -> float:
    x, y, w, h = box
    return math.hypot(max(x - p[0], 0, p[0] - x - w), max(y - p[1], 0, p[1] - y - h))


def _sample(rng, ok, tries: int = 10000):
    for _ in range(tries):
        p = rng.uniform(0.7, 9.3, 2).round(2).tolist()
        if ok(p):
            return p
    raise RuntimeError("layout impossível")


def make_scenario(mission: dict, seed: int, perturbed: bool = False) -> dict:
    # A semente depende só da missão e da repetição: todos os métodos recebem o mesmo layout.
    rng = np.random.default_rng([seed, zlib.crc32(mission["id"].encode())])
    obstacles: list[list[float]] = []
    while len(obstacles) < 2:
        w, h = rng.uniform(0.8, 1.6, 2).round(2)
        x, y = rng.uniform(1.0, 9.0, 2).round(2)
        box = [float(x), float(y), float(w), float(h)]
        if x + w > 9.0 or y + h > 9.0 or _box_dist(BASE, box) < 1.2 or any(_box_dist(p, box) < 0.6 for p in WAYPOINTS):
            continue
        if any(x < ox + ow + 1.2 and ox < x + w + 1.2 and y < oy + oh + 1.2 and oy < y + h + 1.2
               for ox, oy, ow, oh in obstacles):
            continue
        obstacles.append(box)

    def free(p):
        return math.dist(p, BASE) >= 3.0 and all(_box_dist(p, b) >= 0.8 for b in obstacles)

    objects: list[dict] = []
    for label in [g["object"] for g in mission["goals"]] + mission["distractors"]:
        pos = _sample(rng, lambda p: free(p) and all(math.dist(p, o["pos"]) >= 1.5 for o in objects))
        objects.append({"label": label, "pos": pos, "color": COLORS.get(label, [0, 140, 255])})

    perturbation = None
    if perturbed:
        others = [o["pos"] for o in objects[1:]]
        candidates = [_sample(rng, lambda p: free(p) and all(math.dist(p, o) >= 1.5 for o in others)) for _ in range(60)]
        perturbation = {"target_label": objects[0]["label"], "within": 2.5, "candidates": candidates}
    return {"id": mission["id"], "robot_start": BASE, "objects": objects, "obstacles": obstacles,
            "perturbation": perturbation, "goals": mission["goals"]}

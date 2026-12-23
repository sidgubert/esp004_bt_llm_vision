"""
Câmeras simuladas do robô: 4 vistas de 90° (640x640) que cobrem 360°, com mapa de profundidade.
Paredes e obstáculos saem de lançamento de raios por coluna; os objetos são figuras planas
(assets/sprites) de 0,5 m de altura, sempre de frente para a câmera e ocultadas por obstáculos.
"""
from __future__ import annotations
import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

SIZE = 640
F = SIZE / 2                 # distância focal em pixels para 90° de abertura
CAM_H, WALL_H, OBST_H, OBJ_H = 0.3, 2.5, 1.0, 0.5
YAWS = (0.0, math.pi / 2, math.pi, -math.pi / 2)
SPRITES = Path(__file__).resolve().parent.parent / "assets" / "sprites"


@lru_cache(maxsize=None)
def _sprite(label: str) -> np.ndarray:
    img = cv2.imread(str(SPRITES / f"{label}.png"), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"sem figura para '{label}' em {SPRITES}")
    return img


@lru_cache(maxsize=1)
def _background() -> np.ndarray:
    img = np.empty((SIZE, SIZE, 3), np.float32)
    img[: SIZE // 2] = (225, 228, 230)
    img[SIZE // 2:] = np.array((72, 108, 150)) * np.linspace(0.75, 1.05, SIZE - SIZE // 2)[:, None, None]
    for k in range(-14, 15):
        cv2.line(img, (SIZE // 2 + k * 12, SIZE // 2), (SIZE // 2 + k * 110, SIZE), (54, 82, 118), 2)
    return img.astype(np.uint8)


@lru_cache(maxsize=1)
def _noise_bank() -> list[np.ndarray]:
    """16 campos de ruído gaussiano (sigma = 3), sorteados a cada vista: gerar um por quadro é caro."""
    rng = np.random.default_rng(0)
    return [np.repeat(rng.normal(0, 3, (SIZE, SIZE, 1)).round().astype(np.int16), 3, axis=2) for _ in range(16)]


def _ray_boxes(origin, dirs, boxes):
    """Distância ao longo do eixo óptico até a 1ª face de cada coluna, e se a face é vertical em x."""
    best, face = np.full(len(dirs), np.inf), np.zeros(len(dirs), bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        for x, y, w, h in boxes:
            t1 = (np.array([x, y]) - origin) / dirs
            t2 = (np.array([x + w, y + h]) - origin) / dirs
            lo, hi = np.minimum(t1, t2), np.maximum(t1, t2)
            near, far = lo.max(1), hi.min(1)
            hit = (near <= far) & (near > 0) & (near < best)
            best[hit], face[hit] = near[hit], lo[hit, 0] > lo[hit, 1]
    return best, face


def render_view(env, yaw: float, rng) -> tuple[np.ndarray, np.ndarray]:
    """Devolve (imagem BGR uint8, profundidade em metros)."""
    img = _background().copy()
    depth = np.full((SIZE, SIZE), np.inf, np.float32)
    pos = np.array(env.robot_pos)
    fwd = np.array([math.cos(yaw), math.sin(yaw)])
    right = np.array([fwd[1], -fwd[0]])
    dirs = fwd + ((np.arange(SIZE) + 0.5 - F) / F)[:, None] * right
    rows = np.arange(SIZE)[:, None]

    # Paredes externas: primeira saída do quadrado da arena
    with np.errstate(divide="ignore"):
        t = np.where(dirs > 0, (env.world_size - pos) / dirs, -pos / dirs)
    layers = [(t.min(1), t[:, 0] < t[:, 1], WALL_H, (198, 214, 222)),
              (*_ray_boxes(pos, dirs, env.obstacles), OBST_H, (120, 135, 140))]
    for z, face, height, color in layers:
        top, bottom = F - (height - CAM_H) * F / z, F + CAM_H * F / z
        mask = (rows >= top) & (rows <= bottom)
        shaded = (np.array(color) * np.where(face, 1.0, 0.88)[:, None]).astype(np.uint8)
        cv2.copyTo(np.repeat(shaded[None], SIZE, axis=0), mask.astype(np.uint8), img)
        np.copyto(depth, z[None], where=mask, casting="same_kind")

    visible = [(float((np.array(o["pos"]) - pos) @ fwd), o) for o in env.objects if not o["collected"]]
    for z, obj in sorted((v for v in visible if v[0] > 0.15), key=lambda v: -v[0]):
        sprite = _sprite(obj["label"])
        h = max(2, round(OBJ_H * F / z))
        w = max(2, round(h * sprite.shape[1] / sprite.shape[0]))
        u = F + float((np.array(obj["pos"]) - pos) @ right) * F / z
        x0, y0 = round(u - w / 2), round(F + CAM_H * F / z) - h
        xa, xb, ya, yb = max(x0, 0), min(x0 + w, SIZE), max(y0, 0), min(y0 + h, SIZE)
        if xa >= xb or ya >= yb:
            continue
        scaled = cv2.resize(sprite, (w, h), interpolation=cv2.INTER_AREA if h < sprite.shape[0] else cv2.INTER_LINEAR)
        part = scaled[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32)
        alpha = part[..., 3:] / 255 * (depth[ya:yb, xa:xb] > z)[..., None]
        img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - alpha) + part[..., :3] * alpha
        depth[ya:yb, xa:xb] = np.where(alpha[..., 0] > 0.5, z, depth[ya:yb, xa:xb])

    noise = _noise_bank()[rng.integers(16)]
    return cv2.add(img, noise, dtype=cv2.CV_8U), depth

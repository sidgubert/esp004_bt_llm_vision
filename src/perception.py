"""
Percepção do robô, em dois modos:
- geométrico (`use_yolo=False`): sensor ideal; vê todo objeto num raio de 4,2 m, através de obstáculos.
- visual (`use_yolo=True`): YOLO sobre 4 quadros renderizados. Só entra no blackboard o que a rede
  detecta, com a posição estimada pela caixa e pela profundidade. Nada vem do estado do simulador.

Equivalente ROS 2 (proposto): `/yolo_perception_node`.
"""
from __future__ import annotations
import math
import os
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

from src.render import F, SIZE, YAWS, render_view


@dataclass
class Detection:
    label: str
    confidence: float
    world_pos: Tuple[float, float]
    distance: float


class VisualPerception:
    def __init__(self, use_yolo: bool = False, model_path: Optional[str] = None, fov_range: float = 4.2,
                 seed: int = 0, model=None):
        self.use_yolo = use_yolo
        self.fov_range = fov_range
        self.last_latency_ms = 0.0
        self.rng = np.random.default_rng(seed)
        self.model = model
        if use_yolo and model is None:
            from ultralytics import YOLO
            self.model = YOLO(model_path or os.getenv("YOLO_MODEL", "yolo11n.pt"))

    def perceive_environment(self, env) -> List[Detection]:
        return self._detect_yolo(env) if self.use_yolo else self._detect_geometric(env)

    def _detect_geometric(self, env) -> List[Detection]:
        out = []
        for obj in env.objects:
            dist = math.dist(obj["pos"], env.robot_pos)
            if not obj["collected"] and dist <= self.fov_range:
                out.append(Detection(obj["label"], 1.0, tuple(obj["pos"]), dist))
        return out

    def _detect_yolo(self, env) -> List[Detection]:
        views = [(env.robot_theta + yaw, *render_view(env, env.robot_theta + yaw, self.rng)) for yaw in YAWS]
        t0 = time.perf_counter()
        results = self.model.predict([v[1] for v in views], verbose=False, conf=0.35)
        self.last_latency_ms = (time.perf_counter() - t0) * 1000.0

        best: dict[str, Detection] = {}
        for (yaw, _, depth), result in zip(views, results):
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                # Percentil baixo no miolo da caixa: ignora o fundo que aparece pelos vãos do objeto.
                rx, ry = max(1, (x2 - x1) / 4), max(1, (y2 - y1) / 4)
                patch = depth[int(max(cy - ry, 0)):int(min(cy + ry, SIZE)) + 1, int(max(cx - rx, 0)):int(min(cx + rx, SIZE)) + 1]
                z = float(np.percentile(patch, 20))
                if not math.isfinite(z):
                    continue
                lateral = (cx - F) * z / F
                x = env.robot_pos[0] + z * math.cos(yaw) + lateral * math.sin(yaw)
                y = env.robot_pos[1] + z * math.sin(yaw) - lateral * math.cos(yaw)
                label, conf = result.names[int(box.cls[0])], float(box.conf[0])
                if label not in best or conf > best[label].confidence:
                    best[label] = Detection(label, conf, (x, y), math.hypot(z, lateral))
        return list(best.values())

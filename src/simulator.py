"""
Simulador 2D leve de Robô Móvel com Cinemática, Obstáculos, Perturbações Dinâmicas
e gravação de vídeo MP4 (OpenCV) para a demonstração do projeto.

Equivalente ROS 2: Gazebo + Nav2 (`/cmd_vel`, `/odom`, `/camera/image_raw`).
"""
from __future__ import annotations
import copy
import math
from typing import Dict, List, Optional, Tuple
import numpy as np


class MobileRobotSimulator:
    def __init__(self, scenario: Dict, world_size: float = 10.0, step_size: float = 0.25,
                 oracle_invalidation: bool = False):
        self.scenario = copy.deepcopy(scenario)
        self.world_size = world_size
        self.step_size = step_size

        self.base_pos = tuple(scenario["robot_start"])
        self.robot_pos = list(scenario["robot_start"])
        self.robot_theta = 0.0
        self.objects = copy.deepcopy(scenario["objects"])
        for obj in self.objects:
            obj["collected"] = False
            obj["delivered"] = False
        self.obstacles = scenario.get("obstacles", [])  # [x, y, w, h]
        self.perturbation = scenario.get("perturbation")
        self.perturbation_applied = False

        # Objetivo: lista ordenada de {"object", "deliver"}; o formato antigo tinha um único alvo.
        self.goals = scenario.get("goals") or [
            {"object": scenario["goal_object"], "deliver": scenario.get("require_return", False)}
        ]
        self.oracle_invalidation = oracle_invalidation

        self.holding: Optional[str] = None
        self.delivered: List[str] = []
        self.step_count = 0
        self.collisions = 0
        self.trajectory: List[Tuple[float, float]] = [tuple(self.robot_pos)]
        self.known_objects: Dict[str, Tuple[float, float]] = {}

        # Waypoints de varredura para exploração do ambiente
        self.explore_waypoints = [
            (2.5, 2.5), (7.5, 2.5), (7.5, 7.5), (2.5, 7.5), (5.0, 5.0)
        ]
        self.explore_idx = 0
        self.avoid_sign = 0

    def _collides(self, x: float, y: float, margin: float = 0.25) -> bool:
        if x < margin or x > self.world_size - margin or y < margin or y > self.world_size - margin:
            return True
        for ox, oy, w, h in self.obstacles:
            if (ox - margin) <= x <= (ox + w + margin) and (oy - margin) <= y <= (oy + h + margin):
                return True
        return False

    def move_towards(self, target_x: float, target_y: float) -> float:
        """Move o robô um passo em direção ao alvo com desvio reativo e memória de contorno."""
        dx = target_x - self.robot_pos[0]
        dy = target_y - self.robot_pos[1]
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return 0.0

        base_angle = math.atan2(dy, dx)
        step = min(self.step_size, dist)

        # 1. Tenta caminho direto primeiro
        nx = self.robot_pos[0] + step * math.cos(base_angle)
        ny = self.robot_pos[1] + step * math.sin(base_angle)
        if not self._collides(nx, ny):
            self.avoid_sign = 0
            self.robot_pos = [nx, ny]
            self.robot_theta = base_angle
            self.trajectory.append((nx, ny))
            return math.hypot(target_x - nx, target_y - ny)

        # 2. Mantém sentido consistente de contorno para evitar oscilação em paredes
        pos_offsets = [0.45, 0.9, 1.35, math.pi / 2, 2.0]
        neg_offsets = [-0.45, -0.9, -1.35, -math.pi / 2, -2.0]
        if self.avoid_sign > 0:
            offsets = pos_offsets + neg_offsets
        elif self.avoid_sign < 0:
            offsets = neg_offsets + pos_offsets
        else:
            offsets = [0.45, -0.45, 0.9, -0.9, 1.35, -1.35, math.pi / 2, -math.pi / 2, 2.0, -2.0]

        for offset in offsets:
            ang = base_angle + offset
            nx = self.robot_pos[0] + step * math.cos(ang)
            ny = self.robot_pos[1] + step * math.sin(ang)
            if not self._collides(nx, ny):
                self.avoid_sign = 1 if offset > 0 else -1
                self.robot_pos = [nx, ny]
                self.robot_theta = ang
                self.trajectory.append((nx, ny))
                return math.hypot(target_x - nx, target_y - ny)

        self.collisions += 1
        return dist

    def step_perturbation(self):
        """
        Desloca o alvo uma vez: no passo `at_step`, ou quando o robô chega a `within` metros dele.
        O blackboard não é avisado; só `oracle_invalidation=True` apaga a estimativa antiga.
        """
        self.step_count += 1
        p = self.perturbation
        if not p or self.perturbation_applied:
            return
        obj = next((o for o in self.objects if o["label"] == p["target_label"]), None)
        if obj is None or obj["collected"]:
            return
        if "at_step" in p:
            if self.step_count < p["at_step"]:
                return
            new_pos = p["new_pos"]
        else:
            if math.dist(obj["pos"], self.robot_pos) > p["within"]:
                return
            # Primeiro candidato fora do alcance do sensor, para o salto não ser visto de imediato.
            new_pos = next((c for c in p["candidates"] if math.dist(c, self.robot_pos) > 4.3), p["candidates"][0])
        obj["pos"] = list(new_pos)
        self.perturbation_applied = True
        if self.oracle_invalidation:
            self.known_objects.pop(obj["label"], None)

    def update_perception(self, detections) -> None:
        """Atualiza o mapa semântico (blackboard) com as detecções atuais."""
        detected_labels = {d.label for d in detections}
        for d in detections:
            self.known_objects[d.label] = d.world_pos

        # Se o robô está perto de onde achava que o objeto estava, mas não o vê mais, limpa a memória
        for label, pos in list(self.known_objects.items()):
            dist = math.hypot(pos[0] - self.robot_pos[0], pos[1] - self.robot_pos[1])
            if dist < 1.5 and label not in detected_labels:
                self.known_objects.pop(label, None)

    def check_mission_success(self) -> bool:
        """Estado final exato: entregas certas, na ordem pedida, e nada a mais na garra."""
        to_deliver = [g["object"] for g in self.goals if g["deliver"]]
        to_hold = next((g["object"] for g in self.goals if not g["deliver"]), None)
        return self.delivered == to_deliver and self.holding == to_hold

    def render_frame(self, status_text: str = "", size: int = 640) -> np.ndarray:
        """Renderiza o estado atual do simulador como imagem BGR (OpenCV)."""
        import cv2

        img = np.full((size, size, 3), 245, dtype=np.uint8)
        scale = size / self.world_size

        def to_px(x: float, y: float) -> Tuple[int, int]:
            return int(x * scale), int(size - y * scale)

        # Grade
        for i in range(1, int(self.world_size)):
            p = int(i * scale)
            cv2.line(img, (p, 0), (p, size), (225, 225, 225), 1)
            cv2.line(img, (0, p), (size, p), (225, 225, 225), 1)

        # Base
        bx, by = to_px(*self.base_pos)
        cv2.rectangle(img, (bx - 18, by - 18), (bx + 18, by + 18), (200, 230, 200), -1)
        cv2.putText(img, "BASE", (bx - 18, by + 32), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 120, 40), 1)

        # Obstáculos
        for ox, oy, w, h in self.obstacles:
            p1 = to_px(ox, oy + h)
            p2 = to_px(ox + w, oy)
            cv2.rectangle(img, p1, p2, (70, 70, 80), -1)

        # Trajetória
        if len(self.trajectory) > 1:
            pts = np.array([to_px(x, y) for x, y in self.trajectory], dtype=np.int32)
            cv2.polylines(img, [pts], False, (180, 120, 40), 2)

        # Objetos
        for obj in self.objects:
            if obj["collected"] and not obj["delivered"]:
                continue
            ox, oy = to_px(*obj["pos"])
            color = tuple(obj.get("color", [0, 140, 255]))
            cv2.circle(img, (ox, oy), 12, color, -1)
            cv2.putText(img, obj["label"], (ox - 20, oy - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (30, 30, 30), 1)

        # Robô + alcance visual (FOV)
        rx, ry = to_px(*self.robot_pos)
        cv2.circle(img, (rx, ry), int(4.2 * scale), (210, 225, 240), 1)
        cv2.circle(img, (rx, ry), 14, (200, 70, 30), -1)
        hx = int(rx + 18 * math.cos(self.robot_theta))
        hy = int(ry - 18 * math.sin(self.robot_theta))
        cv2.line(img, (rx, ry), (hx, hy), (255, 255, 255), 2)

        # HUD
        cv2.rectangle(img, (0, 0), (size, 36), (30, 30, 35), -1)
        hud = f"Step: {self.step_count} | Holding: {self.holding or 'None'} | {status_text}"
        cv2.putText(img, hud[:85], (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (240, 240, 240), 1)
        return img

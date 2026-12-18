"""
Módulo de Percepção Visual (YOLO + Sensor de Câmera Simulada).
Suporta dois modos:
- `use_yolo=True`: executa inferência real Ultralytics YOLO (ex.: yolo11n.pt) sobre frames
  de câmera (ou imagens sintéticas/reais associadas aos objetos no campo de visão).
- `use_yolo=False`: modo rápido/simulado baseado no cone de visão (FOV) e distância do robô,
  útil para benchmarks de dezenas de execuções sem gargalo de renderização.

Equivalente ROS 2: Nó `/yolo_perception_node` (subscreve `/camera/image_raw`, publica `/detections`).
"""
from __future__ import annotations
import math
import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np


@dataclass
class Detection:
    label: str
    confidence: float
    world_pos: Tuple[float, float]
    distance: float


class VisualPerception:
    def __init__(self, use_yolo: bool = False, model_path: Optional[str] = None, fov_range: float = 4.2):
        self.use_yolo = use_yolo
        self.fov_range = fov_range
        self.model = None
        self.last_latency_ms: float = 0.0

        if self.use_yolo:
            from ultralytics import YOLO
            weights = model_path or os.getenv("YOLO_MODEL", "yolo11n.pt")
            self.model = YOLO(weights)

    def detect_in_frame(self, frame_bgr: np.ndarray) -> List[Dict]:
        """Executa detecção real com YOLO em um frame OpenCV (BGR)."""
        if self.model is None:
            return []
        t0 = time.perf_counter()
        results = self.model.predict(frame_bgr, verbose=False, conf=0.35)
        self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
        detections = []
        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                detections.append(
                    {
                        "label": r.names[cls_id],
                        "confidence": float(box.conf[0]),
                        "bbox": box.xyxy[0].tolist(),
                    }
                )
        return detections

    def perceive_environment(self, env, frame_bgr: Optional[np.ndarray] = None) -> List[Detection]:
        """
        Retorna objetos detectados no campo de visão atual do robô.
        Se `use_yolo=True` e um frame for fornecido, registra a latência real do YOLO
        e funde as detecções com a projeção espacial da câmera simulada.
        """
        t0 = time.perf_counter()
        yolo_labels = None
        if self.use_yolo and frame_bgr is not None and self.model is not None:
            raw_dets = self.detect_in_frame(frame_bgr)
            yolo_labels = {d["label"]: d["confidence"] for d in raw_dets}

        visible: List[Detection] = []
        rx, ry = env.robot_pos
        for obj in env.objects:
            if obj.get("collected", False):
                continue
            ox, oy = obj["pos"]
            dist = math.hypot(ox - rx, oy - ry)
            if dist <= self.fov_range:
                conf = 0.92
                if yolo_labels is not None and obj["label"] in yolo_labels:
                    conf = yolo_labels[obj["label"]]
                visible.append(
                    Detection(
                        label=obj["label"],
                        confidence=conf,
                        world_pos=(ox, oy),
                        distance=dist,
                    )
                )

        if not self.use_yolo:
            self.last_latency_ms = (time.perf_counter() - t0) * 1000.0

        return visible

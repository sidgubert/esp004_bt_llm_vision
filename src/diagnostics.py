"""
Script reprodutível de diagnósticos complementares (Fase B — Auditoria Experimental):
1. Mede a latência por quadro do YOLO11n (incluindo pré-processamento, inferência e
   pós-processamento NMS) ao longo dos 64 quadros da missão S3_dynamic_perturbation
   com qwen3:1.7b simultaneamente carregado na VRAM de 6 GB -> results/yolo_s3_latency.csv
2. Registra o ensaio de ablação do modo de raciocínio (think=True vs think=False) no
   modelo local Qwen3 no cenário S3 -> results/thinking_ablation.csv
3. Registra o estudo preliminar de escala local no Ollama (qwen3:0.6b, qwen3:1.7b,
   qwen3:4b; 1 execução por cenário S1..S4 = 4 execuções/modelo) com telemetria
   interna do Ollama (tokens gerados, load/prompt/eval duration) e telemetria da GPU
   via nvidia-smi (pstate, potência, clocks e VRAM) -> results/preliminary_scaling.csv
"""
from __future__ import annotations
import json
import os
import subprocess
import time
import cv2
import numpy as np
import ollama
import pandas as pd

from src.schema import BehaviorTreePlan
from src.llm_planner import SYSTEM_PROMPT, create_planner
from src.perception import VisualPerception
from src.simulator import MobileRobotSimulator
from src.bt_builder import compile_behavior_tree
from src.evaluate import evaluate_plan_in_sim


def query_gpu_telemetry() -> dict:
    import re
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=pstate,power.draw,clocks.current.graphics,clocks.current.memory,memory.used,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=3,
        ).strip()
        parts = [p.strip() for p in out.split(",")]
        banner = subprocess.check_output(["nvidia-smi"], text=True, timeout=3)
        m_cap = re.search(r"W\s*/\s*(\d+(?:\.\d+)?)W", banner)
        cap_w = float(m_cap.group(1)) if m_cap else 0.0
        return {
            "gpu_pstate": parts[0],
            "gpu_power_w": round(float(parts[1]), 1),
            "gpu_power_limit_w": cap_w,
            "gpu_clock_gr_mhz": int(float(parts[2])),
            "gpu_clock_mem_mhz": int(float(parts[3])),
            "gpu_mem_used_mib": int(float(parts[4])),
            "gpu_temp_c": round(float(parts[5]), 1),
        }
    except Exception:
        return {
            "gpu_pstate": "N/A",
            "gpu_power_w": 0.0,
            "gpu_power_limit_w": 0.0,
            "gpu_clock_gr_mhz": 0,
            "gpu_clock_mem_mhz": 0,
            "gpu_mem_used_mib": 0,
            "gpu_temp_c": 0.0,
        }


def run_thinking_ablation(host: str, scenarios: list[dict]) -> None:
    print("\n=== 1. Ablação think=True vs think=False (Cenário S3) ===", flush=True)
    sc = [s for s in scenarios if s["id"] == "S3_dynamic_perturbation"][0]
    client = ollama.Client(host=host)
    rows = []

    for model_name in ["qwen3:4b", "qwen3:1.7b"]:
        for think_flag in [True, False]:
            t0 = time.perf_counter()
            think_chars = 0
            content_chunks = []
            timed_out = False
            # Streaming com teto de 130s para registrar duração e volume de pensamento
            stream = client.chat(
                model=model_name,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Instrução da missão: {sc['instruction']}"},
                ],
                format=BehaviorTreePlan.model_json_schema(),
                think=think_flag,
                options={"temperature": 0.1, "num_predict": 1024} if not think_flag else {"temperature": 0.1},
                stream=True,
            )
            eval_count = 0
            for chunk in stream:
                msg = chunk.get("message", {})
                if msg.get("thinking"):
                    think_chars += len(msg["thinking"])
                if msg.get("content"):
                    content_chunks.append(msg["content"])
                if chunk.get("done"):
                    eval_count = int(chunk.get("eval_count", 0) or 0)
                    break
                if (time.perf_counter() - t0) >= 130.0:
                    timed_out = True
                    break
            elapsed_s = time.perf_counter() - t0
            raw = "".join(content_chunks)
            try:
                BehaviorTreePlan.model_validate_json(raw.strip())
                is_valid = 1
            except Exception:
                is_valid = 0
            gpu = query_gpu_telemetry()
            row = {
                "model": model_name,
                "think_enabled": int(think_flag),
                "scenario_id": sc["id"],
                "elapsed_s": round(elapsed_s, 2),
                "timed_out_at_130s": int(timed_out),
                "eval_tokens": eval_count,
                "thinking_chars": think_chars,
                "content_chars": len(raw),
                "valid_bt": is_valid,
                **gpu,
            }
            rows.append(row)
            print(
                f"  [{model_name}] think={think_flag} -> elapsed={elapsed_s:.2f}s, "
                f"timed_out={timed_out}, eval_tokens={eval_count}, think_chars={think_chars}, valid={is_valid}",
                flush=True,
            )

    pd.DataFrame(rows).to_csv("results/thinking_ablation.csv", index=False)
    print("[OK] Salvo results/thinking_ablation.csv", flush=True)


def run_preliminary_scaling(host: str, scenarios: list[dict]) -> None:
    print("\n=== 2. Estudo Preliminar de Escala Local + Telemetria GPU ===", flush=True)
    client = ollama.Client(host=host)
    digests = {}
    try:
        for m in client.list().get("models", []):
            name = m.get("model") or m.get("name")
            digests[name] = (m.get("digest") or "")[:12]
    except Exception:
        pass

    rows = []
    for model_name in ["qwen3:0.6b", "qwen3:1.7b", "qwen3:4b"]:
        for sc in scenarios:
            gpu_before = query_gpu_telemetry()
            t0 = time.perf_counter()
            resp = client.chat(
                model=model_name,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Instrução da missão: {sc['instruction']}"},
                ],
                format=BehaviorTreePlan.model_json_schema(),
                think=False,
                options={"temperature": 0.1, "num_predict": 1024},
            )
            wall_ms = (time.perf_counter() - t0) * 1000.0
            gpu_after = query_gpu_telemetry()

            raw = resp["message"]["content"].strip()
            try:
                plan = BehaviorTreePlan.model_validate_json(raw)
                is_valid = 1
                success, steps, collisions, _ = evaluate_plan_in_sim(plan, sc)
                success = int(success)
            except Exception:
                is_valid = 0
                success, steps, collisions = 0, 180, 0

            load_ms = (resp.get("load_duration", 0) or 0) / 1e6
            prompt_ms = (resp.get("prompt_eval_duration", 0) or 0) / 1e6
            eval_ms = (resp.get("eval_duration", 0) or 0) / 1e6
            eval_count = int(resp.get("eval_count", 0) or 0)
            tok_per_s = (eval_count / (eval_ms / 1000.0)) if eval_ms > 0 else 0.0

            row = {
                "model": model_name,
                "digest_short": digests.get(model_name, ""),
                "scenario_id": sc["id"],
                "valid_bt": is_valid,
                "success": success,
                "steps": steps,
                "collisions": collisions,
                "wall_latency_ms": round(wall_ms, 2),
                "load_duration_ms": round(load_ms, 2),
                "prompt_eval_ms": round(prompt_ms, 2),
                "eval_duration_ms": round(eval_ms, 2),
                "eval_tokens": eval_count,
                "tokens_per_s": round(tok_per_s, 2),
                "pstate_before": gpu_before["gpu_pstate"],
                "pstate_after": gpu_after["gpu_pstate"],
                "power_after_w": gpu_after["gpu_power_w"],
                "clock_gr_after_mhz": gpu_after["gpu_clock_gr_mhz"],
                "vram_after_mib": gpu_after["gpu_mem_used_mib"],
            }
            rows.append(row)
            print(
                f"  [{model_name}] {sc['id']} -> valid={is_valid}, succ={success}, steps={steps}, "
                f"wall={wall_ms:.0f}ms (load={load_ms:.0f}, prompt={prompt_ms:.0f}, eval={eval_ms:.0f}ms, "
                f"tok={eval_count}, {tok_per_s:.1f} tok/s, {gpu_after['gpu_pstate']} {gpu_after['gpu_power_w']}W "
                f"{gpu_after['gpu_clock_gr_mhz']}MHz, VRAM={gpu_after['gpu_mem_used_mib']}MiB)",
                flush=True,
            )

    df = pd.DataFrame(rows)
    df.to_csv("results/preliminary_scaling.csv", index=False)
    print("[OK] Salvo results/preliminary_scaling.csv", flush=True)


def run_yolo_coexistence_s3(host: str, scenarios: list[dict]) -> None:
    print("\n=== 3. Coexistência qwen3:1.7b + YOLO11n no Cenário S3 (64 quadros) ===", flush=True)
    sc = [s for s in scenarios if s["id"] == "S3_dynamic_perturbation"][0]

    # Garante que qwen3:1.7b está residente na VRAM durante toda a execução do YOLO11n
    planner = create_planner("ollama", model="qwen3:1.7b")
    plan_res = planner.generate_plan(sc["instruction"])
    assert plan_res.is_valid and plan_res.plan is not None, f"Falha plano S3: {plan_res.error}"

    env = MobileRobotSimulator(sc)
    perception = VisualPerception(use_yolo=True)
    tree = compile_behavior_tree(plan_res.plan, env)

    # 1 quadro de aquecimento (inicialização de kernels CUDA do PyTorch/Ultralytics)
    warm_frame = env.render_frame(status_text="warmup")
    t_w0 = time.perf_counter()
    _ = perception.model.predict(warm_frame, verbose=False, conf=0.35)
    warmup_ms = (time.perf_counter() - t_w0) * 1000.0
    print(f"  Quadro de aquecimento CUDA (descartado da média): {warmup_ms:.2f} ms", flush=True)

    os.makedirs("media", exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter("media/ESP004_Gubert_Demo.mp4", fourcc, 15.0, (640, 640))

    rows = []
    for step in range(180):
        env.step_perturbation()
        frame = env.render_frame(status_text="ollama:qwen3:1.7b")

        t0 = time.perf_counter()
        results = perception.model.predict(frame, verbose=False, conf=0.35)
        wall_predict_ms = (time.perf_counter() - t0) * 1000.0
        perception.last_latency_ms = wall_predict_ms

        spd = results[0].speed  # dict em ms: preprocess, inference, postprocess
        raw_dets = []
        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                raw_dets.append({"label": r.names[cls_id], "confidence": float(box.conf[0])})

        # Atualiza percepção espacial híbrida idêntica a VisualPerception.perceive_environment
        yolo_labels = {d["label"]: d["confidence"] for d in raw_dets}
        from src.perception import Detection
        import math
        visible = []
        rx, ry = env.robot_pos
        for obj in env.objects:
            if obj.get("collected", False):
                continue
            ox, oy = obj["pos"]
            dist = math.hypot(ox - rx, oy - ry)
            if dist <= perception.fov_range:
                conf = yolo_labels.get(obj["label"], 0.92)
                visible.append(Detection(label=obj["label"], confidence=conf, world_pos=(ox, oy), distance=dist))

        env.update_perception(visible)
        tree.tick()

        frame_out = env.render_frame(status_text=f"ollama | Root={tree.root.status.name}")
        writer.write(frame_out)

        gpu = query_gpu_telemetry() if (step == 0 or step == 34 or env.check_mission_success()) else {}
        rows.append(
            {
                "step": step + 1,
                "wall_predict_ms": round(wall_predict_ms, 3),
                "preprocess_ms": round(float(spd.get("preprocess", 0.0)), 3),
                "inference_ms": round(float(spd.get("inference", 0.0)), 3),
                "postprocess_ms": round(float(spd.get("postprocess", 0.0)), 3),
                "vram_used_mib": gpu.get("gpu_mem_used_mib", None),
            }
        )
        if env.check_mission_success():
            break

    writer.release()
    df = pd.DataFrame(rows)
    df.to_csv("results/yolo_s3_latency.csv", index=False)
    mean_ms = df["wall_predict_ms"].mean()
    std_ms = df["wall_predict_ms"].std(ddof=1)
    med_ms = df["wall_predict_ms"].median()
    print(
        f"  [OK] S3 concluído em {len(df)} quadros! "
        f"YOLO11n wall_predict_ms (pré+inferência+NMS): {mean_ms:.2f} ± {std_ms:.2f} ms (DP amostral, mediana {med_ms:.2f} ms) | "
        f"preprocess={df['preprocess_ms'].mean():.2f}ms, inference={df['inference_ms'].mean():.2f}ms, postprocess={df['postprocess_ms'].mean():.2f}ms",
        flush=True,
    )


if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    with open("config/scenarios.json", "r", encoding="utf-8") as f:
        scenarios = json.load(f)
    run_yolo_coexistence_s3(host, scenarios)
    run_preliminary_scaling(host, scenarios)
    run_thinking_ablation(host, scenarios)

"""
Medições complementares, fora do benchmark (rodar com a GPU livre):
  python -m src.diagnostics latency   partida a frio x a quente, com decomposição do tempo e telemetria -> latency_cold_warm.csv
  python -m src.diagnostics schema    esquema recursivo no SDK google-genai, por parâmetro usado        -> schema_ref.csv
  python -m src.diagnostics yolo      tempo do YOLO11n (4 vistas) com o LLM residente na mesma GPU      -> yolo_latency.csv
"""
from __future__ import annotations
import random
import sys
import time

import pandas as pd
from dotenv import load_dotenv
from pydantic import ValidationError

from src.baseline import hand_written_bt
from src.bt_builder import BTExecutor
from src.evaluate import RESULTS, GpuSampler, unload_models
from src.llm_planner import GeminiPlanner, create_planner, strip_fences
from src.missions import load_missions, make_scenario
from src.perception import VisualPerception
from src.schema import BehaviorTreePlan
from src.simulator import MobileRobotSimulator


def latency(cycles: int = 10, warm_calls: int = 3) -> None:
    """Frio = modelo fora da VRAM (pesos ainda no cache de disco do sistema)."""
    planner, gpu = create_planner("ollama", "qwen3:1.7b"), GpuSampler()
    missions = [m for m in load_missions() if len(m["goals"]) == 1]  # um objeto: saída de tamanho parecido
    rng, rows = random.Random(2027), []
    for cycle in range(cycles):
        unload_models()
        time.sleep(5)  # deixa a GPU voltar ao estado ocioso
        for k, m in enumerate(rng.sample(missions, 1 + warm_calls)):
            t0 = time.time()
            r = planner.generate_plan(m["instruction"], seed=cycle)
            rows.append({"cycle": cycle, "start": "warm" if k else "cold", "mission": m["id"],
                         "latency_ms": round(r.latency_ms, 1), "valid": r.is_valid} | r.stats | gpu.window(t0))
            print(rows[-1], flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "latency_cold_warm.csv", index=False)
    print(df.groupby("start")[["latency_ms", "load", "prompt_eval", "eval", "tokens"]].agg(["median", "min", "max"]).T)


def schema() -> None:
    """Conta falhas e a profundidade da primeira (raiz = 0) em cada forma de passar o esquema à API."""
    path = RESULTS / "schema_ref.csv"
    old = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["via"])
    rows = []
    for m in load_missions():
        for via in {"response_schema", "response_json_schema", "json_schema_required"} - set(old["via"]):
            r = GeminiPlanner(schema_via=via).generate_plan(m["instruction"], seed=0)
            depth, kind = None, ""
            if r.raw_output and not r.is_valid:
                try:
                    BehaviorTreePlan.model_validate_json(strip_fences(r.raw_output))
                except ValidationError as exc:
                    locs = [e["loc"] for e in exc.errors()]
                    depth, kind = min(loc.count("children") for loc in locs), exc.errors()[0]["type"]
            rows.append({"via": via, "mission": m["id"], "answered": bool(r.raw_output), "valid": r.is_valid,
                         "first_error_depth": depth, "error_type": kind, "latency_ms": round(r.latency_ms, 1),
                         "error": (r.error or "")[:300]})
            print(rows[-1], flush=True)
            time.sleep(4)
    df = pd.concat([old, pd.DataFrame(rows)], ignore_index=True)
    df.to_csv(path, index=False)
    print(df.groupby("via")[["answered", "valid"]].sum())


def yolo(frames: int = 200) -> None:
    unload_models()
    create_planner("ollama", "qwen3:1.7b").generate_plan("Pegue o livro.", seed=0)  # deixa o LLM na VRAM
    gpu, perception, rows = GpuSampler(), VisualPerception(use_yolo=True), []
    t0 = time.time()
    for m in load_missions():
        env = MobileRobotSimulator(make_scenario(m, 0))
        executor = BTExecutor(hand_written_bt(m["goals"]), env)
        for _ in range(frames // 20 + 1):
            env.update_perception(perception.perceive_environment(env))
            executor.tick()
            rows.append({"mission": m["id"], "ms_4_views": round(perception.last_latency_ms, 2)})
    df = pd.DataFrame(rows[1:])  # a 1ª chamada inclui a inicialização do CUDA
    df.assign(**gpu.window(t0)).to_csv(RESULTS / "yolo_latency.csv", index=False)
    print(df["ms_4_views"].describe(percentiles=[.05, .5, .95]), gpu.window(t0))


if __name__ == "__main__":
    load_dotenv()
    {"latency": latency, "schema": schema, "yolo": yolo}[sys.argv[1]]()

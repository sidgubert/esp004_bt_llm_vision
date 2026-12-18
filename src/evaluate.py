"""
Script de Avaliação Quantitativa (Requisito R4):
Executa múltiplos cenários e repetições comparando:
  1. Linha de Base (Static BT fixa)
  2. Ollama Local (ex.: qwen3.5:4b)
  3. Gemini Nuvem Gratuita (ex.: gemini-3.8-flash)
  (ou `mock` para teste rápido do pipeline de métricas)

Gera:
  - results/benchmark_raw.csv (dados brutos de cada execução)
  - results/benchmark_summary.csv (média e desvio-padrão por abordagem)
  - results/benchmark_chart.png (gráfico pronto para o artigo IEEE)
"""
from __future__ import annotations
import argparse
import json
import os
from dotenv import load_dotenv
import pandas as pd
import matplotlib.pyplot as plt

from src.llm_planner import create_planner
from src.baseline import get_static_baseline_plan
from src.perception import VisualPerception
from src.simulator import MobileRobotSimulator
from src.bt_builder import compile_behavior_tree


def evaluate_plan_in_sim(plan, scenario: dict, max_steps: int = 180, use_yolo: bool = False):
    env = MobileRobotSimulator(scenario)
    perception = VisualPerception(use_yolo=use_yolo)
    tree = compile_behavior_tree(plan, env)

    for step in range(max_steps):
        env.step_perturbation()
        detections = perception.perceive_environment(env)
        env.update_perception(detections)
        tree.tick()
        if env.check_mission_success():
            return True, step + 1, env.collisions, perception.last_latency_ms

    return False, max_steps, env.collisions, perception.last_latency_ms


def run_benchmark(providers: list[str], runs: int = 3, max_steps: int = 180):
    with open("config/scenarios.json", "r", encoding="utf-8") as f:
        scenarios = json.load(f)

    records = []

    for method in ["baseline_static"] + providers:
        planner = None if method == "baseline_static" else create_planner(provider=method)

        for sc in scenarios:
            for r in range(1, runs + 1):
                if method == "baseline_static":
                    plan = get_static_baseline_plan()
                    is_valid = True
                    plan_latency_ms = 0.0
                    model_label = "static_bt"
                else:
                    res = planner.generate_plan(sc["instruction"])
                    plan = res.plan
                    is_valid = res.is_valid
                    plan_latency_ms = res.latency_ms
                    model_label = f"{res.provider}:{res.model}"

                if is_valid and plan is not None:
                    success, steps, collisions, perc_ms = evaluate_plan_in_sim(plan, sc, max_steps=max_steps)
                else:
                    success, steps, collisions, perc_ms = False, max_steps, 0, 0.0

                records.append(
                    {
                        "method": model_label,
                        "scenario_id": sc["id"],
                        "run": r,
                        "valid_bt": int(is_valid),
                        "success": int(success),
                        "steps": steps,
                        "collisions": collisions,
                        "plan_latency_ms": round(plan_latency_ms, 2),
                        "perception_latency_ms": round(perc_ms, 3),
                    }
                )
                print(
                    f"[{model_label}] {sc['id']} (run {r}/{runs}) -> "
                    f"valid={is_valid}, success={success}, steps={steps}, lat={plan_latency_ms:.1f}ms"
                )

    os.makedirs("results", exist_ok=True)
    df = pd.DataFrame(records)
    df.to_csv("results/benchmark_raw.csv", index=False)

    summary = (
        df.groupby("method")
        .agg(
            valid_bt_pct=("valid_bt", lambda s: round(s.mean() * 100, 1)),
            success_rate_pct=("success", lambda s: round(s.mean() * 100, 1)),
            steps_mean=("steps", lambda s: round(s.mean(), 1)),
            steps_std=("steps", lambda s: round(s.std(ddof=0), 1)),
            latency_ms_mean=("plan_latency_ms", lambda s: round(s.mean(), 1)),
            latency_ms_std=("plan_latency_ms", lambda s: round(s.std(ddof=0), 1)),
        )
        .reset_index()
    )
    summary.to_csv("results/benchmark_summary.csv", index=False)
    print("\n=== RESUMO QUANTITATIVO ===")
    print(summary.to_string(index=False))

    # Gráfico comparativo para o artigo (fonte legível em duas colunas IEEE)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    x = range(len(summary))
    labels = summary["method"].tolist()

    axes[0].bar(x, summary["success_rate_pct"], color=["#7f8c8d", "#2980b9", "#27ae60"][: len(x)])
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=15, fontsize=9)
    axes[0].set_ylim(0, 110)
    axes[0].set_ylabel("Taxa de Sucesso (%)")
    axes[0].set_title("Sucesso na Missão por Abordagem")
    axes[0].grid(axis="y", linestyle="--", alpha=0.5)

    axes[1].bar(x, summary["latency_ms_mean"], yerr=summary["latency_ms_std"], capsize=4, color=["#7f8c8d", "#e67e22", "#8e44ad"][: len(x)])
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, rotation=15, fontsize=9)
    axes[1].set_ylabel("Latência de Planejamento (ms)")
    axes[1].set_title("Tempo de Geração da BT")
    axes[1].grid(axis="y", linestyle="--", alpha=0.5)

    plt.tight_layout()
    plt.savefig("results/benchmark_chart.png", dpi=300)
    print("[GRÁFICO] Salvo em results/benchmark_chart.png")


if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser(description="Benchmark Quantitativo ESP004 (R4)")
    parser.add_argument(
        "--providers",
        nargs="+",
        default=["mock"],
        help="Lista de provedores a comparar com a baseline (ex.: --providers ollama gemini)",
    )
    parser.add_argument("--runs", type=int, default=3, help="Número de repetições por cenário")
    parser.add_argument("--max-steps", type=int, default=180)
    args = parser.parse_args()
    run_benchmark(providers=args.providers, runs=args.runs, max_steps=args.max_steps)

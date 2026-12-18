"""
Gera figuras em Português e Inglês para o artigo IEEE (CROS 2027) a partir dos
dados reais em results/benchmark_raw.csv e results/benchmark_summary.csv, além
de instantâneos da trajetória reativa no cenário S3_dynamic_perturbation.
"""
from __future__ import annotations
import json
import os
import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.llm_planner import create_planner
from src.perception import VisualPerception
from src.simulator import MobileRobotSimulator
from src.bt_builder import compile_behavior_tree


def print_detailed_stats(raw_df: pd.DataFrame) -> None:
    print("=== ESTATÍSTICAS DETALHADAS PARA O ARTIGO ===")
    for method, grp in raw_df.groupby("method"):
        lats = grp["plan_latency_ms"].values
        print(
            f"{method}: valid={grp['valid_bt'].mean()*100:.1f}%, "
            f"succ={grp['success'].mean()*100:.1f}%, "
            f"steps={grp['steps'].mean():.1f}±{grp['steps'].std(ddof=1):.1f}, "
            f"lat_mean={lats.mean():.1f}±{lats.std(ddof=1):.1f} ms, "
            f"lat_median={np.median(lats):.1f} ms, min={lats.min():.1f}, max={lats.max():.1f}, "
            f"collisions_total={grp['collisions'].sum()}"
        )
    ollama_df = raw_df[raw_df["method"] == "ollama:qwen3:1.7b"].reset_index(drop=True)
    cold = ollama_df.iloc[:9]["plan_latency_ms"]
    warm = ollama_df.iloc[9:]["plan_latency_ms"]
    print(f"Ollama runs 1-9 (transição GPU): {cold.mean():.1f} ± {cold.std(ddof=1):.1f} ms")
    print(f"Ollama runs 10-20 (regime permanente): {warm.mean():.1f} ± {warm.std(ddof=1):.1f} ms (mediana {np.median(warm):.1f} ms)")

    gem_df = raw_df[(raw_df["method"] == "gemini:gemini-3.5-flash-lite") & (raw_df["valid_bt"] == 1)]
    print(f"Gemini runs válidas (19/20): lat_mean={gem_df['plan_latency_ms'].mean():.1f} ms, mediana={np.median(gem_df['plan_latency_ms']):.1f} ms")


def make_benchmark_figure(raw_df: pd.DataFrame, summary_df: pd.DataFrame, lang: str, out_path: str) -> None:
    order = ["static_bt", "ollama:qwen3:1.7b", "gemini:gemini-3.5-flash-lite"]
    if lang == "pt":
        labels = ["Baseline\nEstática", "Ollama Local\n(Qwen3-1.7B)", "Gemini Nuvem\n(3.5 Flash-Lite)"]
        ylabel_left = "Taxa de Sucesso (%)"
        title_left = "(a) Taxa de Sucesso na Missão (20 execuções)"
        ylabel_right = "Latência de Planejamento (s)"
        title_right = "(b) Latência de Geração da BT"
        legend_runs = "Execuções individuais"
    else:
        labels = ["Static\nBaseline", "Local Ollama\n(Qwen3-1.7B)", "Cloud Gemini\n(3.5 Flash-Lite)"]
        ylabel_left = "Mission Success Rate (%)"
        title_left = "(a) Mission Success Rate (20 runs)"
        ylabel_right = "Planning Latency (s)"
        title_right = "(b) BT Generation Latency"
        legend_runs = "Individual runs"

    sub = summary_df.set_index("method").loc[order].reset_index()

    plt.rcParams.update({"font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9})
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.75))
    colors = ["#7f8c8d", "#1f77b4", "#2ca02c"]
    x = np.arange(len(order))

    # Painel (a): Taxa de sucesso
    # IC de 95% de Wilson para a proporção de sucesso (n = 20 por abordagem)
    z = 1.96
    ci_lo, ci_hi = [], []
    for m in order:
        s = raw_df[raw_df["method"] == m]["success"]
        k, n = int(s.sum()), len(s)
        ph = k / n
        d = 1 + z * z / n
        c = (ph + z * z / (2 * n)) / d
        h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
        ci_lo.append(100 * (ph - (c - h)))
        ci_hi.append(100 * ((c + h) - ph))
    bars = axes[0].bar(
        x, sub["success_rate_pct"], width=0.55, color=colors, edgecolor="#2c3e50", linewidth=0.7,
        yerr=np.vstack([ci_lo, ci_hi]), capsize=4, error_kw={"elinewidth": 1.0},
    )
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, fontsize=8.5)
    axes[0].set_ylim(0, 115)
    axes[0].set_ylabel(ylabel_left)
    axes[0].set_title(title_left)
    axes[0].grid(axis="y", linestyle="--", alpha=0.45)
    for bar, val in zip(bars, sub["success_rate_pct"]):
        txt = f"{val:.1f}%".replace(".", ",") if lang == "pt" else f"{val:.1f}%"
        axes[0].text(
            bar.get_x() + bar.get_width() / 2.0,
            val / 2.0,
            txt,
            ha="center",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color="white",
        )

    # Painel (b): Latência em segundos (média ± DP + pontos reais)
    means_s = sub["latency_ms_mean"].values / 1000.0
    # DP amostral (ddof=1) calculado a partir dos dados brutos
    stds_s = np.array([
        raw_df[raw_df["method"] == m]["plan_latency_ms"].std(ddof=1) / 1000.0 for m in order
    ])
    yerr_asym = np.vstack([np.minimum(means_s, stds_s), stds_s])
    axes[1].bar(
        x,
        means_s,
        yerr=yerr_asym,
        capsize=4,
        width=0.55,
        color=colors,
        alpha=0.75,
        edgecolor="#2c3e50",
        linewidth=0.7,
        error_kw={"elinewidth": 1.0},
    )
    rng = np.random.default_rng(42)
    for idx, m_key in enumerate(order):
        pts_s = raw_df[raw_df["method"] == m_key]["plan_latency_ms"].values / 1000.0
        jitter = rng.uniform(-0.11, 0.11, size=len(pts_s))
        axes[1].scatter(
            np.full(len(pts_s), idx) + jitter,
            pts_s,
            s=14,
            color="#111111",
            alpha=0.65,
            zorder=4,
            label=legend_runs if idx == 1 else None,
        )

    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, fontsize=8.5)
    axes[1].set_ylim(0, 53)
    axes[1].set_ylabel(ylabel_right)
    axes[1].set_title(title_right)
    axes[1].grid(axis="y", linestyle="--", alpha=0.45)
    axes[1].legend(loc="upper left", fontsize=7.8, framealpha=0.9)

    plt.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Salvo: {out_path}")


def make_s3_trajectory_figure(lang: str, out_path: str) -> None:
    with open("config/scenarios.json", "r", encoding="utf-8") as f:
        scenarios = {s["id"]: s for s in json.load(f)}
    sc = scenarios["S3_dynamic_perturbation"]

    plan = create_planner("mock").generate_plan(sc["instruction"]).plan
    env = MobileRobotSimulator(sc)
    perc = VisualPerception(use_yolo=False)
    tree = compile_behavior_tree(plan, env)

    frame_before = None
    frame_after = None
    for step in range(180):
        env.step_perturbation()
        dets = perc.perceive_environment(env)
        env.update_perception(dets)
        tree.tick()
        if step + 1 == 34:
            status = "Passo 34: antes da perturbacao" if lang == "pt" else "Step 34: before perturbation"
            frame_before = cv2.cvtColor(env.render_frame(status_text=status), cv2.COLOR_BGR2RGB)
        if env.check_mission_success():
            status = f"Passo {step+1}: coleta concluida" if lang == "pt" else f"Step {step+1}: collection completed"
            frame_after = cv2.cvtColor(env.render_frame(status_text=status), cv2.COLOR_BGR2RGB)
            break

    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.35))
    if lang == "pt":
        t1 = "(a) Passo 34 — Alvo em (6,5; 7,0) antes do deslocamento"
        t2 = "(b) Passo 64 — Re-detecção e coleta em (2,5; 8,0)"
    else:
        t1 = "(a) Step 34 — Target at (6.5, 7.0) prior to shift"
        t2 = "(b) Step 64 — Re-detection and pickup at (2.5, 8.0)"

    axes[0].imshow(frame_before)
    axes[0].set_title(t1, fontsize=8.8)
    axes[0].axis("off")

    axes[1].imshow(frame_after)
    axes[1].set_title(t2, fontsize=8.8)
    axes[1].axis("off")

    plt.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"[OK] Salvo: {out_path}")


if __name__ == "__main__":
    os.makedirs("paper/figures", exist_ok=True)
    raw = pd.read_csv("results/benchmark_raw.csv")
    summ = pd.read_csv("results/benchmark_summary.csv")
    print_detailed_stats(raw)
    make_benchmark_figure(raw, summ, "pt", "paper/figures/benchmark_pt.pdf")
    make_benchmark_figure(raw, summ, "en", "paper/figures/benchmark_en.pdf")
    make_s3_trajectory_figure("pt", "paper/figures/sim_s3_pt.png")
    make_s3_trajectory_figure("en", "paper/figures/sim_s3_en.png")

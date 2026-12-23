"""
Figuras do artigo (PT e EN), a partir de results/ e do simulador:
  python -m paper.generate_figures
Tamanhos em polegadas reais da coluna IEEE (3,5 pol), para a fonte sair com 8 pt no papel.
"""
from __future__ import annotations
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Circle, Rectangle

from src.baseline import hand_written_bt
from src.bt_builder import BTExecutor, LinearExecutor, Status
from src.evaluate import RESULTS
from src.missions import load_missions, make_scenario
from src.perception import VisualPerception
from src.render import render_view
from src.schema import LinearPlan
from src.simulator import MobileRobotSimulator

INK, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
BLUE, ORANGE = "#257de0", "#f47230"
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Liberation Serif", "DejaVu Serif"], "font.size": 8,
    "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK, "axes.edgecolor": MUTED,
    "axes.linewidth": 0.6, "pdf.fonttype": 42, "mathtext.fontset": "stix"})

MISSION, SEED = "P2", 1
METHODS = ["hand_bt", "bt_gemini", "bt_4b", "bt_1.7b", "linear_4b", "linear_replan", "linear_1.7b"]
TXT = {
    "en": {"cam": "(a) Front camera, YOLO11n boxes", "map": "(b) Target displaced on approach", "bt": "BT", "lin": "Linear plan",
           "old": "old", "new": "new", "base": "base", "nominal": "Nominal", "perturbed": "Target displaced",
           "x": "Mission success (%)", "geo": "(a) Geometric sensor", "yolo": "(b) YOLO11n",
           "names": {"hand_bt": "Hand-written BT", "bt_gemini": "BT, Gemini", "bt_4b": "BT, Qwen3 4B",
                     "bt_1.7b": "BT, Qwen3 1.7B", "linear_4b": "Linear, 4B", "linear_replan": "Linear + replan, 1.7B", "linear_1.7b": "Linear, 1.7B"}},
    "pt": {"cam": "(a) Câmera frontal, YOLO11n", "map": "(b) Alvo deslocado na aproximação", "bt": "BT", "lin": "Plano linear",
           "old": "antes", "new": "depois", "base": "base", "nominal": "Nominal", "perturbed": "Alvo deslocado",
           "x": "Sucesso na missão (%)", "geo": "(a) Sensor geométrico", "yolo": "(b) YOLO11n",
           "names": {"hand_bt": "BT manual", "bt_gemini": "BT, Gemini", "bt_4b": "BT, Qwen3 4B",
                     "bt_1.7b": "BT, Qwen3 1,7B", "linear_4b": "Linear, 4B", "linear_replan": "Linear + replan., 1,7B", "linear_1.7b": "Linear, 1,7B"}},
}


def save(fig, name: str) -> None:
    fig.savefig(f"paper/figures/{name}.pdf", dpi=300)
    plt.close(fig)
    print("[OK]", name)


def linear_from(goals: list[dict]) -> LinearPlan:
    steps = [{"action": a, "target": None if a == "ReturnToBase" else g["object"]} for g in goals
             for a in ("ExploreEnvironment", "MoveToObject", "PickObject", *(("ReturnToBase", "DropObject") if g["deliver"] else ()))]
    return LinearPlan.model_validate({"goals": [{"mention": g["object"]} | g for g in goals], "steps": steps})


def run(plan, executor_cls, scenario, perception, grab=None):
    env, status = MobileRobotSimulator(scenario), Status.RUNNING
    old, new, view = list(env.objects[0]["pos"]), None, None
    executor = executor_cls(plan, env)
    for _ in range(400):
        env.step_perturbation()
        if env.perturbation_applied and new is None:
            new = list(env.objects[0]["pos"])
        env.update_perception(perception.perceive_environment(env))
        if grab and view is None and not env.perturbation_applied and grab(env):
            view = render_view(env, env.robot_theta, np.random.default_rng(0))[0]
        status = executor.tick()
        if status != Status.RUNNING:
            break
    return env, old, new, view, status


def fig_execution(lang: str, cache: dict) -> None:
    t = TXT[lang]
    if not cache:
        m = next(m for m in load_missions() if m["id"] == MISSION)
        sc, perc = make_scenario(m, SEED, True), VisualPerception(use_yolo=True)
        near = lambda env: math.dist(env.robot_pos, env.objects[0]["pos"]) < 3.0
        cache["bt"] = run(hand_written_bt(m["goals"]), BTExecutor, sc, perc, near)
        cache["lin"] = run(linear_from(m["goals"]), LinearExecutor, sc, perc)
        cache["boxes"] = perc.model.predict(cache["bt"][3], verbose=False, conf=0.35)[0]
    (env, old, new, view, _), (lin, *_) = cache["bt"], cache["lin"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.5, 1.95), gridspec_kw={"wspace": 0.06})
    a.imshow(view[150:590, 100:540, ::-1])
    for i, box in enumerate(cache["boxes"].boxes):
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        a.add_patch(Rectangle((x1 - 100, y1 - 150), x2 - x1, y2 - y1, fill=False, ec=ORANGE, lw=1.4))
        a.text(x1 - 100, y2 - 112 if i % 2 else y1 - 158, f"{cache['boxes'].names[int(box.cls[0])]} {float(box.conf[0]):.2f}", fontsize=8,
               bbox={"fc": "white", "ec": "none", "pad": 0.8, "alpha": .85})
    a.set_xlim(0, 440), a.set_ylim(440, 0), a.set_xticks([]), a.set_yticks([])
    a.set_title(t["cam"])

    for x, y, w, h in env.obstacles:
        b.add_patch(Rectangle((x, y), w, h, fc="#8a8a8a", ec="none"))
    b.plot(*zip(*env.trajectory), color=BLUE, lw=1.4, label=t["bt"])
    b.plot(*zip(*lin.trajectory), color=ORANGE, lw=1.4, ls=(0, (3, 1.5)), label=t["lin"])
    b.plot(*lin.trajectory[-1], "X", color=ORANGE, ms=7, mec="white", mew=.6)
    b.add_patch(Circle(old, .28, fc="white", ec=INK, lw=1, ls="--"))
    b.add_patch(Circle(new, .28, fc=INK, ec="white", lw=.6))
    b.annotate(t["old"], old, (0, 6), textcoords="offset points", ha="center")
    b.annotate(t["new"], new, (5, 6), textcoords="offset points", ha="right")
    b.add_patch(Rectangle((.7, .7), .6, .6, fc="none", ec=INK, lw=.8))
    b.annotate(t["base"], (1.4, .55), fontsize=8)
    b.set_xlim(0, 10), b.set_ylim(0, 10), b.set_aspect("equal"), b.set_xticks([]), b.set_yticks([])
    b.legend(loc="lower right", frameon=False, handlelength=1.6, borderpad=.1, labelspacing=.2)
    b.set_title(t["map"])
    fig.subplots_adjust(left=.01, right=.99, top=.89, bottom=.02)
    save(fig, f"execution_{lang}")


def fig_success(lang: str) -> None:
    t, s = TXT[lang], pd.read_csv(RESULTS / "summary_success.csv")
    s = s[~s["oracle"]].set_index(["sensor", "perturbed", "method"])
    fig, axes = plt.subplots(1, 2, figsize=(3.5, 2.25), sharey=True, gridspec_kw={"wspace": .08})
    for ax, sensor in zip(axes, ("geo", "yolo")):
        for i, method in enumerate(METHODS[::-1]):
            for perturbed, color, dy, marker in ((False, BLUE, .17, "o"), (True, ORANGE, -.17, "s")):
                if (sensor, perturbed, method) not in s.index:
                    continue
                r = s.loc[(sensor, perturbed, method)]
                ax.plot([r["ci_lo"], r["ci_hi"]], [i + dy] * 2, color=color, lw=1.2, solid_capstyle="round")
                ax.plot(r["success_pct"], i + dy, marker, color=color, ms=5, mec="white", mew=.6,
                        label=t["perturbed" if perturbed else "nominal"] if i == 0 else None)
        ax.set_xlim(-4, 104), ax.set_xticks([0, 50, 100]), ax.set_ylim(-.6, len(METHODS) - .4)
        ax.set_yticks(range(len(METHODS)), [t["names"][m] for m in METHODS[::-1]])
        ax.grid(axis="x", color=GRID, lw=.6), ax.set_axisbelow(True), ax.tick_params(length=0)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.set_title(t[sensor])
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(.6, -.02), handletextpad=.2)
    fig.supxlabel(t["x"], x=.62, y=.085, fontsize=8)
    fig.subplots_adjust(left=.335, right=.985, top=.91, bottom=.25)
    save(fig, f"success_{lang}")


if __name__ == "__main__":
    cache: dict = {}
    for lang in ("en", "pt"):
        fig_execution(lang, cache)
        fig_success(lang)

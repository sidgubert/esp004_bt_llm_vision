"""
Benchmark em etapas independentes, todas retomáveis (o que já está em results/ não é refeito):
  python -m src.evaluate plan --planners bt_1.7b linear_1.7b ...   gera os planos (LLM)   -> plans.jsonl
  python -m src.evaluate simulate --sensor geo                      executa os planos      -> episodes_geo.csv
  python -m src.evaluate simulate --sensor yolo --methods hand_bt bt_1.7b linear_1.7b      -> episodes_yolo.csv
  python -m src.evaluate replan                                     linear + novo plano    -> replans.jsonl
  python -m src.evaluate summary                                    tabelas do artigo      -> summary*.csv
Cada (missão, semente) tem um único layout, o mesmo para todos os métodos e sensores.
"""
from __future__ import annotations
import argparse
import json
import math
import os
import random
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv

from src.baseline import hand_written_bt, static_bt
from src.bt_builder import BTExecutor, LinearExecutor, Status
from src.llm_planner import create_planner, strip_fences
from src.missions import load_missions, make_scenario
from src.perception import VisualPerception
from src.schema import BehaviorTreePlan, BTNodeSpec, LinearPlan, SummaryTreePlan, goals_of
from src.simulator import MobileRobotSimulator

RESULTS = Path("results")
MAX_STEPS = 400
MAX_REPLANS = 3
MAX_CRASHES = 10
PLANNERS = {
    "bt_1.7b": ("ollama", "qwen3:1.7b", "bt"),
    "linear_1.7b": ("ollama", "qwen3:1.7b", "linear"),
    "nogoals_1.7b": ("ollama", "qwen3:1.7b", "nogoals"),
    "free_1.7b": ("ollama", "qwen3:1.7b", "free"),
    "think_1.7b": ("ollama", "qwen3:1.7b", "think"),
    "bt_0.6b": ("ollama", "qwen3:0.6b", "bt"),
    "bt_4b": ("ollama", "qwen3:4b", "bt"),
    "linear_4b": ("ollama", "qwen3:4b", "linear"),
    "nogoals_4b": ("ollama", "qwen3:4b", "nogoals"),
    "bt_llama_1b": ("ollama", "llama3.2:1b", "bt"),
    "bt_granite_2b": ("ollama", "granite3.3:2b", "bt"),
    "bt_gemini": ("gemini", "gemini-3.5-flash-lite", "bt"),
}


class GpuSampler(threading.Thread):
    """Amostra a GPU a cada 0,25 s; `window(t0)` devolve as médias desde t0."""

    def __init__(self):
        super().__init__(daemon=True)
        import pynvml
        self.nv = pynvml
        pynvml.nvmlInit()
        self.h = pynvml.nvmlDeviceGetHandleByIndex(0)
        self.samples: list[tuple] = []
        self.start()

    def run(self):
        nv, h = self.nv, self.h
        while True:
            self.samples.append((time.time(), nv.nvmlDeviceGetPowerUsage(h) / 1000,
                                 nv.nvmlDeviceGetClockInfo(h, nv.NVML_CLOCK_GRAPHICS),
                                 nv.nvmlDeviceGetClockInfo(h, nv.NVML_CLOCK_MEM),
                                 nv.nvmlDeviceGetTemperature(h, nv.NVML_TEMPERATURE_GPU),
                                 nv.nvmlDeviceGetMemoryInfo(h).used / 2**20))
            time.sleep(0.25)

    def window(self, t0: float) -> dict:
        rows = [s for s in self.samples if s[0] >= t0] or self.samples[-1:]
        _, power, clock, mem_clock, temp, mem = np.mean(rows, axis=0)
        return {"gpu_w": round(power, 1), "gpu_mhz": round(clock), "gpu_mem_mhz": round(mem_clock), "gpu_c": round(temp, 1), "gpu_mib": round(mem),
                "gpu_cap_w": self.nv.nvmlDeviceGetEnforcedPowerLimit(self.h) / 1000}


def unload_models(host: str | None = None) -> None:
    """Esvazia a VRAM: com outro modelo residente, o Ollama põe parte das camadas na CPU."""
    import ollama
    client = ollama.Client(host=host or os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    for m in client.ps().models:
        client.generate(model=m.model, prompt="", keep_alive=0)
    while client.ps().models:
        time.sleep(0.2)


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


# --- 1. Planejamento ---

def call_planner(planner, instruction: str, seed: int):
    """Repete a chamada local que volta sem estatísticas: queda do servidor não é erro de planejamento."""
    for crashes in range(MAX_CRASHES + 1):
        t0 = time.time()
        res = planner.generate_plan(instruction, seed=seed)
        if planner.provider_name != "ollama" or res.stats:
            return res, crashes, t0
    raise RuntimeError(f"{planner.model_name}: {res.error}")


def stage_plan(names: list[str], seeds: int, missions_path: str, out: Path, pause: float) -> None:
    missions = load_missions(missions_path)
    done = {(r["planner"], r["mission"], r["seed"]) for r in read_jsonl(out)}
    gpu = GpuSampler()
    by_model: dict[tuple, list] = {}
    for n in names:
        by_model.setdefault(PLANNERS[n][:2], []).append(n)
    # Um modelo por vez (os três não cabem juntos na VRAM); ordem aleatória de missão, semente e modo dentro dele.
    for (provider, model), group in by_model.items():
        tasks = [(n, m, s) for n in group for m in missions for s in range(seeds) if (n, m["id"], s) not in done]
        random.Random(2027).shuffle(tasks)
        if provider == "ollama" and tasks:
            unload_models()
            create_planner(provider, model).generate_plan("aquecimento", seed=0)  # partida a frio medida em diagnostics
        for i, (name, m, seed) in enumerate(tasks):
            res, crashes, t0 = call_planner(create_planner(provider, model, PLANNERS[name][2]), m["instruction"], seed)
            rec = {"planner": name, "mission": m["id"], "type": m["type"], "seed": seed, "t": round(t0, 2),
                   "valid": res.is_valid, "latency_ms": round(res.latency_ms, 1), "error": res.error,
                   "stats": res.stats | (gpu.window(t0) | {"server_crashes": crashes} if provider == "ollama" else {}), "raw": res.raw_output}
            with out.open("a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"{i + 1}/{len(tasks)} {name} {m['id']} s{seed} valid={res.is_valid} {res.latency_ms / 1000:.1f}s", flush=True)
            if provider == "gemini":
                time.sleep(pause)


# --- 2. Simulação ---

def parse_plan(name: str, raw: str):
    """No modo livre, monta a árvore sem nenhuma verificação; nos demais, exige o esquema."""
    text = strip_fences(raw)
    if name.startswith("linear"):
        return LinearPlan.model_validate_json(text)
    if name.startswith("nogoals"):
        return SummaryTreePlan.model_validate_json(text)
    if not name.startswith("free"):
        return BehaviorTreePlan.model_validate_json(text)

    def build(d: dict) -> BTNodeSpec:
        return BTNodeSpec.model_construct(
            name=str(d.get("name")), type=d["type"], primitive=d.get("primitive"), target=d.get("target"),
            children=[build(c) for c in d.get("children") or []])
    return BehaviorTreePlan.model_construct(goals=[], root=build(json.loads(text)["root"]))


def plan_signature(plan) -> str:
    """Estrutura do plano sem nomes nem resumo: planos de mesma assinatura se comportam igual."""
    if isinstance(plan, LinearPlan):
        return "L:" + ">".join(f"{s.action}({s.target})" for s in plan.steps)

    def sig(n) -> str:
        if n.type in ("Sequence", "Selector"):
            return f"{n.type[:3]}[{','.join(sig(c) for c in n.children)}]"
        return f"{n.primitive}({n.target})"
    return sig(plan.root)


def plan_error(plan, goals: list[dict]) -> str:
    """Tipo do erro de planejamento ('' se o plano persegue o objetivo certo)."""
    got = goals_of(plan.leaves())
    if got == goals:
        return ""
    want_o, got_o = [g["object"] for g in goals], [g["object"] for g in got]
    if sorted(map(str, want_o)) != sorted(map(str, got_o)):
        return "wrong_object"
    return "wrong_order" if want_o != got_o else "wrong_return"


def raw_goals(raw: str) -> list[dict] | None:
    """Objetivos que o texto cru persegue, sem validar: mostra se a rejeição descartou um plano certo."""
    def leaves(n: dict) -> list[tuple]:
        return [x for c in n.get("children") or [] for x in leaves(c)] or [(n.get("primitive"), n.get("target"))]
    try:
        d = json.loads(strip_fences(raw))
        return goals_of([(s["action"], s.get("target")) for s in d["steps"]] if "steps" in d else leaves(d["root"]))
    except (ValueError, KeyError):
        return None


def _visible(env, obj) -> bool:
    from src.render import _ray_boxes
    d = np.array(obj["pos"]) - env.robot_pos
    z, _ = _ray_boxes(np.array(env.robot_pos), d[None], env.obstacles)
    return bool(z[0] >= 1.0)


def run_episode(plan, scenario: dict, perception, oracle: bool = False, replan=None, det_log: dict | None = None) -> dict:
    """`replan(progresso, falha)` devolve um novo LinearPlan (ou None) quando o plano linear falha."""
    env = MobileRobotSimulator(scenario, oracle_invalidation=oracle)
    make = LinearExecutor if isinstance(plan, LinearPlan) else BTExecutor
    out = {"success": False, "crash": "", "replans": 0}
    perc_ms, step = [], 0
    try:
        executor = make(plan, env)
        for step in range(1, MAX_STEPS + 1):
            env.step_perturbation()
            detections = perception.perceive_environment(env)
            perc_ms.append(perception.last_latency_ms)
            if det_log is not None:
                found = {d.label for d in detections}
                for obj in env.objects:
                    dist = math.dist(obj["pos"], env.robot_pos)
                    if not obj["collected"] and 0.3 < dist <= perception.fov_range and _visible(env, obj):
                        c = det_log.setdefault((obj["label"], math.ceil(dist * 2) / 2), [0, 0])
                        c[0] += 1
                        c[1] += obj["label"] in found
                fp = det_log.setdefault(("_false_labels", 0), [0, 0])
                fp[0] += 1
                fp[1] += len(found - {o["label"] for o in env.objects})
            env.update_perception(detections)
            status = executor.tick()
            if status == Status.SUCCESS:
                break
            if status == Status.FAILURE:
                if replan is None or out["replans"] >= MAX_REPLANS:
                    break
                out["replans"] += 1
                new = replan(env, executor.current)
                if new is None:
                    break
                executor = LinearExecutor(new, env)
    except Exception as exc:  # só o modo livre chega aqui: árvore que não compila ou quebra em execução
        out["crash"] = f"{type(exc).__name__}: {exc}"[:120]
    out |= {"success": not out["crash"] and env.check_mission_success(), "steps": step, "collisions": env.collisions,
            "moved": len(env.trajectory) > 1, "perturbation_applied": env.perturbation_applied,
            "perception_ms": round(float(np.mean(perc_ms)), 2) if perc_ms else 0.0}
    return out


_MODEL = None


def _simulate(job: dict) -> tuple[dict, dict]:
    global _MODEL
    yolo = job["sensor"] == "yolo"
    if yolo and _MODEL is None:
        from ultralytics import YOLO
        _MODEL = YOLO("yolo11n.pt")
    perception = VisualPerception(use_yolo=yolo, model=_MODEL, seed=job["seed"])
    mission = job["mission"]
    try:
        plan = job["plan"] or parse_plan(job["method"], job["raw"])
    except Exception as exc:
        res = {"success": False, "crash": f"parse: {type(exc).__name__}", "replans": 0, "steps": 0, "collisions": 0,
               "moved": False, "perturbation_applied": False, "perception_ms": 0.0}
        return job["key"] | res | {"plan_error": "invalid"}, {}
    log: dict = {}
    res = run_episode(plan, make_scenario(mission, job["seed"], job["perturbed"]), perception,
                      oracle=job["oracle"], det_log=log if yolo else None)
    return job["key"] | res | {"plan_error": plan_error(plan, mission["goals"])}, log


def stage_simulate(sensor: str, methods: list[str], seeds: int, workers: int, oracle: bool) -> None:
    missions = {m["id"]: m for m in load_missions()}
    plans = {(r["planner"], r["mission"], r["seed"]): r for r in read_jsonl(RESULTS / "plans.jsonl")}
    jobs, copies = {}, []
    for method in methods:
        for m in missions.values():
            for seed in range(seeds):
                rec = plans.get((method, m["id"], seed))
                plan = {"hand_bt": lambda: hand_written_bt(m["goals"]), "static_bt": static_bt}.get(method, lambda: None)()
                if plan is None and rec is None:
                    continue
                raw = None if plan else rec["raw"]
                try:
                    sig = plan_signature(plan or parse_plan(method, raw))
                except Exception:
                    sig = f"invalid:{method}:{raw}"
                for perturbed in (False, True):
                    key = {"method": method, "mission": m["id"], "type": m["type"], "seed": seed, "sensor": sensor,
                           "oracle": oracle, "perturbed": perturbed}
                    # Plano de mesma assinatura no mesmo layout dá o mesmo episódio: simula uma vez só.
                    uid = (sig, m["id"], seed, perturbed)
                    jobs.setdefault(uid, {"method": method, "mission": m, "seed": seed, "perturbed": perturbed, "raw": raw,
                                          "plan": plan, "sensor": sensor, "oracle": oracle, "key": {}})
                    copies.append((uid, key))
    print(f"{len(copies)} episódios, {len(jobs)} distintos", flush=True)
    t0, done, dets = time.time(), {}, {}
    with ProcessPoolExecutor(workers) as pool:
        for i, (uid, (row, log)) in enumerate(zip(jobs, pool.map(_simulate, jobs.values())), 1):
            done[uid] = row
            for k, (n, d) in log.items():
                c = dets.setdefault(k, [0, 0])
                c[0] += n
                c[1] += d
            if i % 25 == 0:
                print(f"{i}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    tag = sensor + ("_oracle" if oracle else "")
    pd.DataFrame([key | done[uid] for uid, key in copies]).to_csv(RESULTS / f"episodes_{tag}.csv", index=False)
    if dets:
        pd.DataFrame([{"label": k[0], "dist_max_m": k[1], "visible": n, "detected": d} for k, (n, d) in sorted(dets.items())]
                     ).to_csv(RESULTS / "yolo_detections.csv", index=False)
    print(f"[OK] episodes_{tag}.csv em {time.time() - t0:.0f}s")


# --- 3. Plano linear com replanejamento ---

def stage_replan(seeds: int, sensor: str) -> None:
    missions = {m["id"]: m for m in load_missions()}
    plans = {(r["planner"], r["mission"], r["seed"]): r for r in read_jsonl(RESULTS / "plans.jsonl")}
    planner = create_planner("ollama", "qwen3:1.7b", "linear")
    out = RESULTS / f"replans_{sensor}.jsonl"
    done = {(r["mission"], r["seed"], r["perturbed"]) for r in read_jsonl(out)}
    tasks = [(m, s, p) for m in missions for s in range(seeds) for p in (False, True) if (m, s, p) not in done]
    random.Random(2027).shuffle(tasks)
    perception_model = VisualPerception(use_yolo=True).model if sensor == "yolo" else None
    planner.generate_plan("aquecimento", seed=0)
    for i, (mid, seed, perturbed) in enumerate(tasks):
        m, rec = missions[mid], plans[("linear_1.7b", mid, seed)]
        calls: list[float] = []

        def replan(env, failed: str):
            state = (f"{m['instruction']}\nSITUAÇÃO ATUAL: objetos já entregues na base: {env.delivered or 'nenhum'}; "
                     f"na garra: {env.holding or 'nada'}; a ação {failed} falhou. "
                     "Gere um novo plano só com o que falta para completar a missão.")
            res, *_ = call_planner(planner, state, seed)
            calls.append(round(res.latency_ms, 1))
            return res.plan

        row = {"method": "linear_replan", "mission": mid, "type": m["type"], "seed": seed, "sensor": sensor,
               "oracle": False, "perturbed": perturbed}
        perception = VisualPerception(use_yolo=sensor == "yolo", model=perception_model, seed=seed)
        try:
            plan = parse_plan("linear", rec["raw"])
            row |= run_episode(plan, make_scenario(m, seed, perturbed), perception, replan=replan)
            row["plan_error"] = plan_error(plan, m["goals"])
        except ValueError:
            row |= {"success": False, "crash": "parse", "replans": 0, "steps": 0, "collisions": 0, "plan_error": "invalid"}
        row["replan_ms"] = calls
        with out.open("a") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=bool) + "\n")
        if i % 20 == 0:
            print(f"{i + 1}/{len(tasks)}", flush=True)


# --- 4. Tabelas ---

def cluster_ci(df: pd.DataFrame, col: str = "success", n: int = 10000) -> tuple[float, float]:
    """IC de 95% por bootstrap que reamostra missões: repetições da mesma instrução não são independentes."""
    means = df.groupby("mission")[col].mean().to_numpy()
    draws = np.random.default_rng(0).choice(means, (n, len(means))).mean(1)
    return tuple(np.percentile(draws, [2.5, 97.5]).round(3))


def load_episodes() -> pd.DataFrame:
    parts = [pd.read_csv(p) for p in sorted(RESULTS.glob("episodes_*.csv"))]
    parts += [pd.DataFrame(read_jsonl(p)) for p in sorted(RESULTS.glob("replans_*.jsonl"))]
    return pd.concat(parts, ignore_index=True)


def stage_summary() -> None:
    ep = load_episodes()
    rows = []
    for key, g in ep.groupby(["sensor", "oracle", "perturbed", "method"]):
        lo, hi = cluster_ci(g)
        ok = g[g["success"]]
        rows.append(dict(zip(["sensor", "oracle", "perturbed", "method"], key)) | {
            "n": len(g), "success_pct": round(100 * g["success"].mean(), 1), "ci_lo": 100 * lo, "ci_hi": 100 * hi,
            "steps_mean": round(ok["steps"].mean(), 1), "steps_sd": round(ok["steps"].std(), 1),
            "collisions": int(g["collisions"].sum()), "replans_per_mission": round(g["replans"].mean(), 2)})
    pd.DataFrame(rows).to_csv(RESULTS / "summary_success.csv", index=False)

    ep[~ep["oracle"]].pivot_table(index=["sensor", "perturbed", "method"], columns="type", values="success", aggfunc="mean"
                                  ).mul(100).round(1).to_csv(RESULTS / "summary_by_type.csv")

    pl = pd.DataFrame(read_jsonl(RESULTS / "plans.jsonl"))
    goals = {m["id"]: m["goals"] for m in load_missions()}
    pl["rejected_but_right"] = [not v and raw_goals(raw) == goals[m] for v, raw, m in zip(pl["valid"], pl["raw"], pl["mission"])]
    pl = pd.concat([pl.drop(columns=["stats", "raw"]), pd.json_normalize(pl["stats"])], axis=1)
    geo = ep[(ep["sensor"] == "geo") & ~ep["oracle"] & ~ep["perturbed"]]
    pl = pl.merge(geo[["method", "mission", "seed", "plan_error", "success"]],
                  left_on=["planner", "mission", "seed"], right_on=["method", "mission", "seed"], how="left")
    pl["unavailable"] = pl["error"].fillna("").str.contains("ServerError|ClientError|UNAVAILABLE|RESOURCE_EXHAUSTED")
    pl.drop(columns=["method", "error"]).to_csv(RESULTS / "plans_flat.csv", index=False)
    q = pl.groupby("planner").agg(
        n=("valid", "size"), unavailable=("unavailable", "sum"), valid=("valid", "sum"),
        rejected_but_right=("rejected_but_right", "sum"),
        lat_median_s=("latency_ms", lambda s: round(s.median() / 1000, 2)),
        lat_p5_s=("latency_ms", lambda s: round(s.quantile(.05) / 1000, 2)),
        lat_p95_s=("latency_ms", lambda s: round(s.quantile(.95) / 1000, 2)),
        tokens_mean=("tokens", lambda s: round(s.mean())))
    errors = pl.fillna({"plan_error": "ok"}).replace({"plan_error": {"": "ok"}}).pivot_table(
        index="planner", columns="plan_error", values="valid", aggfunc="size", fill_value=0)
    q.join(errors).to_csv(RESULTS / "summary_planning.csv")
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_rows", 200):
        print(pd.DataFrame(rows).to_string(index=False), "\n")
        print(pd.read_csv(RESULTS / "summary_by_type.csv").to_string(index=False), "\n")
        print(pd.read_csv(RESULTS / "summary_planning.csv").to_string(index=False))


if __name__ == "__main__":
    load_dotenv()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="stage", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--planners", nargs="+", default=list(PLANNERS), choices=list(PLANNERS))
    p.add_argument("--missions", default="config/missions.json")
    p.add_argument("--out", type=Path, default=RESULTS / "plans.jsonl")
    p.add_argument("--pause", type=float, default=4.5, help="espera entre chamadas ao Gemini (cota por minuto)")
    s = sub.add_parser("simulate")
    s.add_argument("--sensor", choices=["geo", "yolo"], default="geo")
    s.add_argument("--methods", nargs="+", default=["static_bt", "hand_bt", *PLANNERS])
    s.add_argument("--workers", type=int, default=6)
    s.add_argument("--oracle", action="store_true", help="apaga a estimativa antiga no deslocamento (protocolo anterior)")
    r = sub.add_parser("replan")
    r.add_argument("--sensor", choices=["geo", "yolo"], default="geo")
    for q in (p, s, r):
        q.add_argument("--seeds", type=int, default=5)
    sub.add_parser("summary")
    a = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    if a.stage == "plan":
        stage_plan(a.planners, a.seeds, a.missions, a.out, a.pause)
    elif a.stage == "simulate":
        stage_simulate(a.sensor, a.methods, a.seeds, a.workers, a.oracle)
    elif a.stage == "replan":
        stage_replan(a.seeds, a.sensor)
    else:
        stage_summary()

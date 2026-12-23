"""
Ponto de entrada principal para executar uma missão individual com visualização
e gravação opcional de vídeo MP4 (para a demonstração de até 3 min do projeto).

Exemplo de uso:
  python -m src.main --scenario S3_dynamic_perturbation --provider ollama --record media/demo_s3.mp4
"""
from __future__ import annotations
import argparse
import json
import os
from dotenv import load_dotenv
import py_trees

from src.llm_planner import create_planner
from src.perception import VisualPerception
from src.simulator import MobileRobotSimulator
from src.bt_builder import BTExecutor, Status


def run_single_mission(
    scenario_id: str,
    provider: str,
    model: str | None = None,
    use_yolo: bool = False,
    record_path: str | None = None,
    max_steps: int = 400,
):
    with open("config/scenarios.json", "r", encoding="utf-8") as f:
        scenarios = {s["id"]: s for s in json.load(f)}

    if scenario_id not in scenarios:
        raise ValueError(f"Cenário '{scenario_id}' não encontrado. Disponíveis: {list(scenarios.keys())}")

    scenario = scenarios[scenario_id]
    print(f"=== Cenário: {scenario['name']} ===")
    print(f"Instrução: {scenario['instruction']}")

    planner = create_planner(provider=provider, model=model)
    result = planner.generate_plan(scenario["instruction"])
    print(f"[LLM] Provedor: {result.provider} ({result.model}) | Válido: {result.is_valid} | Latência: {result.latency_ms:.1f} ms")

    if not result.is_valid or result.plan is None:
        print(f"[ERRO] Falha ao validar BT: {result.error}")
        return

    env = MobileRobotSimulator(scenario)
    perception = VisualPerception(use_yolo=use_yolo)
    executor = BTExecutor(result.plan, env)

    print("\n--- Objetivos declarados e Árvore de Comportamento gerada ---")
    for g in result.plan.goals:
        print(f"  '{g.mention}' -> {g.object} ({'entregar na base' if g.deliver else 'só coletar'})")
    print(py_trees.display.ascii_tree(executor.tree.root))

    writer = None
    if record_path:
        import cv2
        os.makedirs(os.path.dirname(record_path) or ".", exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(record_path, fourcc, 15.0, (640, 640))

    for step in range(max_steps):
        env.step_perturbation()
        env.update_perception(perception.perceive_environment(env))
        status = executor.tick()

        if writer is not None:
            writer.write(env.render_frame(status_text=f"{provider} | Root={executor.tree.root.status.name}"))

        if status == Status.SUCCESS:
            outcome = "SUCESSO" if env.check_mission_success() else "FALHA: a árvore terminou fora do objetivo"
            print(f"[{outcome}] {step + 1} passos, colisões: {env.collisions}")
            break
    else:
        print(f"[FALHA] Limite de {max_steps} passos atingido sem concluir a missão.")

    if writer is not None:
        writer.release()
        print(f"[VÍDEO] Salvo em: {record_path}")


if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser(description="Execução de Missão BT + LLM + Percepção Visual")
    parser.add_argument("--scenario", default="S3_dynamic_perturbation")
    parser.add_argument("--provider", default=os.getenv("PROVIDER", "mock"), choices=["ollama", "gemini", "mock"])
    parser.add_argument("--model", default=None)
    parser.add_argument("--use-yolo", action="store_true", help="Percepção pelo YOLO sobre quadros renderizados (em vez do sensor geométrico)")
    parser.add_argument("--record", default=None, help="Caminho para salvar vídeo MP4 (ex.: media/demo.mp4)")
    parser.add_argument("--max-steps", type=int, default=400)
    args = parser.parse_args()

    run_single_mission(
        scenario_id=args.scenario,
        provider=args.provider,
        model=args.model,
        use_yolo=args.use_yolo,
        record_path=args.record,
        max_steps=args.max_steps,
    )

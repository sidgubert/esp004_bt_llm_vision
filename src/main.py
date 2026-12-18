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
from src.bt_builder import compile_behavior_tree


def run_single_mission(
    scenario_id: str,
    provider: str,
    model: str | None = None,
    use_yolo: bool = False,
    record_path: str | None = None,
    max_steps: int = 180,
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
    tree = compile_behavior_tree(result.plan, env)

    print("\n--- Árvore de Comportamento Gerada (Interpretável) ---")
    print(py_trees.display.ascii_tree(tree.root))

    writer = None
    if record_path:
        import cv2
        os.makedirs(os.path.dirname(record_path) or ".", exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(record_path, fourcc, 15.0, (640, 640))

    for step in range(max_steps):
        env.step_perturbation()
        frame = env.render_frame(status_text=f"{provider}:{result.model}") if (record_path or use_yolo) else None
        detections = perception.perceive_environment(env, frame_bgr=frame)
        env.update_perception(detections)

        tree.tick()

        if writer is not None:
            frame_out = env.render_frame(status_text=f"{provider} | Root={tree.root.status.name}")
            writer.write(frame_out)

        if env.check_mission_success():
            print(f"[SUCESSO] Missão concluída em {step + 1} passos! Colisões: {env.collisions}")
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
    parser.add_argument("--use-yolo", action="store_true", help="Ativa inferência real Ultralytics YOLO")
    parser.add_argument("--record", default=None, help="Caminho para salvar vídeo MP4 (ex.: media/demo.mp4)")
    parser.add_argument("--max-steps", type=int, default=180)
    args = parser.parse_args()

    run_single_mission(
        scenario_id=args.scenario,
        provider=args.provider,
        model=args.model,
        use_yolo=args.use_yolo,
        record_path=args.record,
        max_steps=args.max_steps,
    )

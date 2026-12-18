"""
Linhas de Base (Baseline) para avaliação quantitativa (Requisito R4):
- StaticBTBaseline: Árvore de Comportamento fixa codificada manualmente para um único
  fluxo rígido (sem adaptação por linguagem natural, sempre tenta coletar 'bottle' sem retornar).
  Serve para demonstrar o ganho de generalização da abordagem BT + LLM.
"""
from src.schema import BehaviorTreePlan


def get_static_baseline_plan() -> BehaviorTreePlan:
    return BehaviorTreePlan.model_validate(
        {
            "mission_summary": "Baseline estática fixa: busca e coleta apenas 'bottle' (sem retorno à base).",
            "root": {
                "name": "Static_Baseline_Root",
                "type": "Sequence",
                "children": [
                    {
                        "name": "Ensure_Bottle_Detected",
                        "type": "Selector",
                        "children": [
                            {"name": "Has_Bottle", "type": "Condition", "primitive": "IsObjectDetected", "target": "bottle"},
                            {"name": "Explore", "type": "Action", "primitive": "ExploreEnvironment", "target": "bottle"},
                        ],
                    },
                    {
                        "name": "Move_Bottle",
                        "type": "Action",
                        "primitive": "MoveToObject",
                        "target": "bottle",
                    },
                    {
                        "name": "Pick_Bottle",
                        "type": "Action",
                        "primitive": "PickObject",
                        "target": "bottle",
                    },
                ],
            },
        }
    )

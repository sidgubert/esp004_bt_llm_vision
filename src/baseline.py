"""
Linhas de base sem LLM:
- static_bt: BT fixa que sempre coleta 'bottle' (limite inferior: não lê a instrução).
- hand_written_bt: BT escrita a partir do objetivo verdadeiro da missão (limite superior).
"""
from src.schema import BehaviorTreePlan


def _leaf(primitive: str, target: str | None = None) -> dict:
    kind = "Condition" if primitive.startswith("Is") else "Action"
    return {"name": f"{primitive}_{target or 'base'}", "type": kind, "primitive": primitive, "target": target}


def _fallback(condition: dict, action: dict) -> dict:
    return {"name": f"Ensure_{condition['name']}", "type": "Selector", "children": [condition, action]}


def _fetch(target: str, deliver: bool) -> list[dict]:
    steps = [
        _fallback(_leaf("IsObjectDetected", target), _leaf("ExploreEnvironment", target)),
        _fallback(_leaf("IsNearObject", target), _leaf("MoveToObject", target)),
        _fallback(_leaf("IsHoldingObject", target), _leaf("PickObject", target)),
    ]
    if deliver:
        steps += [_fallback(_leaf("IsAtBase"), _leaf("ReturnToBase")), _leaf("DropObject", target)]
    return steps


def hand_written_bt(goals: list[dict]) -> BehaviorTreePlan:
    """goals: [{"object", "deliver", "mention" (opcional)}]; mais de um objeto implica entrega de todos."""
    if len(goals) == 1:
        children = _fetch(goals[0]["object"], goals[0]["deliver"])
    else:
        children = [
            _fallback(
                _leaf("IsObjectDelivered", g["object"]),
                {"name": f"Deliver_{g['object']}", "type": "Sequence", "children": _fetch(g["object"], True)},
            )
            for g in goals
        ]
    return BehaviorTreePlan.model_validate(
        {"goals": [{"mention": g["object"]} | g for g in goals],
         "root": {"name": "Root", "type": "Sequence", "children": children}}
    )


def static_bt() -> BehaviorTreePlan:
    return hand_written_bt([{"object": "bottle", "deliver": False}])

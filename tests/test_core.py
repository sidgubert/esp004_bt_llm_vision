"""Verificações da lógica central, sem LLM nem GPU: python -m tests.test_core"""
import json
import math

import numpy as np
from pydantic import ValidationError

from src.baseline import hand_written_bt, static_bt
from src.bt_builder import BTExecutor, LinearExecutor
from src.evaluate import plan_error, plan_signature, raw_goals, run_episode
from src.missions import load_missions, make_scenario
from src.perception import VisualPerception
from src.schema import BehaviorTreePlan, LinearPlan
from src.simulator import MobileRobotSimulator

BOTTLE = [{"object": "bottle", "deliver": False}]


def linear(target: str) -> LinearPlan:
    return LinearPlan.model_validate({
        "goals": [{"mention": target, "object": target, "deliver": False}],
        "steps": [{"action": a, "target": target} for a in ("ExploreEnvironment", "MoveToObject", "PickObject")]})


def rejected(plan: dict) -> bool:
    try:
        BehaviorTreePlan.model_validate(plan)
        return False
    except ValidationError:
        return True


def test_validator():
    good = hand_written_bt(BOTTLE).model_dump()
    assert not rejected(good)
    text = json.dumps(good)
    assert rejected(json.loads(text.replace('"PickObject"', '"GrabObject"')))              # primitiva inexistente
    assert rejected(json.loads(text.replace('"target": "bottle"', '"target": null')))      # alvo ausente
    assert rejected(json.loads(text.replace('"target": "bottle"', '"target": "garrafa"')))  # fora do vocabulário
    assert rejected(json.loads(text.replace('"target": "bottle"', '"target": "vase"')))    # declara um, persegue outro


def test_plan_error():
    two = [{"object": "cup", "deliver": True}, {"object": "vase", "deliver": True}]
    assert plan_error(hand_written_bt(two), two) == ""
    assert plan_error(hand_written_bt(two[::-1]), two) == "wrong_order"
    assert plan_error(static_bt(), two) == "wrong_object"
    assert plan_error(hand_written_bt([{"object": "bottle", "deliver": True}]), BOTTLE) == "wrong_return"
    wrong_declaration = json.loads(hand_written_bt(two).model_dump_json()) | {"goals": []}
    assert raw_goals(json.dumps(wrong_declaration)) == two and raw_goals("{") is None


def test_upper_bound_and_strict_success():
    geo = VisualPerception()
    for m in load_missions():
        for perturbed in (False, True):
            r = run_episode(hand_written_bt(m["goals"]), make_scenario(m, 0, perturbed), geo)
            assert r["success"] and r["perturbation_applied"] == perturbed, (m["id"], r)
    m = next(m for m in load_missions() if m["id"] == "N4")  # recolher SEM levar à base
    wrong = hand_written_bt([{"object": "umbrella", "deliver": True}])
    assert not run_episode(wrong, make_scenario(m, 0), geo)["success"]


def test_same_layout_for_all_methods_and_no_oracle():
    m = load_missions()[0]
    assert make_scenario(m, 1, True) == make_scenario(m, 1, True)
    env = MobileRobotSimulator(make_scenario(m, 1, True))
    label, old = env.objects[0]["label"], tuple(env.objects[0]["pos"])
    env.known_objects[label] = old
    env.robot_pos = [old[0] - 2.0, old[1]]
    env.step_perturbation()
    assert env.perturbation_applied and env.known_objects[label] == old  # a estimativa antiga fica no blackboard
    env.robot_pos = [old[0] - 1.0, old[1]]
    env.update_perception([])
    assert label not in env.known_objects  # e cai pela regra de 1,5 m


def test_linear_fails_where_bt_recovers():
    m = load_missions()[0]
    lost = [s for s in range(10) if not run_episode(linear("bottle"), make_scenario(m, s, True), VisualPerception())["success"]]
    assert lost and all(run_episode(linear("bottle"), make_scenario(m, s), VisualPerception())["success"] for s in range(10))


def test_backprojection():
    """Uma caixa perfeita em volta do objeto devolve a posição dele, em qualquer vista."""
    from src.render import F, YAWS, render_view

    class Box:
        def __init__(self, xyxy):
            self.xyxy, self.cls, self.conf = [np.array(xyxy)], [0], [0.9]

    class Result:
        names = {0: "clock"}

        def __init__(self, boxes):
            self.boxes = boxes

    for angle in np.linspace(0, 2 * math.pi, 9):
        env = MobileRobotSimulator({"robot_start": [5, 5], "obstacles": [], "goals": BOTTLE,
                                    "objects": [{"label": "clock", "pos": [5 + 2 * math.cos(angle), 5 + 2 * math.sin(angle)]}]})
        env.robot_theta = 0.3

        class Model:
            @staticmethod
            def predict(images, **_):
                rng, out = np.random.default_rng(0), []
                for yaw in YAWS:
                    _, depth = render_view(env, 0.3 + yaw, rng)
                    env.objects[0]["collected"] = True
                    _, empty = render_view(env, 0.3 + yaw, rng)
                    env.objects[0]["collected"] = False
                    ys, xs = np.nonzero(depth != empty)
                    out.append(Result([Box([xs.min(), ys.min(), xs.max(), ys.max()])] if len(xs) > 500 else []))
                return out

        found = VisualPerception(use_yolo=True, model=Model()).perceive_environment(env)
        assert found and math.dist(found[0].world_pos, env.objects[0]["pos"]) < 0.15, (angle, found)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)

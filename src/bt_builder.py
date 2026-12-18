"""
Compilador de Árvore de Comportamento (JSON -> py_trees).
Traduz a especificação estruturada gerada pelo LLM em nós executáveis de Condição e Ação,
mantendo total rastreabilidade e interpretabilidade em tempo de execução [S3].

Equivalente ROS 2: Nó `/bt_executor_node` (`py_trees_ros`).
"""
from __future__ import annotations
import math
import py_trees
from src.schema import BTNodeSpec, BehaviorTreePlan


# --- Nós de Condição (Alimentados pela Percepção Visual / Blackboard) ---

class IsObjectDetected(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str):
        super().__init__(name)
        self.env = env
        self.target = target

    def update(self) -> py_trees.common.Status:
        if self.env.holding == self.target:
            return py_trees.common.Status.SUCCESS
        if self.target in self.env.known_objects:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class IsNearObject(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str, threshold: float = 0.65):
        super().__init__(name)
        self.env = env
        self.target = target
        self.threshold = threshold

    def update(self) -> py_trees.common.Status:
        if self.env.holding == self.target:
            return py_trees.common.Status.SUCCESS
        pos = self.env.known_objects.get(self.target)
        if pos is None:
            return py_trees.common.Status.FAILURE
        dist = math.hypot(pos[0] - self.env.robot_pos[0], pos[1] - self.env.robot_pos[1])
        return py_trees.common.Status.SUCCESS if dist <= self.threshold else py_trees.common.Status.FAILURE


class IsHoldingObject(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str):
        super().__init__(name)
        self.env = env
        self.target = target

    def update(self) -> py_trees.common.Status:
        return py_trees.common.Status.SUCCESS if self.env.holding == self.target else py_trees.common.Status.FAILURE


class IsAtBase(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, threshold: float = 0.6):
        super().__init__(name)
        self.env = env
        self.threshold = threshold

    def update(self) -> py_trees.common.Status:
        dist = math.hypot(
            self.env.base_pos[0] - self.env.robot_pos[0],
            self.env.base_pos[1] - self.env.robot_pos[1],
        )
        return py_trees.common.Status.SUCCESS if dist <= self.threshold else py_trees.common.Status.FAILURE


# --- Nós de Ação (Controle / Navegação / Manipulação) ---

class ExploreEnvironment(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str = ""):
        super().__init__(name)
        self.env = env
        self.target = target

    def update(self) -> py_trees.common.Status:
        wp = self.env.explore_waypoints[self.env.explore_idx % len(self.env.explore_waypoints)]
        dist = self.env.move_towards(wp[0], wp[1])
        if dist < 0.5:
            self.env.explore_idx += 1
        return py_trees.common.Status.RUNNING


class MoveToObject(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str):
        super().__init__(name)
        self.env = env
        self.target = target

    def update(self) -> py_trees.common.Status:
        pos = self.env.known_objects.get(self.target)
        if pos is None:
            return py_trees.common.Status.FAILURE
        dist = self.env.move_towards(pos[0], pos[1])
        return py_trees.common.Status.SUCCESS if dist <= 0.65 else py_trees.common.Status.RUNNING


class PickObject(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str):
        super().__init__(name)
        self.env = env
        self.target = target

    def update(self) -> py_trees.common.Status:
        for obj in self.env.objects:
            if obj["label"] == self.target and not obj["collected"]:
                dist = math.hypot(obj["pos"][0] - self.env.robot_pos[0], obj["pos"][1] - self.env.robot_pos[1])
                if dist <= 0.8:
                    obj["collected"] = True
                    self.env.holding = self.target
                    return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class ReturnToBase(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env):
        super().__init__(name)
        self.env = env

    def update(self) -> py_trees.common.Status:
        dist = self.env.move_towards(self.env.base_pos[0], self.env.base_pos[1])
        return py_trees.common.Status.SUCCESS if dist <= 0.6 else py_trees.common.Status.RUNNING


class DropObject(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str = ""):
        super().__init__(name)
        self.env = env
        self.target = target

    def update(self) -> py_trees.common.Status:
        if self.env.holding is None:
            return py_trees.common.Status.FAILURE
        for obj in self.env.objects:
            if obj["label"] == self.env.holding:
                obj["pos"] = list(self.env.robot_pos)
                obj["delivered"] = True
        self.env.holding = None
        return py_trees.common.Status.SUCCESS


def _build_node(spec: BTNodeSpec, env) -> py_trees.behaviour.Behaviour:
    if spec.type == "Sequence":
        node = py_trees.composites.Sequence(name=spec.name, memory=False)
        for child in spec.children:
            node.add_child(_build_node(child, env))
        return node

    if spec.type == "Selector":
        node = py_trees.composites.Selector(name=spec.name, memory=False)
        for child in spec.children:
            node.add_child(_build_node(child, env))
        return node

    target = spec.target or env.scenario.get("goal_object", "bottle")
    mapping = {
        "IsObjectDetected": lambda: IsObjectDetected(spec.name, env, target),
        "IsNearObject": lambda: IsNearObject(spec.name, env, target),
        "IsHoldingObject": lambda: IsHoldingObject(spec.name, env, target),
        "IsAtBase": lambda: IsAtBase(spec.name, env),
        "ExploreEnvironment": lambda: ExploreEnvironment(spec.name, env, target),
        "MoveToObject": lambda: MoveToObject(spec.name, env, target),
        "PickObject": lambda: PickObject(spec.name, env, target),
        "ReturnToBase": lambda: ReturnToBase(spec.name, env),
        "DropObject": lambda: DropObject(spec.name, env, target),
    }
    return mapping[spec.primitive]()


def compile_behavior_tree(plan: BehaviorTreePlan, env) -> py_trees.trees.BehaviourTree:
    root = _build_node(plan.root, env)
    tree = py_trees.trees.BehaviourTree(root)
    tree.setup(timeout=5)
    return tree

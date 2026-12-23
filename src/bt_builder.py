"""
Executores dos planos sobre o simulador:
- BTExecutor: compila BehaviorTreePlan em py_trees (nós compostos sem memória).
- LinearExecutor: executa LinearPlan passo a passo, sem reavaliar condições.
Os dois usam as mesmas primitivas de ação, então a diferença medida é só a composição.

Equivalente ROS 2 (proposto): `/bt_executor_node` (`py_trees_ros`).
"""
from __future__ import annotations
import math
import py_trees
from src.schema import BTNodeSpec, BehaviorTreePlan, LinearPlan

Status = py_trees.common.Status


class Leaf(py_trees.behaviour.Behaviour):
    def __init__(self, name: str, env, target: str | None = None):
        super().__init__(name)
        self.env = env
        self.target = target

    def dist_to(self, pos) -> float:
        return math.dist(pos, self.env.robot_pos)


# --- Condições (consultam o blackboard) ---

class IsObjectDetected(Leaf):
    def update(self) -> Status:
        known = self.env.holding == self.target or self.target in self.env.known_objects
        return Status.SUCCESS if known else Status.FAILURE


class IsNearObject(Leaf):
    def update(self) -> Status:
        if self.env.holding == self.target:
            return Status.SUCCESS
        pos = self.env.known_objects.get(self.target)
        return Status.SUCCESS if pos is not None and self.dist_to(pos) <= 0.65 else Status.FAILURE


class IsHoldingObject(Leaf):
    def update(self) -> Status:
        return Status.SUCCESS if self.env.holding == self.target else Status.FAILURE


class IsObjectDelivered(Leaf):
    def update(self) -> Status:
        return Status.SUCCESS if self.target in self.env.delivered else Status.FAILURE


class IsAtBase(Leaf):
    def update(self) -> Status:
        return Status.SUCCESS if self.dist_to(self.env.base_pos) <= 0.6 else Status.FAILURE


# --- Ações ---

class ExploreEnvironment(Leaf):
    def update(self) -> Status:
        wp = self.env.explore_waypoints[self.env.explore_idx % len(self.env.explore_waypoints)]
        if self.env.move_towards(*wp) < 0.5:
            self.env.explore_idx += 1
        return Status.RUNNING


class MoveToObject(Leaf):
    def update(self) -> Status:
        pos = self.env.known_objects.get(self.target)
        if pos is None:
            return Status.FAILURE
        return Status.SUCCESS if self.env.move_towards(*pos) <= 0.65 else Status.RUNNING


class PickObject(Leaf):
    def update(self) -> Status:
        if self.env.holding is not None:
            return Status.FAILURE
        for obj in self.env.objects:
            if obj["label"] == self.target and not obj["collected"] and self.dist_to(obj["pos"]) <= 0.8:
                obj["collected"] = True
                self.env.holding = self.target
                return Status.SUCCESS
        return Status.FAILURE


class ReturnToBase(Leaf):
    def update(self) -> Status:
        return Status.SUCCESS if self.env.move_towards(*self.env.base_pos) <= 0.6 else Status.RUNNING


class DropObject(Leaf):
    def update(self) -> Status:
        if self.env.holding is None:
            return Status.FAILURE
        for obj in self.env.objects:
            if obj["label"] == self.env.holding and obj["collected"] and not obj["delivered"]:
                obj["pos"] = list(self.env.robot_pos)
                obj["delivered"] = True
        if self.dist_to(self.env.base_pos) <= 0.8:
            self.env.delivered.append(self.env.holding)
        self.env.holding = None
        return Status.SUCCESS


PRIMITIVES = {
    c.__name__: c
    for c in (IsObjectDetected, IsNearObject, IsHoldingObject, IsObjectDelivered, IsAtBase,
              ExploreEnvironment, MoveToObject, PickObject, ReturnToBase, DropObject)
}


def _build_node(spec: BTNodeSpec, env) -> py_trees.behaviour.Behaviour:
    if spec.type in ("Sequence", "Selector"):
        node = getattr(py_trees.composites, spec.type)(name=spec.name, memory=False)
        node.add_children([_build_node(child, env) for child in spec.children])
        return node
    return PRIMITIVES[spec.primitive](spec.name, env, spec.target)


def compile_behavior_tree(plan: BehaviorTreePlan, env) -> py_trees.trees.BehaviourTree:
    tree = py_trees.trees.BehaviourTree(_build_node(plan.root, env))
    tree.setup(timeout=5)
    return tree


class BTExecutor:
    """Falha da raiz não encerra a missão: a árvore é reavaliada no próximo tick."""

    def __init__(self, plan: BehaviorTreePlan, env):
        self.tree = compile_behavior_tree(plan, env)

    def tick(self) -> Status:
        self.tree.tick()
        return Status.SUCCESS if self.tree.root.status == Status.SUCCESS else Status.RUNNING


class LinearExecutor:
    """Um passo só começa depois do anterior; a primeira falha encerra o plano (FAILURE)."""

    def __init__(self, plan: LinearPlan, env):
        self.env = env
        self.leaves = [PRIMITIVES[s.action](f"{i}_{s.action}", env, s.target) for i, s in enumerate(plan.steps)]
        self.idx = 0

    def tick(self) -> Status:
        while self.idx < len(self.leaves):
            leaf = self.leaves[self.idx]
            # A exploração é a única ação sem fim próprio: termina quando o alvo entra no blackboard.
            if isinstance(leaf, ExploreEnvironment) and IsObjectDetected("", self.env, leaf.target).update() == Status.SUCCESS:
                status = Status.SUCCESS
            else:
                status = leaf.update()
            if status != Status.SUCCESS:
                return status
            self.idx += 1
        return Status.SUCCESS

    @property
    def current(self) -> str:
        leaf = self.leaves[min(self.idx, len(self.leaves) - 1)]
        return f"{type(leaf).__name__}({leaf.target or ''})"

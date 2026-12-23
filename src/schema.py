"""
Esquemas Pydantic dos planos gerados pelo LLM.
- BehaviorTreePlan: árvore recursiva (método proposto).
- LinearPlan: sequência de ações sem condições (linha de base imperativa).
Os dois compartilham as mesmas ações e o mesmo vocabulário de alvos (classes COCO do detector).
"""
from __future__ import annotations
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, model_validator

NodeType = Literal["Sequence", "Selector", "Condition", "Action"]

# Classes COCO, na ordem do yolo11n.pt: o planejador só pode citar alvos que o detector conhece.
CocoLabel = Literal[
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard",
    "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors",
    "teddy bear", "hair drier", "toothbrush",
]
COCO_LABELS = CocoLabel.__args__

ALLOWED_CONDITIONS = {
    "IsObjectDetected",
    "IsNearObject",
    "IsHoldingObject",
    "IsObjectDelivered",
    "IsAtBase",
}

ActionName = Literal["ExploreEnvironment", "MoveToObject", "PickObject", "ReturnToBase", "DropObject"]
ALLOWED_ACTIONS = set(ActionName.__args__)

NO_TARGET = {"IsAtBase", "ReturnToBase", None}


class BTNodeSpec(BaseModel):
    name: str = Field(..., description="Nome legível e único do nó na árvore.")
    type: NodeType = Field(..., description="Tipo do nó: Sequence, Selector, Condition ou Action.")
    primitive: Optional[str] = Field(
        default=None,
        description="Nome da primitiva (obrigatório para Condition e Action)."
    )
    target: Optional[CocoLabel] = Field(
        default=None,
        description="Classe do objeto alvo (ex: 'bottle', 'cup', 'cell phone') quando aplicável."
    )
    children: List["BTNodeSpec"] = Field(
        default_factory=list,
        description="Lista de nós filhos (obrigatório para Sequence e Selector)."
    )

    @model_validator(mode="after")
    def validate_structure(self) -> "BTNodeSpec":
        if self.type in ("Sequence", "Selector"):
            if not self.children:
                raise ValueError(f"Nó composto '{self.name}' ({self.type}) deve ter ao menos um filho.")
            return self
        allowed = ALLOWED_CONDITIONS if self.type == "Condition" else ALLOWED_ACTIONS
        if self.primitive not in allowed:
            raise ValueError(f"{self.type} inválida '{self.primitive}'. Permitidas: {sorted(allowed)}")
        if self.children:
            raise ValueError(f"Nó folha '{self.name}' não pode possuir filhos.")
        if self.target is None and self.primitive not in NO_TARGET:
            raise ValueError(f"Nó folha '{self.name}' ({self.primitive}) exige 'target'.")
        return self


class GoalSpec(BaseModel):
    """Objetivo declarado antes do plano. `mention` é texto livre de propósito: ver BehaviorTreePlan."""
    mention: str = Field(..., description="Nome do objeto como aparece ou é descrito na instrução.")
    object: CocoLabel = Field(..., description="Classe em inglês correspondente a esse objeto.")
    deliver: bool = Field(..., description="true se a missão manda levar o objeto à base; false se só coletar.")


def goals_of(leaves: list[tuple[Optional[str], Optional[str]]]) -> list[dict]:
    """Objetivo que uma sequência de folhas persegue: cada PickObject, com ou sem DropObject depois."""
    goals: list[dict] = []
    for primitive, target in leaves:
        if primitive == "PickObject":
            goals.append({"object": target, "deliver": False})
        elif primitive == "DropObject" and goals:
            goals[-1]["deliver"] = True
    return goals


def tree_leaves(node) -> list[tuple[Optional[str], Optional[str]]]:
    if not node.children:
        return [(node.primitive, node.target)]
    return [leaf for child in node.children for leaf in tree_leaves(child)]


class LinearStep(BaseModel):
    action: ActionName = Field(..., description="Ação a executar.")
    target: Optional[CocoLabel] = Field(default=None, description="Classe do objeto alvo quando aplicável.")

    @model_validator(mode="after")
    def validate_target(self) -> "LinearStep":
        if self.target is None and self.action not in NO_TARGET:
            raise ValueError(f"A ação {self.action} exige 'target'.")
        return self


class SummaryTreePlan(BaseModel):
    """Formato anterior, sem objetivos declarados (ablação)."""
    mission_summary: str = Field(..., description="Resumo curto da estratégia planejada.")
    root: BTNodeSpec = Field(..., description="Nó raiz da Árvore de Comportamento.")

    def leaves(self):
        return tree_leaves(self.root)


class _DeclaredGoals(BaseModel):
    # Vem antes do plano: com o alvo restrito às classes COCO, um modelo pequeno que ia escrever
    # "mochila" é levado pela gramática a "motorcycle". Citar primeiro o termo original evita isso.
    goals: List[GoalSpec] = Field(..., min_length=1, description="Objetos a coletar, na ordem de execução.")

    @model_validator(mode="after")
    def validate_consistency(self):
        declared = [{"object": g.object, "deliver": g.deliver} for g in self.goals]
        pursued = goals_of(self.leaves())
        if pursued != declared:
            raise ValueError(f"O plano persegue {pursued}, mas declara {declared}.")
        return self


class BehaviorTreePlan(_DeclaredGoals):
    root: BTNodeSpec = Field(..., description="Nó raiz da Árvore de Comportamento.")

    def leaves(self):
        return tree_leaves(self.root)


class LinearPlan(_DeclaredGoals):
    steps: List[LinearStep] = Field(..., min_length=1, description="Ações na ordem de execução.")

    def leaves(self):
        return [(s.action, s.target) for s in self.steps]


BTNodeSpec.model_rebuild()

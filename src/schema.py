"""
Esquema estruturado (Pydantic) para Árvores de Comportamento (BTs).
Garante validação sintática e estrutural das saídas geradas por LLMs (Ollama / Gemini),
seguindo a abordagem de BTs estruturadas e interpretáveis [S3].
"""
from __future__ import annotations
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, model_validator

NodeType = Literal["Sequence", "Selector", "Condition", "Action"]

ALLOWED_CONDITIONS = {
    "IsObjectDetected",
    "IsNearObject",
    "IsHoldingObject",
    "IsAtBase",
}

ALLOWED_ACTIONS = {
    "ExploreEnvironment",
    "MoveToObject",
    "PickObject",
    "ReturnToBase",
    "DropObject",
}


class BTNodeSpec(BaseModel):
    name: str = Field(..., description="Nome legível e único do nó na árvore.")
    type: NodeType = Field(..., description="Tipo do nó: Sequence, Selector, Condition ou Action.")
    primitive: Optional[str] = Field(
        default=None,
        description="Nome da primitiva (obrigatório para Condition e Action)."
    )
    target: Optional[str] = Field(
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
        elif self.type == "Condition":
            if self.primitive not in ALLOWED_CONDITIONS:
                raise ValueError(
                    f"Condição inválida '{self.primitive}'. Permitidas: {sorted(ALLOWED_CONDITIONS)}"
                )
            if self.children:
                raise ValueError(f"Nó folha '{self.name}' não pode possuir filhos.")
        elif self.type == "Action":
            if self.primitive not in ALLOWED_ACTIONS:
                raise ValueError(
                    f"Ação inválida '{self.primitive}'. Permitidas: {sorted(ALLOWED_ACTIONS)}"
                )
            if self.children:
                raise ValueError(f"Nó folha '{self.name}' não pode possuir filhos.")
        return self


class BehaviorTreePlan(BaseModel):
    mission_summary: str = Field(..., description="Resumo curto da estratégia planejada.")
    root: BTNodeSpec = Field(..., description="Nó raiz da Árvore de Comportamento.")


BTNodeSpec.model_rebuild()

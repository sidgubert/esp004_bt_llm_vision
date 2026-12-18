"""
Módulo Planejador Dual-Backend (Estratégia 3):
- OllamaPlanner: inferência local (ex.: qwen3.5:4b, qwen3.5:9b) com Structured Outputs.
- GeminiPlanner: inferência em nuvem via Google AI Studio (nível gratuito, ex.: gemini-3.8-flash).
- MockPlanner: fallback determinístico para testes unitários/offline sem GPU ou rede.

Equivalente ROS 2: Nó `/llm_bt_planner_node` (serviço `/generate_bt`).
"""
from __future__ import annotations
import json
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from pydantic import ValidationError
from src.schema import BehaviorTreePlan, ALLOWED_ACTIONS, ALLOWED_CONDITIONS

SYSTEM_PROMPT = f"""Você é um engenheiro de robótica autônoma especialista em Árvores de Comportamento (Behavior Trees - BT).
Sua tarefa é converter uma instrução em linguagem natural em uma Árvore de Comportamento estruturada em JSON válido.

REGRAS ESTRITAS:
1. Tipos de nós permitidos ("type"): "Sequence", "Selector", "Condition", "Action".
2. Nós compostos ("Sequence" e "Selector") DEVEM ter "children" não vazio e "primitive": null.
3. Nós folha ("Condition" e "Action") DEVEM ter "children": [] (lista vazia) e o campo "primitive" preenchido exatamente com uma das primitivas permitidas:
   - Condições permitidas ("Condition"): {sorted(ALLOWED_CONDITIONS)}.
   - Ações permitidas ("Action"): {sorted(ALLOWED_ACTIONS)}.
4. Para detectar, alcançar e coletar um objeto de forma reativa, use sempre o padrão clássico de BT com Seletores (Fallback) dentro de uma Sequence principal:
   - Selector 1: Condition(IsObjectDetected, target) -> Action(ExploreEnvironment, target)
   - Selector 2: Condition(IsNearObject, target) -> Action(MoveToObject, target)
   - Selector 3: Condition(IsHoldingObject, target) -> Action(PickObject, target)
   - Se (e somente se) a instrução pedir para retornar/voltar/levar à base, adicione ao final da Sequence principal:
     - Selector 4: Condition(IsAtBase) -> Action(ReturnToBase)
     - Action(DropObject, target)
5. Sempre preencha "target" com o nome em inglês do objeto-alvo da missão (ex: "bottle", "cup", "cell phone"). Ignore objetos distratores.
6. Retorne APENAS o JSON aderente ao esquema fornecido, sem texto adicional.

EXEMPLO DE FORMATO (para "Encontre o livro (book), pegue-o e leve à base"):
{{
  "mission_summary": "Localizar e coletar book e retornar à base.",
  "root": {{
    "name": "Root_Mission",
    "type": "Sequence",
    "primitive": null,
    "target": null,
    "children": [
      {{
        "name": "Ensure_Detected",
        "type": "Selector",
        "primitive": null,
        "target": null,
        "children": [
          {{"name": "Check_Detected", "type": "Condition", "primitive": "IsObjectDetected", "target": "book", "children": []}},
          {{"name": "Do_Explore", "type": "Action", "primitive": "ExploreEnvironment", "target": "book", "children": []}}
        ]
      }},
      {{
        "name": "Ensure_Near",
        "type": "Selector",
        "primitive": null,
        "target": null,
        "children": [
          {{"name": "Check_Near", "type": "Condition", "primitive": "IsNearObject", "target": "book", "children": []}},
          {{"name": "Do_Move", "type": "Action", "primitive": "MoveToObject", "target": "book", "children": []}}
        ]
      }},
      {{
        "name": "Ensure_Holding",
        "type": "Selector",
        "primitive": null,
        "target": null,
        "children": [
          {{"name": "Check_Holding", "type": "Condition", "primitive": "IsHoldingObject", "target": "book", "children": []}},
          {{"name": "Do_Pick", "type": "Action", "primitive": "PickObject", "target": "book", "children": []}}
        ]
      }},
      {{
        "name": "Ensure_At_Base",
        "type": "Selector",
        "primitive": null,
        "target": null,
        "children": [
          {{"name": "Check_Base", "type": "Condition", "primitive": "IsAtBase", "target": null, "children": []}},
          {{"name": "Do_Return", "type": "Action", "primitive": "ReturnToBase", "target": null, "children": []}}
        ]
      }},
      {{"name": "Do_Drop", "type": "Action", "primitive": "DropObject", "target": "book", "children": []}}
    ]
  }}
}}
"""


@dataclass
class PlanResult:
    plan: Optional[BehaviorTreePlan]
    raw_output: str
    latency_ms: float
    is_valid: bool
    provider: str
    model: str
    error: Optional[str] = None


class BaseLLMPlanner(ABC):
    provider_name: str = "base"
    model_name: str = "unknown"

    @abstractmethod
    def _call_model(self, instruction: str) -> str:
        raise NotImplementedError

    def generate_plan(self, instruction: str) -> PlanResult:
        t0 = time.perf_counter()
        raw = ""
        try:
            raw = self._call_model(instruction)
            # Limpa eventuais blocos markdown ```json ... ```
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            plan = BehaviorTreePlan.model_validate_json(cleaned)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return PlanResult(
                plan=plan,
                raw_output=raw,
                latency_ms=latency_ms,
                is_valid=True,
                provider=self.provider_name,
                model=self.model_name,
            )
        except (ValidationError, json.JSONDecodeError, Exception) as exc:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return PlanResult(
                plan=None,
                raw_output=raw,
                latency_ms=latency_ms,
                is_valid=False,
                provider=self.provider_name,
                model=self.model_name,
                error=str(exc),
            )


class OllamaPlanner(BaseLLMPlanner):
    """Backend local usando Ollama com saída estruturada via JSON Schema."""

    def __init__(self, model: Optional[str] = None, host: Optional[str] = None):
        self.provider_name = "ollama"
        self.model_name = model or os.getenv("OLLAMA_MODEL", "qwen3:1.7b")
        self.host = host or os.getenv("OLLAMA_HOST", "http://localhost:11434")

    def _call_model(self, instruction: str) -> str:
        import ollama  # Import tardio para não travar se não instalado

        client = ollama.Client(host=self.host)
        kwargs = dict(
            model=self.model_name,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Instrução da missão: {instruction}"},
            ],
            format=BehaviorTreePlan.model_json_schema(),
            options={"temperature": 0.1, "num_predict": 1024},
        )
        try:
            response = client.chat(**kwargs, think=False)
        except Exception as exc:
            if "think" in str(exc).lower():
                response = client.chat(**kwargs)
            else:
                raise
        return response["message"]["content"]


class GeminiPlanner(BaseLLMPlanner):
    """Backend em nuvem (nível gratuito) usando Google GenAI SDK."""

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None):
        self.provider_name = "gemini"
        self.model_name = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY não definida no ambiente (.env).")

    def _call_model(self, instruction: str) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        # Nota: passado em response_schema, o BehaviorTreePlan recursivo é truncado pelo SDK
        # google-genai (conferido na 3.11.1): só a raiz da árvore (profundidade 0) é restringida,
        # e sua lista children sai com itens irrestritos ("items": {}). O modelo chegou a emitir
        # inteiros ou "..." no lugar das folhas, que a validação rejeitou na profundidade 2.
        # Por isso usamos só response_mime_type="application/json", com validação recursiva
        # completa via Pydantic (BehaviorTreePlan.model_validate_json, em BaseLLMPlanner).
        last_exc: Optional[Exception] = None
        for attempt in range(5):
            try:
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=f"Instrução da missão: {instruction}",
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.1,
                        response_mime_type="application/json",
                    ),
                )
                return response.text
            except Exception as exc:
                last_exc = exc
                msg = str(exc).upper()
                if attempt < 4 and ("503" in msg or "429" in msg or "UNAVAILABLE" in msg or "RESOURCE_EXHAUSTED" in msg):
                    time.sleep(3.0 * (attempt + 1))
                    continue
                raise
        raise last_exc  # type: ignore[misc]


class MockPlanner(BaseLLMPlanner):
    """Planejador determinístico para validar o pipeline sem rede ou Ollama ativo."""

    def __init__(self):
        self.provider_name = "mock"
        self.model_name = "deterministic-mock"

    def _call_model(self, instruction: str) -> str:
        lower = instruction.lower()
        target = "bottle"
        for candidate in ("cell phone", "cup", "bottle", "chair"):
            if candidate in lower:
                target = candidate
                break
        require_return = any(k in lower for k in ("base", "retorne", "volta", "return"))

        children = [
            {
                "name": "Garantir_Objeto_Detectado",
                "type": "Selector",
                "children": [
                    {"name": "Objeto_Visivel", "type": "Condition", "primitive": "IsObjectDetected", "target": target},
                    {"name": "Explorar_Ambiente", "type": "Action", "primitive": "ExploreEnvironment", "target": target},
                ],
            },
            {
                "name": "Garantir_Proximidade",
                "type": "Selector",
                "children": [
                    {"name": "Perto_Do_Objeto", "type": "Condition", "primitive": "IsNearObject", "target": target},
                    {"name": "Mover_Ate_Objeto", "type": "Action", "primitive": "MoveToObject", "target": target},
                ],
            },
            {
                "name": "Garantir_Coleta",
                "type": "Selector",
                "children": [
                    {"name": "Segurando_Objeto", "type": "Condition", "primitive": "IsHoldingObject", "target": target},
                    {"name": "Coletar_Objeto", "type": "Action", "primitive": "PickObject", "target": target},
                ],
            },
        ]

        if require_return:
            children.append(
                {
                    "name": "Garantir_Retorno_Base",
                    "type": "Selector",
                    "children": [
                        {"name": "Na_Base", "type": "Condition", "primitive": "IsAtBase"},
                        {"name": "Retornar_Base", "type": "Action", "primitive": "ReturnToBase"},
                    ],
                }
            )
            children.append(
                {"name": "Entregar_Objeto", "type": "Action", "primitive": "DropObject", "target": target}
            )

        plan_dict = {
            "mission_summary": f"Localizar e coletar '{target}'" + (" e retornar à base." if require_return else "."),
            "root": {
                "name": "Missao_Principal",
                "type": "Sequence",
                "children": children,
            },
        }
        return json.dumps(plan_dict, ensure_ascii=False)


def create_planner(provider: Optional[str] = None, model: Optional[str] = None) -> BaseLLMPlanner:
    selected = (provider or os.getenv("PROVIDER", "ollama")).strip().lower()
    if selected == "ollama":
        return OllamaPlanner(model=model)
    if selected == "gemini":
        return GeminiPlanner(model=model)
    if selected == "mock":
        return MockPlanner()
    raise ValueError(f"Provedor desconhecido: '{selected}'. Use 'ollama', 'gemini' ou 'mock'.")

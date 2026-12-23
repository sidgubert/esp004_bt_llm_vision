"""
Planejadores LLM (Ollama local e Gemini em nuvem), com cinco modos de saída:
- "bt":     BehaviorTreePlan, com decodificação restrita pelo esquema (Ollama) e validação Pydantic.
- "nogoals": como "bt", mas sem os objetivos declarados (ablação; SummaryTreePlan).
- "linear": LinearPlan, com as mesmas garantias (linha de base imperativa).
- "think":  como "bt", com o modo de raciocínio do modelo ligado (só Ollama).
- "free":   mesmo prompt de "bt", sem esquema na decodificação; `raw_output` guarda o texto cru.

Equivalente ROS 2 (proposto): `/llm_bt_planner_node` (serviço `/generate_bt`).
"""
from __future__ import annotations
import json
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

from src.baseline import hand_written_bt
from src.schema import ALLOWED_ACTIONS, ALLOWED_CONDITIONS, COCO_LABELS, BehaviorTreePlan, LinearPlan, SummaryTreePlan

TEMPERATURE = 0.1
NUM_PREDICT = 3072
NUM_CTX = 8192
# Na RTX 2060, o Ollama 0.40.16 cai com "CUDA error: illegal instruction" na maioria das chamadas a este modelo.
CPU_ONLY = {"granite3.3:2b"}

_LABELS = ", ".join(COCO_LABELS)

_GOALS_RULE = f"""Comece por "goals": um item por objeto que a missão manda coletar, na ordem de execução pedida.
   - "mention": o objeto como aparece ou é descrito na instrução, em português.
   - "object": a tradução desse objeto para uma destas classes: {_LABELS}.
   - "deliver": true se a instrução manda levar, trazer ou voltar com o objeto para a base; false se manda só pegar, coletar ou recolher.
   Nunca inclua objetos que a instrução manda ignorar, evitar ou não pegar."""
_SUMMARY_RULE = f"""Comece por "mission_summary". Em "target", use o objeto que a missão manda coletar, traduzido para uma destas classes: {_LABELS}.
   Nunca colete objetos que a instrução manda ignorar, evitar ou não pegar."""


def _bt_prompt(first_rule: str) -> str:
    return f"""Você é um engenheiro de robótica autônoma especialista em Árvores de Comportamento (Behavior Trees - BT).
Sua tarefa é converter uma instrução em linguagem natural em uma Árvore de Comportamento estruturada em JSON válido.

REGRAS ESTRITAS:
1. {first_rule}
2. Tipos de nós permitidos ("type"): "Sequence", "Selector", "Condition", "Action".
3. Nós compostos ("Sequence" e "Selector") DEVEM ter "children" não vazio e "primitive": null.
4. Nós folha ("Condition" e "Action") DEVEM ter "children": [] e "primitive" preenchido com uma das primitivas permitidas:
   - Condições ("Condition"): {sorted(ALLOWED_CONDITIONS)}.
   - Ações ("Action"): {sorted(ALLOWED_ACTIONS)}.
5. Para cada objeto, use o padrão reativo de Seletores (Fallback) dentro de uma Sequence:
   - Selector 1: Condition(IsObjectDetected, target) -> Action(ExploreEnvironment, target)
   - Selector 2: Condition(IsNearObject, target) -> Action(MoveToObject, target)
   - Selector 3: Condition(IsHoldingObject, target) -> Action(PickObject, target)
   - Se (e somente se) o objeto deve ser entregue na base, acrescente:
     - Selector 4: Condition(IsAtBase) -> Action(ReturnToBase)
     - Action(DropObject, target)
6. Com MAIS DE UM objeto, a raiz é uma Sequence com um Selector por objeto, na ordem pedida:
   - Selector: Condition(IsObjectDelivered, objeto) -> Sequence(todo o padrão da regra 5 para esse objeto)
7. Retorne APENAS o JSON, sem texto adicional.
"""


LINEAR_PROMPT = f"""Você é um engenheiro de robótica autônoma especialista em planejamento de missões.
Sua tarefa é converter uma instrução em linguagem natural em uma sequência linear de ações em JSON válido.

REGRAS ESTRITAS:
1. {_GOALS_RULE}
2. O plano é uma lista "steps", executada em ordem, uma ação por vez.
3. Ações permitidas ("action"): {sorted(ALLOWED_ACTIONS)}.
4. Para cada objeto, use: ExploreEnvironment(target), MoveToObject(target), PickObject(target).
5. Se (e somente se) o objeto deve ser entregue na base, acrescente: ReturnToBase, DropObject(target).
6. Com MAIS DE UM objeto, repita a sequência completa para cada um, na ordem pedida.
7. Retorne APENAS o JSON, sem texto adicional.
"""

# Dois exemplos (só coletar; entregar dois em ordem), com objetos que não aparecem em nenhuma missão.
_EXAMPLES = [
    ("Pegue o livro que está na sala.", [{"mention": "livro", "object": "book", "deliver": False}]),
    ("Leve a escova de dentes para a base e, em seguida, o livro.",
     [{"mention": "escova de dentes", "object": "toothbrush", "deliver": True},
      {"mention": "livro", "object": "book", "deliver": True}]),
]


def _example(goals: list[dict], mode: str) -> str:
    tree = hand_written_bt(goals).model_dump(mode="json")
    if mode == "nogoals":
        names = " e ".join(g["object"] for g in goals)
        tree = {"mission_summary": f"Localizar e coletar {names}{' e levar à base' if goals[0]['deliver'] else ''}.",
                "root": tree["root"]}
    elif mode == "linear":
        steps = [{"action": a, "target": None if a == "ReturnToBase" else g["object"]} for g in goals
                 for a in ("ExploreEnvironment", "MoveToObject", "PickObject", *(("ReturnToBase", "DropObject") if g["deliver"] else ()))]
        tree = {"goals": tree["goals"], "steps": steps}
    return json.dumps(tree, ensure_ascii=False)


def _prompt(mode: str) -> str:
    rules = LINEAR_PROMPT if mode == "linear" else _bt_prompt(_SUMMARY_RULE if mode == "nogoals" else _GOALS_RULE)
    return rules + "".join(f"\nEXEMPLO - instrução: \"{text}\"\n{_example(goals, mode)}\n" for text, goals in _EXAMPLES)


MODES = {"bt": (_prompt("bt"), BehaviorTreePlan), "nogoals": (_prompt("nogoals"), SummaryTreePlan),
         "think": (_prompt("bt"), BehaviorTreePlan), "free": (_prompt("bt"), BehaviorTreePlan), "linear": (_prompt("linear"), LinearPlan)}


@dataclass
class PlanResult:
    plan: Optional[BehaviorTreePlan | LinearPlan]
    raw_output: str
    latency_ms: float
    is_valid: bool
    provider: str
    model: str
    error: Optional[str] = None
    stats: dict = field(default_factory=dict)  # tempos e tokens informados pelo servidor


def strip_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return text


class BaseLLMPlanner(ABC):
    provider_name: str = "base"
    model_name: str = "unknown"

    def __init__(self, mode: str = "bt"):
        self.mode = mode
        self.system_prompt, self.plan_cls = MODES[mode]

    @abstractmethod
    def _call_model(self, instruction: str, seed: Optional[int]) -> tuple[str, dict]:
        """Devolve (texto, estatísticas)."""

    def generate_plan(self, instruction: str, seed: Optional[int] = None) -> PlanResult:
        t0 = time.perf_counter()
        raw, stats, plan, error = "", {}, None, None
        try:
            raw, stats = self._call_model(instruction, seed)
            plan = self.plan_cls.model_validate_json(strip_fences(raw))
        except Exception as exc:  # erro de rede ou de validação: ambos viram plano inválido, com a causa
            error = f"{type(exc).__name__}: {exc}"
        return PlanResult(plan, raw, (time.perf_counter() - t0) * 1000.0, plan is not None,
                          self.provider_name, self.model_name, error, stats)


class OllamaPlanner(BaseLLMPlanner):
    def __init__(self, model: Optional[str] = None, host: Optional[str] = None, mode: str = "bt"):
        super().__init__(mode)
        self.provider_name = "ollama"
        self.model_name = model or os.getenv("OLLAMA_MODEL", "qwen3:1.7b")
        self.host = host or os.getenv("OLLAMA_HOST", "http://localhost:11434")

    def _call_model(self, instruction: str, seed: Optional[int]) -> tuple[str, dict]:
        import ollama

        options = {"temperature": TEMPERATURE, "num_predict": NUM_PREDICT, "num_ctx": NUM_CTX}
        if self.mode == "think":
            options["num_predict"] = NUM_CTX  # a cadeia de raciocínio também consome a saída
        if self.model_name in CPU_ONLY:
            options["num_gpu"] = 0
        if seed is not None:
            options["seed"] = seed
        r = ollama.Client(host=self.host).chat(
            model=self.model_name,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": f"Instrução da missão: {instruction}"},
            ],
            format=None if self.mode == "free" else self.plan_cls.model_json_schema(),
            think=self.mode == "think",
            options=options,
        )
        stats = {k: round((r.get(f"{k}_duration") or 0) / 1e6, 1) for k in ("total", "load", "prompt_eval", "eval")}
        stats |= {"prompt_tokens": r.get("prompt_eval_count") or 0, "tokens": r.get("eval_count") or 0,
                  "done_reason": r.get("done_reason")}
        return r["message"]["content"], stats


class GeminiPlanner(BaseLLMPlanner):
    """
    `schema_via` escolhe como o esquema vai para a API: None (só JSON no MIME type; padrão),
    "response_schema" (o SDK 3.11.1 perde a recursão: children sai com items = {}),
    "response_json_schema" (o JSON Schema segue com $ref, mas children é opcional e o modelo o omite) ou
    "json_schema_required" (idem, com todos os campos do nó obrigatórios). Ver src/diagnostics.py.
    """

    def __init__(self, model: Optional[str] = None, api_key: Optional[str] = None, mode: str = "bt",
                 schema_via: Optional[str] = None, max_attempts: int = 5):
        super().__init__(mode)
        self.provider_name = "gemini"
        self.model_name = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.schema_via = schema_via
        self.max_attempts = max_attempts
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY não definida no ambiente (.env).")

    def _call_model(self, instruction: str, seed: Optional[int]) -> tuple[str, dict]:
        from google import genai
        from google.genai import types

        schema = {}
        if self.schema_via == "response_schema":
            schema = {"response_schema": self.plan_cls}
        elif self.schema_via == "response_json_schema":
            schema = {"response_json_schema": self.plan_cls.model_json_schema()}
        elif self.schema_via == "json_schema_required":
            js = self.plan_cls.model_json_schema()
            js["$defs"]["BTNodeSpec"]["required"] = list(js["$defs"]["BTNodeSpec"]["properties"])
            schema = {"response_json_schema": js}
        config = types.GenerateContentConfig(
            system_instruction=self.system_prompt,
            temperature=TEMPERATURE,
            seed=seed,
            max_output_tokens=NUM_PREDICT,
            response_mime_type="application/json",
            thinking_config=types.ThinkingConfig(thinking_level="minimal"),
            **schema,
        )
        client = genai.Client(api_key=self.api_key)
        waited = 0.0
        for attempt in range(1, self.max_attempts + 1):
            t0 = time.perf_counter()
            try:
                r = client.models.generate_content(
                    model=self.model_name, contents=f"Instrução da missão: {instruction}", config=config)
                u = r.usage_metadata
                return r.text or "", {
                    "attempts": attempt, "backoff_ms": round(waited * 1000),
                    "last_call_ms": round((time.perf_counter() - t0) * 1000, 1),
                    "prompt_tokens": u.prompt_token_count, "tokens": u.candidates_token_count,
                    "thought_tokens": u.thoughts_token_count or 0,
                }
            except Exception as exc:
                transient = any(c in str(exc).upper() for c in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED"))
                if not transient or attempt == self.max_attempts:
                    raise
                time.sleep(3.0 * attempt)
                waited += 3.0 * attempt
        raise RuntimeError("max_attempts deve ser >= 1")


class MockPlanner(BaseLLMPlanner):
    """Planejador por palavras-chave, para testar o pipeline sem rede nem Ollama."""

    provider_name, model_name = "mock", "deterministic-mock"

    def _call_model(self, instruction: str, seed: Optional[int]) -> tuple[str, dict]:
        lower = instruction.lower()
        target = next((c for c in ("cell phone", "cup", "bottle", "chair") if c in lower), "bottle")
        deliver = any(k in lower for k in ("base", "retorne", "volta", "return"))
        return hand_written_bt([{"object": target, "deliver": deliver}]).model_dump_json(), {}


def create_planner(provider: Optional[str] = None, model: Optional[str] = None, mode: str = "bt") -> BaseLLMPlanner:
    selected = (provider or os.getenv("PROVIDER", "ollama")).strip().lower()
    if selected == "ollama":
        return OllamaPlanner(model=model, mode=mode)
    if selected == "gemini":
        return GeminiPlanner(model=model, mode=mode)
    if selected == "mock":
        return MockPlanner()
    raise ValueError(f"Provedor desconhecido: '{selected}'. Use 'ollama', 'gemini' ou 'mock'.")

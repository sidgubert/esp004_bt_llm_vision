# Controle interpretável de robô móvel com BTs validadas, geradas por LLMs compactos

<!-- identidade -->
Projeto final da disciplina **ESP004 — Sistemas Autônomos Robóticos** (PPGESP / IFBA, Campus Vitória da Conquista).
Autores: Sidnelson Gubert, José Alberto Díaz Amado e João Erivando Soares Marques.
<!-- /identidade -->

Um LLM local (Ollama) ou em nuvem (Gemini) converte uma instrução em português em uma árvore de comportamento (BT) em JSON.
A BT só é executada se passar por três barreiras:

1. **decodificação restrita** pelo JSON Schema (Ollama);
2. **regras estruturais** em Pydantic: primitivas, folhas e alvos permitidos (`src/schema.py`);
3. **coerência com os objetivos declarados**: a árvore tem de perseguir os objetos que o próprio plano declarou no início.

A execução usa `py_trees` sem memória, num simulador 2D com sensor geométrico ou com YOLO11n sobre quadros renderizados.
O projeto não usa ROS 2.

## Instalação

Testado em Debian 13, Python 3.13 e GPU de 6 GB. Versões exatas em `requirements-lock.txt`.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && cp .env.example .env
```

```bash
ollama pull qwen3:1.7b
```

O artigo usa também `qwen3:0.6b`, `qwen3:4b`, `llama3.2:1b` e `granite3.3:2b`.

O Gemini é opcional e exige `GEMINI_API_KEY` no `.env`. O arquivo `yolo11n.pt` é baixado pelo Ultralytics no primeiro uso.

## Uso

Verificação rápida, sem LLM nem GPU:

```bash
.venv/bin/python -m tests.test_core
```

Uma missão, com vídeo (`--provider mock` dispensa o Ollama; `--use-yolo` troca o sensor geométrico pelo YOLO):

```bash
.venv/bin/python -m src.main --scenario S3_dynamic_perturbation --provider ollama --use-yolo --record media/demo.mp4
```

Os cenários S1 a S4 (`config/scenarios.json`) servem só à demonstração. O artigo usa as 20 missões de `config/missions.json`;
os prompts foram ajustados apenas com `config/missions_dev.json`, que tem outros objetos.

## Reproduzir o artigo

Cada etapa retoma de onde parou e grava em `results/`:

| Etapa | Comando (`.venv/bin/python -m ...`) | Saída |
|---|---|---|
| Planos (LLM) | `src.evaluate plan --seeds 3` (no artigo, `think_1.7b` e `bt_granite_2b` com `--seeds 1`) | `plans.jsonl` (texto cru, tempos, telemetria) |
| Execução, sensor geométrico | `src.evaluate simulate --seeds 3` | `episodes_geo.csv` |
| Execução com YOLO | `src.evaluate simulate --sensor yolo --seeds 3 --workers 3 --methods hand_bt bt_gemini bt_4b bt_1.7b linear_4b linear_1.7b` | `episodes_yolo.csv`, `yolo_detections.csv` |
| Linear com replanejamento | `src.evaluate replan --seeds 3` (e `--sensor yolo`) | `replans_*.jsonl` |
| Tabelas | `src.evaluate summary` | `summary_*.csv` |
| Latência, esquema, YOLO | `src.diagnostics latency`, `schema`, `yolo` | `latency_cold_warm.csv`, `schema_ref.csv`, `yolo_latency.csv` |
| Figuras | `paper.generate_figures` | `paper/figures/` |

Na RTX 2060, o Ollama 0.40.16 caiu com `CUDA error: illegal instruction` no `llama3.2:1b` (parte das chamadas, repetidas) e no
`granite3.3:2b` (quase todas; por isso ele roda na CPU). Quedas do servidor não contam como erro de planejamento.

`results/dev/` guarda o piloto com as instruções de desenvolvimento e as chamadas descartadas por queda do servidor.

`results/v1_2026-12-18/` guarda os dados da primeira versão do artigo (4 cenários, invalidação por oráculo).

## Código de terceiros

`py_trees` (BSD), Ultralytics YOLO (AGPL-3.0), Pydantic (MIT), Ollama Python (MIT), `google-genai` (Apache-2.0).
Figuras de `assets/sprites`: geradas por `scripts/make_sprites.py`, parte delas com glifos da Noto Color Emoji (OFL).

# Controle Interpretável de Robô Móvel via BTs Estruturadas por LLM e Percepção Visual

Projeto Final da disciplina **ESP004 — Sistemas Autônomos Robóticos** (PPGESP / IFBA — Campus Vitória da Conquista).

## 1. Visão Geral e Relação com o Seminário [S3]
Este repositório implementa um pipeline de controle robótico interpretável inspirado em *Interpretable Robot Control via Structured Behavior Trees and Large Language Models* (`arXiv:2508.09621`), combinando:
- **Planejamento Dual-Backend (Estratégia 3):** geração de Árvores de Comportamento (BTs) em JSON estruturado via **Ollama local** (`qwen3:1.7b`) ou **Gemini gratuito** (`gemini-3.5-flash-lite`), validado por esquema Pydantic.
- **Execução Reativa (`py_trees`):** compilação dinâmica da BT com nós de condição ligados à percepção visual.
- **Percepção Visual (`Ultralytics YOLO`):** detecção de objetos integrada ao *blackboard* do robô, suportando perturbações dinâmicas.
- **Mapeamento ROS 2:** cada módulo corresponde diretamente a um nó ROS 2 (`/llm_bt_planner_node`, `/yolo_perception_node`, `/bt_executor_node` e simulação `/cmd_vel`, `/odom`).

## 2. Instalação (Linux / Python 3.10+)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Configurando o Ollama (Local)
```bash
ollama pull qwen3:1.7b
```

### Configurando o Gemini (Nível Gratuito)
Gere uma chave em Google AI Studio e defina `GEMINI_API_KEY` no arquivo `.env`.

## 3. Como Executar

### Teste rápido (sem rede/Ollama)
```bash
python -m src.main --scenario S3_dynamic_perturbation --provider mock --record media/demo_mock.mp4
```

### Execução com Ollama Local ou Gemini
```bash
python -m src.main --scenario S3_dynamic_perturbation --provider ollama --record media/demo_ollama.mp4
python -m src.main --scenario S2_fetch_and_return --provider gemini --record media/demo_gemini.mp4
```
*(Adicione `--use-yolo` para ativar a inferência real do Ultralytics YOLO nos frames.)*

### Benchmark Quantitativo para o Artigo (Requisito R4)
```bash
python -m src.evaluate --providers ollama gemini --runs 5
```
Os resultados são salvos automaticamente em `results/benchmark_raw.csv`, `results/benchmark_summary.csv` e `results/benchmark_chart.png`.

## 4. Contribuição Própria (R5) e Código de Terceiros
- **Desenvolvido pelo autor:** esquema estruturado de BTs (`src/schema.py`), planejador dual Ollama/Gemini (`src/llm_planner.py`), compilador JSON→`py_trees` com nós de percepção visual (`src/bt_builder.py`), simulador 2D com perturbações dinâmicas (`src/simulator.py`) e suíte de benchmark (`src/evaluate.py`).
- **Bibliotecas de terceiros:** `py_trees` (BSD), `Ultralytics YOLO` (AGPL-3.0), `Pydantic` (MIT), `Ollama Python` (MIT), `google-genai` (Apache-2.0).

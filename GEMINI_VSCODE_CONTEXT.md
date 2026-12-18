# Contexto do Projeto — ESP004 (Para Continuidade com Gemini no VS Code)

> **Instrução para o Gemini no VS Code:** Leia este arquivo integralmente antes de sugerir alterações de código, rodar comandos ou redigir o artigo. Ele contém todas as regras da disciplina, a arquitetura já implementada neste repositório (`esp004_bt_llm_vision`) e os próximos passos pendentes.

---

## 1. Identificação do Projeto e Regras da Disciplina

* **Disciplina:** ESP004 — Sistemas Autônomos Robóticos (Semestre 2026.2)
* **Programa / Instituição:** Mestrado Profissional em Engenharia de Sistemas e Produtos (PPGESP) — Instituto Federal da Bahia (IFBA), Campus Vitória da Conquista, BA, Brasil.
* **Professores (coautores no artigo):** José Alberto Díaz Amado e João Erivando Soares Marques.
* **Autor (Individual):** Sidnelson Gubert.
* **Evento alvo de submissão:** CROS 2027 (3rd Brazilian Conference on Robotics) — Modelo IEEE Conference (A4, 2 colunas, 4 a 6 páginas, versões em **Português e Inglês**).
* **Artigo base do seminário ([S3]):** *Interpretable Robot Control via Structured Behavior Trees and Large Language Models* (`https://arxiv.org/abs/2508.09621`).
* **Peso:** 40% da nota final (Artigo: 4,0 pts | Implementação: 3,0 pts | Apresentação de 15 min: 3,0 pts).

### Requisitos Obrigatórios (R1–R5)
| Req. | Descrição | Como este projeto atende |
| :--- | :--- | :--- |
| **R1** | Integrar pelo menos 2 conteúdos da disciplina | Percepção visual com CNN (Ultralytics YOLO), Tomada de decisão com Árvores de Comportamento (`py_trees`), Simulação 2D com cinemática/desvio de obstáculos e mapeamento arquitetural para ROS 2. |
| **R2** | Relacionar-se com artigo do seminário | Adaptação e extensão de **[S3]** (`arXiv:2508.09621`) integrando percepção visual em tempo real como nós de condição (*Condition Nodes*) em BTs estruturadas geradas por LLMs. |
| **R3** | Implementação executável e reprodutível | Repositório Python reprodutível com `README.md`, `requirements.txt`, gravação de vídeo MP4 (até 3 min) e mapeamento explícito de nós/tópicos ROS 2 no artigo. |
| **R4** | Avaliação quantitativa com linha de base | Benchmark em `src/evaluate.py` comparando **Baseline Estática (`static_bt`)** vs. **Ollama Local (`qwen3:1.7b`)** vs. **Gemini Nuvem Gratuita (`gemini-3.5-flash-lite`)** em 4 cenários (incluindo perturbação dinâmica). |
| **R5** | Contribuição própria identificável | Esquema Pydantic de validação estrutural de BTs, planejador dual Ollama/Gemini, compilador JSON→`py_trees` conectado à percepção visual, simulador com perturbação dinâmica e suíte de avaliação. |

---

## 2. Arquitetura Implementada e Mapeamento ROS 2

O projeto foi implementado em **Python** (permitido pelo guia da disciplina desde que o artigo descreva a integração equivalente em ROS 2).

### Fluxo de Dados
1. **Instrução em Linguagem Natural** $ightarrow$ `src/llm_planner.py` (Ollama local ou Gemini gratuito) $ightarrow$ gera JSON aderente ao esquema `BehaviorTreePlan` (`src/schema.py`).
2. **Compilação da BT** $ightarrow$ `src/bt_builder.py` converte o JSON em uma árvore executável `py_trees` (`Sequence`, `Selector`, `Condition`, `Action`).
3. **Loop de Controle Reativo** (`src/main.py` / `src/evaluate.py`):
   * `src/simulator.py` atualiza o mundo e aplica perturbações dinâmicas (ex.: objeto muda de posição no passo 35).
   * `src/perception.py` executa detecção visual (YOLO real com `--use-yolo` ou sensor FOV simulado) e atualiza o *blackboard* (`env.known_objects`).
   * `tree.tick()` avalia as condições em tempo real e executa a ação correspondente.

### Tabela de Equivalência ROS 2 (para Seção III do Artigo)
| Módulo Python | Nó ROS 2 Equivalente | Interface ROS 2 (Tópicos / Serviços) |
| :--- | :--- | :--- |
| `src/llm_planner.py` | `/llm_bt_planner_node` | Serviço `/generate_bt` (`std_msgs/String` $ightarrow$ JSON/XML BT) |
| `src/perception.py` | `/yolo_perception_node` | Subscreve `/camera/image_raw` (`sensor_msgs/Image`); Publica `/detections` (`vision_msgs/Detection2DArray`) |
| `src/bt_builder.py` | `/bt_executor_node` | `py_trees_ros`; lê `/detections` e `/odom`, envia metas/comandos |
| `src/simulator.py` | Gazebo + Nav2 | Publica `/odom`, `/camera/image_raw`; Subscreve `/cmd_vel` (`geometry_msgs/Twist`) |

---

## 3. Estrutura do Repositório Atual (`esp004_bt_llm_vision/`)

```text
esp004_bt_llm_vision/
├── README.md                 # Guia de instalação, execução e créditos
├── requirements.txt          # py_trees, pydantic, ollama, google-genai, ultralytics, opencv, matplotlib, pandas
├── .env.example              # Template de variáveis (PROVIDER, OLLAMA_MODEL, GEMINI_API_KEY, YOLO_MODEL)
├── config/
│   └── scenarios.json        # 4 cenários: S1_simple_fetch, S2_fetch_and_return, S3_dynamic_perturbation, S4_multi_object_priority
├── src/
│   ├── __init__.py
│   ├── schema.py             # Modelos Pydantic (BTNodeSpec, BehaviorTreePlan) e primitivas permitidas
│   ├── llm_planner.py        # Estratégia 3: OllamaPlanner, GeminiPlanner, MockPlanner + create_planner()
│   ├── perception.py         # VisualPerception (Ultralytics YOLO real + modo simulado FOV)
│   ├── simulator.py          # MobileRobotSimulator (obstáculos, perturbação dinâmica, render OpenCV/MP4)
│   ├── bt_builder.py         # Compilador JSON -> py_trees (4 Conditions + 5 Actions)
│   ├── baseline.py           # Linha de base: Static BT fixa para 'bottle' sem retorno à base
│   ├── main.py               # Execução individual + impressão ASCII da BT + gravação MP4
│   └── evaluate.py           # Benchmark R4 -> gera benchmark_raw.csv, benchmark_summary.csv e benchmark_chart.png
├── results/                  # Saída dos CSVs e gráficos do benchmark
└── media/                    # Saída dos vídeos MP4 da demonstração (até 3 min)
```

### Primitivas da BT (`src/schema.py` e `src/bt_builder.py`)
* **Condições (`ALLOWED_CONDITIONS`):** `IsObjectDetected`, `IsNearObject`, `IsHoldingObject`, `IsAtBase`.
* **Ações (`ALLOWED_ACTIONS`):** `ExploreEnvironment`, `MoveToObject`, `PickObject`, `ReturnToBase`, `DropObject`.

---

## 4. Ambiente Local e Comandos de Execução

* **Hardware local de referência:** Laptop com GPU NVIDIA RTX 2060 (6 GB VRAM), 32 GB RAM, Debian Linux.
* **Estratégia 3 (Dual-Backend):**
  * **Ollama Local:** `qwen3:1.7b` (1,4 GB — menor modelo com 100% de acurácia nos 4 cenários; cabe com ampla folga nos 6 GB de VRAM junto com o `yolo11n.pt`).
  * **Gemini Gratuito (Google AI Studio):** `gemini-3.5-flash-lite` (sem custo, via `GEMINI_API_KEY` no `.env`).

### Setup Inicial no Terminal do VS Code
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Editar .env com GEMINI_API_KEY e conferir OLLAMA_MODEL=qwen3.5:4b
ollama pull qwen3.5:4b
```

### Testes e Gravação da Demonstração
```bash
# 1. Validação rápida offline (sem LLM/rede)
python -m src.main --scenario S3_dynamic_perturbation --provider mock --record media/demo_mock.mp4

# 2. Execução com Ollama local + YOLO real
python -m src.main --scenario S3_dynamic_perturbation --provider ollama --use-yolo --record media/demo_ollama.mp4

# 3. Execução com Gemini gratuito
python -m src.main --scenario S2_fetch_and_return --provider gemini --record media/demo_gemini.mp4
```

### Benchmark Quantitativo (Gera os dados reais do Artigo — Requisito R4)
```bash
python -m src.evaluate --providers ollama gemini --runs 5
```
*Saídas geradas:* `results/benchmark_raw.csv`, `results/benchmark_summary.csv` e `results/benchmark_chart.png`.

---

## 5. Checklist de Próximas Etapas (Para Trabalhar com o Gemini no VS Code)

### Fase A — Validação e Experimentos (Código) [CONCLUÍDA]
- [x] Rodar `python -m src.main --provider mock` para confirmar que o ambiente virtual e as dependências estão ok.
- [x] Testar `--provider ollama` (`qwen3:1.7b`) e `--provider gemini` (`gemini-3.5-flash-lite`) nos 4 cenários de `config/scenarios.json`.
- [x] Ajustar `SYSTEM_PROMPT` em `src/llm_planner.py` (adicionado 1 exemplo *few-shot* com alvo distinto `"book"`, `think=False` no Qwen3, tratamento de truncamento recursivo do `response_schema` no Gemini e memória de contorno de obstáculos em `src/simulator.py`).
- [x] Rodar o benchmark completo (`python -m src.evaluate --providers ollama gemini --runs 5`) e salvar os resultados reais em `results/`.
- [x] Gravar o vídeo final da demonstração (até 3 min) em `media/ESP004_Gubert_Demo.mp4` (`--provider ollama --use-yolo`).

### Fase B — Artigo Científico em LaTeX (Modelo IEEE / CROS 2027) [CONCLUÍDA]
- [x] Criar pasta `paper/` com template IEEE Conference (A4, 2 colunas), sem texto de orientação nem linha de copyright.
- [x] Redigir versão em **Português** (`paper/artigo_pt.tex` e `paper/artigo_pt.pdf`, 6 páginas) contendo:
  - Resumo (223 palavras) + 6 Palavras-chave.
  - I. Introdução (motivação, problema, objetivo e lista explícita de contribuições).
  - II. Trabalhos Relacionados (citação e discussão de **[S3]** `arXiv:2508.09621` / *IEEE Access* 2025 e 11 referências verificadas no estilo IEEE).
  - III. Fundamentação e Metodologia (diagrama vetorial TikZ de arquitetura, esquema estruturado da BT e tabela de mapeamento ROS 2).
  - IV. Implementação e Experimentos (plataforma, 4 cenários, métricas, seleção empírica 0,6B/1,7B/4B e linha de base `static_bt`).
  - V. Resultados e Discussão (tabela com média ± desvio-padrão e mediana de `benchmark_raw.csv`/`benchmark_summary.csv`, figuras `benchmark_pt.pdf` e `sim_s3_pt.png`, análise de latência local vs. nuvem e limitações).
  - VI. Conclusão e Trabalhos Futuros.
  - Agradecimentos: declaração explícita de uso de IA (Anexo B do Guia) especificando ferramentas e seções revisadas.
- [x] Traduzir integralmente para **Inglês** (`paper/artigo_en.tex` e `paper/artigo_en.pdf`, 6 páginas, Abstract com 186 palavras), incluindo tradução dos rótulos das figuras e diagramas (`benchmark_en.pdf` e `sim_s3_en.png`).

### Fase C — Apresentação (15 minutos) e Entrega
- [ ] Montar slides (`ESP004_Gubert_Apresentacao.pdf`, fonte $\ge 20	ext{ pt}$) seguindo o roteiro de 8 blocos do guia (14,5 min total, incluindo vídeo de até 3 min).
- [ ] Conferir padrão de nomes no Google Classroom:
  - `ESP004_Gubert_Apresentacao.pdf`
  - `ESP004_Gubert_Codigo.zip` (e/ou link do GitHub)
  - `ESP004_Gubert_Demo.mp4`

---

## 6. Regras de Ouro para o Gemini no VS Code
1. **Nunca inventar resultados ou referências:** todos os números no artigo devem vir diretamente de `results/benchmark_raw.csv` e `results/benchmark_summary.csv`.
2. **Não prometer execução em nuvem para o robô:** o pipeline local (Ollama + YOLO + `py_trees`) roda 100% na máquina local; o Gemini é usado apenas como backend comparativo de planejamento via API gratuita.
3. **Manter reprodutibilidade:** qualquer nova dependência adicionada ao código deve ser refletida imediatamente em `requirements.txt` e `README.md`.

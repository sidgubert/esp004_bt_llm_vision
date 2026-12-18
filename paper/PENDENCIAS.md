# Pendências antes da submissão (CROS 2027)

Os comentários `% TODO[AUTOR]` / `TODO[AUTHOR]` já foram resolvidos e removidos dos dois `.tex`. O detalhamento de cada item está em [VERIFICACAO_PENDENTE.md](../VERIFICACAO_PENDENTE.md).

## Dados que só você tem

- [x] **Latência do YOLO**: 11,45 ± 1,85 ms em 64 quadros de S3, com pré e pós-processamento (`src/diagnostics.py` → `results/yolo_s3_latency.csv`).
- [x] **Estudo de escala (0,6B / 1,7B / 4B)**: `N = 4` por modelo, com os tempos de geração (`results/preliminary_scaling.csv`).
- [x] **">120 s" do modo de raciocínio**: substituído pela ablação medida (`results/thinking_ablation.csv`). O caso de 120 s ficou mencionado como não registrado em log.
- [x] **Causa do aquecimento da GPU**: mantida como hipótese não instrumentada (opção 1), com a diferença de 35 W para 85 W explicada.
- [x] **Profundidade do truncamento no Gemini**: raiz = 0, conferido no `google-genai` 3.11.1.

## Reprodutibilidade

- [x] **Link público do código e dos dados**: contribuição 4. *Só fica acessível depois do push para o GitHub.*
- [x] **Versões exatas**: Ollama 0.40.16, digest `8f68893c685c`, consultas em 18/12/2026 e `requirements-lock.txt`.

## Referências

- [x] **Citações que faltavam**: py_trees, Pydantic, Ollama, Nav2 e `gemini-3.5-flash-lite`.
- [x] **Chekam et al.**: volume, páginas e 94% conferidos.
- [x] **Iovino et al.**: "mais de 160 trabalhos" (166 na contagem do arXiv).
- [x] **Cao e Lee**: as duas caracterizações estão corretas; local de publicação corrigido para AAAI-MAKE 2023, CEUR vol. 3433.
- [x] **Ultralytics YOLO11**: formato oficial, v11.0.0.

## Fechamento

- [x] **Balanceamento da última página**: `\IEEEtriggeratref{2}` no EN; no PT as colunas já terminam juntas.
- [ ] **Limite de páginas e template do CROS 2027**: os dois artigos têm 6 páginas (a Tabela I saiu e a declaração de IA foi condensada). Conferir o limite do evento, se ele fixa um limite para o resumo (hoje o PT tem 245 palavras e o EN, 247, dentro das 250 que o IEEE recomenda) e se aceita `\pagestyle{empty}`.
- [x] **Remover os comentários `TODO[AUTOR]`**.

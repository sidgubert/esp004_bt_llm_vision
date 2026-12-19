# Pendências antes da submissão (CROS 2027)

Os comentários `% TODO[AUTOR]` / `TODO[AUTHOR]` já foram resolvidos e removidos dos dois `.tex`. O detalhamento de cada item está em [VERIFICACAO_PENDENTE.md](../VERIFICACAO_PENDENTE.md).

## Dados que só você tem

- [x] **Latência do YOLO**: 11,45 ± 1,85 ms em 64 quadros de S3, com pré e pós-processamento (`src/diagnostics.py` → `results/yolo_s3_latency.csv`).
- [x] **Estudo de escala (0,6B / 1,7B / 4B)**: `N = 4` por modelo, com os tempos de geração (`results/preliminary_scaling.csv`).
- [x] **">120 s" do modo de raciocínio**: substituído pela ablação medida (`results/thinking_ablation.csv`). O caso de 120 s ficou mencionado como não registrado em log.
- [x] **Causa do aquecimento da GPU**: mantida como hipótese não instrumentada (opção 1), com a diferença de 35 W para 85 W explicada.
- [x] **Profundidade do truncamento no Gemini**: raiz = 0, conferido no `google-genai` 3.11.1.

## Reprodutibilidade

- [x] **Link público do código e dos dados**: contribuição 4. Publicado no GitHub em 18/12/2026 (9f0a438).
- [x] **Versões exatas**: Ollama 0.40.16, digest `8f68893c685c`, consultas em 18/12/2026 e `requirements-lock.txt`.

## Referências

- [x] **Citações que faltavam**: py_trees, Pydantic, Ollama, Nav2 e `gemini-3.5-flash-lite`.
- [x] **Chekam et al.**: volume, páginas e 94% conferidos.
- [x] **Iovino et al.**: "mais de 160 trabalhos" (166 na contagem do arXiv).
- [x] **Cao e Lee**: as duas caracterizações estão corretas; local de publicação corrigido para AAAI-MAKE 2023, CEUR vol. 3433.
- [x] **Ultralytics YOLO11**: formato oficial, v11.0.0.

## Fechamento

- [x] **Balanceamento da última página**: `\IEEEtriggeratref{2}` no EN; no PT as colunas já terminam juntas.
- [ ] **Limite de páginas e template do CROS 2027**: os dois artigos têm 6 páginas (a Tabela I saiu e a declaração de IA foi condensada). O guia da disciplina pede IEEE Conference A4, de 4 a 6 páginas, sem linha de copyright, e resumo de 150 a 250 palavras (hoje o PT tem 245 e o EN, 247); os dois artigos atendem. Antes de submeter, conferir na chamada do CROS 2027 os limites do evento e se ele aceita `\pagestyle{empty}`.
- [x] **Remover os comentários `TODO[AUTOR]`**.

## Guia da disciplina (ESP004), conferido em 18/12/2026

Entregas no Classroom (§7), até o início da sessão de 18/12:

- [ ] **Vídeo** `ESP004_Gubert_Demo.mp4`, até 3 min: o roteiro está em [ROTEIRO_VIDEO.md](../ROTEIRO_VIDEO.md); falta gravar e pôr o link no README.
- [ ] **Slides** `ESP004_Gubert_Apresentacao.pdf`: existem (13 slides, fonte em `presentation/`, ainda fora do Git). Alinhar ao artigo revisado:
  - os slides 1 e 6 dizem que a realimentação vem da "percepção visual"; no artigo, ela vem do sensor geométrico, e o YOLO só atribui o escore de confiança;
  - no slide 9, 1,4 GB é o tamanho do modelo, não a VRAM (o processo do Ollama usou cerca de 1,7 GB), e quem trunca o `$ref` recursivo é o SDK `google-genai`, não a API;
  - no slide 10, o vídeo é gravado, não "ao vivo".
- [ ] **Código**: link do GitHub e/ou `ESP004_Gubert_Codigo.zip` (pode sair de `git archive`, sem `.env` nem `.venv`).
- [ ] **README** (§4.2):
  - acrescentar os autores, o sistema operacional e a versão do Python usados;
  - avisar que o projeto não usa ROS 2 nem `colcon build`;
  - citar o `requirements-lock.txt` e o comando `python -m src.diagnostics`;
  - pôr o link do vídeo;
  - corrigir as linhas 9, 10 e 49: o YOLO não alimenta o *blackboard*, e o mapeamento ROS 2 é só proposto.

Artigo:

- [ ] **E-mail institucional** (§5.1): hoje aparece um Gmail.
- [ ] **Declaração de IA** (§5.3): o guia pede a ferramenta, as seções em que foi usada e o nível. Hoje ela diz as ferramentas e as tarefas, mas não as seções.
- [ ] **ROS 2** (§2.2, "nós, tópicos, mensagens"): a Fig. 1 traz nós e tópicos, mas nenhum tipo de mensagem.
- [ ] **Fontes das figuras ≥ 8 pt** (§5.4): as Figs. 2 e 3 saem com cerca de 4,5 pt (desenhadas com 7 pol. e reduzidas à metade numa coluna); a Fig. 1, entre 5,5 e 7,6 pt. Refazer as figuras aumenta a altura delas, e o PT não tem folga na página 6.

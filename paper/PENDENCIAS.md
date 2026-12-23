# Pendências antes da submissão (CROS 2027)

Situação em 23/12/2026, depois da revisão de 22/12. A versão entregue na disciplina (18/12) está no commit 1ce009a.
Nota da nova avaliação: [AVALIACAO_2026-12-23.md](AVALIACAO_2026-12-23.md).

## Só você pode fazer

- [ ] **Confirmar a lista de autores e a ordem** com o orientador. Está em `paper/identity.tex` (EN) e no início de `paper/artigo_pt.tex`.
- [ ] **Ler o artigo inteiro e conferir a declaração de IA.** O CROS pede o sistema e as seções afetadas; o texto diz que o Claude Code reescreveu o código, redigiu as 20 instruções do benchmark, rodou os experimentos e redigiu e editou todas as seções. Confira também se as 20 instruções de `config/missions.json` fazem sentido para vocês.
- [ ] **Repositório público.** Um revisor pode achar `github.com/sidgubert/esp004_bt_llm_vision` numa busca pelo tema. Deixe-o privado até a decisão ou aceite o risco.
- [ ] **Link anônimo do código (opcional).** `bash scripts/make_anonymous.sh` gera `dist/anonymous.zip`, que pode ir como material suplementar ou para um serviço de repositório anônimo. Com um link, troque o texto de `\repolink` em `artigo_en.tex`.
- [ ] **Enviar pelo CMT até 28/12/2026**: PDF em inglês, no máximo 6 páginas com referências. Chamada: <https://www.sbrobotica.org/cros2027/call_for_papers.html>.
- [ ] **Se aceito**: `\anonymousfalse` em `artigo_en.tex`, com o e-mail institucional em `identity.tex` (hoje há um Gmail).

## Não mudou com esta revisão

- Slides, roteiros e vídeo da disciplina descrevem a versão de 18/12 (4 cenários, sensor geométrico). Não use os números deles junto com os do artigo novo.
- `VERIFICACAO_PENDENTE.md` documenta as conferências da versão de 18/12.

## O que cada item da revisão virou

| Item da revisão | Onde está agora |
|---|---|
| 1. Inglês, duplo-cego, 6 páginas | `artigo_en.tex` é anônimo por padrão (`\anonymoustrue`); autores em arquivo separado; `make_anonymous.sh` falha se achar identificação |
| 2. Percepção visual e Q2 | YOLO11n sobre quatro vistas renderizadas, na malha; taxa de detecção relatada; invalidação só pela regra de 1,5 m; "Visual Perception" e ROS 2 saíram do título e do resumo |
| 3. Linhas de base | BT escrita à mão, plano linear do mesmo LLM com e sem replanejamento, saída livre sem esquema, e ablação sem objetivos declarados |
| 4. Amostra | 20 instruções de cinco tipos, 3 sementes, cenários sorteados, ordem aleatória, ICs por instrução, erros por tipo |
| 5. Q1 | 60 planos por modelo (Qwen3 0,6B/1,7B/4B, Llama 3.2 1B e Gemini); 20 do Granite 3.3 2B, na CPU, porque o Ollama cai com ele nesta GPU |
| 6. Latência | Frio e quente separados, decomposição do tempo, telemetria da GPU em cada chamada; na nuvem, qualidade separada de disponibilidade |
| 7. Apresentação | Coluna de colisões, resumo mais curto, achado do esquema com contagem e profundidade, tabela comparativa, refs. [5] e [12] conferidas |

# Checklist de Verificação Pendente — Artigo IEEE (Fase B)

> Este checklist trata da versão de 18/12/2026. O artigo foi refeito em 23/12/2026; a situação atual está em [PENDENCIAS.md](paper/PENDENCIAS.md).

Status em 18/12/2026. Os itens 1 a 7 foram aplicados em [artigo_pt.tex](paper/artigo_pt.tex) e [artigo_en.tex](paper/artigo_en.tex), e não resta nenhum `% TODO` nos dois arquivos. Os dois artigos têm 6 páginas. O push para o GitHub foi feito em 18/12/2026 (item 4). Faltam as decisões listadas no fim do item 7 e os pontos do guia da disciplina, listados em [PENDENCIAS.md](paper/PENDENCIAS.md).

---

## 1. Origem da medida do YOLO (`P0-03`) — ✅ concluído
- Seção V-B e Conclusão citam [src/diagnostics.py](src/diagnostics.py): 64 quadros de `S3_dynamic_perturbation` com `qwen3:1.7b` residente (4,2 GB de VRAM em uso), 1 quadro de aquecimento descartado, latência com pré-processamento, inferência e pós-processamento (NMS): **11,45 ± 1,85 ms** (mediana 10,87 ms; máx. 20,70 ms).
- O valor antigo (`11,38 ± 0,28 ms`, 87,9 FPS) foi removido.
- Acrescentado: no modo híbrido, o YOLO só atribui o escore de confiança aos objetos que já estão no raio de 4,2 m (`src/perception.py`, escore padrão 0,92). Ele não decide quais objetos entram no *blackboard*. A limitação 2 foi reescrita no mesmo sentido.

## 2. Estudo de escala e `>120 s` (`P0-04`) — ✅ concluído
- Seção IV-A: `N = 4` execuções por modelo; latência média de 3,28 / 4,96 / 8,76 s (0,6B / 1,7B / 4B). O texto diz que os ensaios originais não foram registrados e que a comparação foi repetida com `src/diagnostics.py`.
- **Correção factual:** no registro, o `qwen3:0.6b` falhou em S4 porque a árvore foi **rejeitada pelo validador** (`valid_bt = 0`). O texto antigo dizia que ele escolhia o distrator.
- O `>120 s` foi substituído pela ablação medida (1,7B: 5,03 → 14,20 s; 4B: 7,42 → 62,96 s, com 3944 contra 449 tokens). O timeout de 120 s continua mencionado como caso não registrado em log (4B carregado a frio, sob 35 W).
- A coluna `vram_after_mib` do CSV de escala **não** foi usada: é o `memory.used` da GPU inteira, com outros modelos do Ollama ainda carregados, e não o consumo de cada modelo.

## 3. Referências (`P0-13` e `P1-03`) — ✅ concluído
- Conferido nas fontes (Crossref, arXiv, CEUR-WS, documentação oficial):
  - Chekam et al.: *IEEE Access*, vol. 13, pp. 200905–200916, 2025, e os 94% conferem.
  - Iovino et al.: 166 artigos (arXiv v2, contagem de 24/04/2020). O texto agora diz "mais de 160 trabalhos".
  - **Cao & Lee (corrigido):** AAAI 2023 *Spring* Symposium (AAAI-MAKE), CEUR **vol. 3433**. A bibliografia dizia *Fall Symp. / AI-HRI*, e este checklist dizia vol. 3585; os dois estavam errados. Os modelos usados foram GPT-3 `text-davinci-003` e ChatGPT. PT e EN agora dizem o mesmo: sem biblioteca predefinida de primitivas e com domínios distintos.
  - YOLO11: formato da página oficial (Jocher & Qiu, "Ultralytics YOLO11", v11.0.0, 2024).
  - BTGenBot: IROS 2024, pp. 9684–9690, no lugar da citação do arXiv.
- Referências novas: Pydantic (Colvin et al., "Pydantic Validation", 2.14.4), py_trees (Stonier, Usmani e Staniaszek, 2.6.0), Ollama (0.40.16), Gemini 3.5 Flash-Lite (documentação em `aistudio.google.com`, acesso em 18/12/2026) e Nav2 (Macenski et al., IROS 2020, pp. 2718–2725).
- A bibliografia foi reordenada pela ordem de citação (padrão IEEE) e os veículos foram abreviados no padrão IEEE.
- **Bug corrigido:** o `% TODO (P1-03)` estava no meio da linha e comentava a frase do BTGenBot (Izzo et al.), que nunca aparecia no PDF; a referência [8] ficava sem citação. A frase foi restaurada e conferida no original (LoRA, até 7B, nove tarefas com navegação e manipulação). "Alta conformidade sintática" virou "resultados satisfatórios", que é o que o artigo afirma.

## 4. Link de código/dados e lock de versões (`P0-14`) — ✅ concluído
- A URL do repositório está na contribuição 4. A Seção IV traz `requirements-lock.txt`, Ollama 0.40.16 (servidor e CLI conferidos), o digest `8f68893c685c` e a data de 18/12/2026. O modelo foi baixado às 12:46, antes do benchmark das 13:12, então é o mesmo digest.
- ✅ **Publicado:** o autor fez o push do próprio terminal em 18/12/2026 (`git push -u origin --all`). O `git ls-remote` mostrou `main` e `paper/revisao-backlog-p0-p2` em 9f0a438 no GitHub. Num clone limpo, usando o `.venv` já instalado, rodaram com sucesso e sem colisões o teste rápido do README (modo `mock`) e os cenários S3 e S4 com o Ollama.

## 5. Logs de GPU e regime bimodal (`P0-10`) — ✅ opção 1 aplicada
- Os dados atuais foram mantidos. A Seção V-C diz que o benchmark não registrou telemetria da GPU nem logs do Ollama e que as medições complementares (85 W, GPU aquecida) não reproduzem aquela condição. A Seção IV explica os 35 W do benchmark contra os 85 W das medições complementares (notebook na rede elétrica).
- "Estação" virou "notebook": o equipamento tem bateria e adaptador, o que explica os perfis de 35 W e 85 W.
- A opção 2 (reexecutar `src/evaluate.py` em ordem aleatória, com log de `nvidia-smi`) continua possível, mas mudaria tabelas, figuras e a Seção V.

## 6. Convenção de profundidade no `google-genai` (`P0-15`) — ✅ concluído
- Reproduzido com `google-genai` 3.11.1 (`_transformers.t_schema`): só a raiz (profundidade 0) é restringida, e `root.children` sai com `"items": {}`. O texto agora diz: raiz = 0, itens irrestritos a partir da profundidade 1, folhas inválidas rejeitadas na profundidade 2.

## 7. Finalização LaTeX e Git
- [x] Nenhum `% TODO` restante nos `.tex`.
- [x] Recompilado (2 passadas de `pdflatex`), sem *Overfull hbox* e sem referências indefinidas.
- [x] **PT e EN com 6 páginas.** As correções somavam cerca de 31 linhas no PT, que tinha só 8 livres. Com aprovação dos autores, a Tabela I (mapeamento ROS 2 proposto, já mostrado na Fig. 1) saiu dos dois artigos, e Agradecimentos/Declaração de IA foram condensados.
- [x] Declaração de uso de IA atualizada: agora inclui o Claude Code (Anthropic), usado nesta revisão (edição do texto e conferência das referências).
- [x] Seção III-B: removida a afirmação de que o validador exige `primitive = null` em nós compostos. O [src/schema.py](src/schema.py) verifica apenas a existência de ao menos um filho.
- [x] Balanceamento da última página: no PT não é necessário (colunas terminam a 718,6 e 716,6 pt). No EN, `\IEEEtriggeratref{2}` dá o melhor equilíbrio possível (579 contra 446 pt) sem deixar o título "References" sozinho no pé da coluna. O resto do desnível é texto do corpo.
- [x] `GEMINI_VSCODE_CONTEXT.md`: as setas `$\rightarrow$` tinham sido gravadas com CR (o `\r`) e depois viraram quebra de linha. Foram substituídas por `→`.
- [x] Commits na branch `paper/revisao-backlog-p0-p2` e `main` avançado por *fast-forward*.
- [x] Push para o GitHub (repositório público): `main` e a branch de revisão em 9f0a438; ver item 4.

### Ainda em aberto (decisão dos autores)
- [ ] E-mails: o guia da disciplina (§5.1) pede e-mail institucional, e hoje só aparece o Gmail do primeiro autor.
- [x] Resumo, contribuição 3 e fim dos Trabalhos Relacionados reformulados. Antes, diziam que o YOLO11n fechava a malha com o *blackboard*; pelo código, no modo híbrido ele só atribui o escore de confiança (ver item 1). Agora a realimentação vem do sensor geométrico, e o YOLO11n aparece como medição separada (11,45 ± 1,85 ms por quadro, com o modelo local na mesma GPU), com a presença dos objetos vinda do sensor geométrico. Os dois artigos continuam com 6 páginas.
- [x] Resumo do PT reduzido de 293 para 245 palavras só com mudanças de redação, sem perder conteúdo; segue equivalente ao do EN (247 palavras). O IEEE recomenda de 150 a 250.
- [ ] Antes de submeter ao CROS 2027, conferir na chamada do evento o limite de páginas, o limite do resumo e se aceita `\pagestyle{empty}`. Para a disciplina, o guia já fixa modelo IEEE Conference A4, de 4 a 6 páginas, sem linha de copyright e resumo de 150 a 250 palavras, e os dois artigos atendem.
- [ ] (Opcional) P0-10, opção 2: reexecutar o benchmark em ordem aleatória, com telemetria da GPU.

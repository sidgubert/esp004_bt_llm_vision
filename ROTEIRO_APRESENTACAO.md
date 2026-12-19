# Roteiro da Apresentação — Projeto Final ESP004

- **Arquivo de slides:** `ESP004_Gubert_Apresentacao.pdf` (13 slides)
- **Vídeo de demonstração:** `media/ESP004_Gubert_Demo.mp4` (até 3 min)
- **Tempo máximo:** 15 min (aviso aos 13 min; encerramento aos 15 min)
- **Meta de ensaio:** ~14 min 30 s (11 min 30 s de fala + 2 min 50 s de vídeo)
- **Data / Local:** 18/12/2026, via Google Meet

---

## Checklist pré-apresentação (Seção 6.3 do Guia)

- [ ] Entrar no Google Meet **10 minutos antes** e testar compartilhamento de tela e **áudio da aba/janela** para o vídeo.
- [ ] Manter a **câmera ligada** durante toda a apresentação.
- [ ] Deixar `ESP004_Gubert_Apresentacao.pdf` aberto em tela cheia (PDF de reserva já é o arquivo principal).
- [ ] Deixar `media/ESP004_Gubert_Demo.mp4` pronto no VLC (ou em aba do navegador com áudio ativado) na cena inicial.
- [ ] Ensaiar com cronômetro observando os marcos de tempo abaixo.

---

## Resumo de Tempo por Bloco

| Bloco (Guia 6.2) | Slides | Duração | Acumulado |
| :--- | :---: | :---: | :---: |
| 1. Abertura | 1 – 2 | 0:45 | 0:45 |
| 2. Problema e Motivação | 3 | 1:15 | 2:00 |
| 3. Disciplina (R1) e Seminário [S3] (R2) | 4 | 1:30 | 3:30 |
| 4. Implementação e Reatividade + Objetivo | 5 – 6 | 1:30 | 5:00 |
| 5. Arquitetura, Gramática e Decisões | 7 – 9 | 3:00 | 8:00 |
| 6. Desenho Experimental | 10 | 0:45 | 8:45 |
| 7. **Demonstração em Vídeo** | *(VLC/Meet)* | **2:50** | **11:35** |
| 8. Resultados e Discussão (R4) | 11 – 12 | 2:00 | 13:35 |
| 9. Conclusão e Encerramento | 12 – 13 | 0:55 | **14:30** |

> *Trechos entre `[colchetes]` podem ser cortados se o cronômetro estiver apertado.*

---

## Roteiro Slide a Slide

### Slide 1 — Capa (0:00 – 0:25 | 25 s)
- **Ação:** Exibir a capa em tela cheia.
- **Fala:**
  > "Boa noite, professores e colegas. Meu nome é Sidnelson Gubert e vou apresentar o projeto final da disciplina ESP004, intitulado *Controle Interpretável de Robôs Móveis via Árvores de Comportamento Estruturadas por Modelos de Linguagem e Percepção Visual*[, desenvolvido no PPGESP do IFBA, Campus Vitória da Conquista]."

---

### Slide 2 — Conteúdo da Apresentação (0:25 – 0:45 | 20 s)
- **Ação:** Passar pelos 6 cartões rapidamente.
- **Fala:**
  > "A apresentação está organizada em seis partes: o problema de pesquisa, a relação com a disciplina e com o artigo do seminário, a arquitetura proposta, as decisões de implementação, a demonstração em vídeo seguida dos resultados quantitativos e, por fim, as conclusões."

---

### Slide 3 — Problema de Pesquisa (0:45 – 2:00 | 1 min 15 s)
- **Ação:** Apontar para os 3 cartões e depois para a barra amarela inferior.
- **Fala:**
  > "Interfaces em linguagem natural facilitam a especificação de missões robóticas, mas quando um LLM gera código imperativo aberto, surgem erros sintáticos, chamadas a funções inexistentes e falta de verificação prévia.
  > Além disso, planos lineares rígidos não reagem a mudanças físicas: se o objeto-alvo muda de lugar após o planejamento, o robô segue até a coordenada antiga e falha.
  > Em plataformas embarcadas ou notebooks com GPU de 6 GB de VRAM, há ainda a restrição de hardware: o modelo de linguagem precisa coexistir com a rede de percepção visual. O gargalo central é como traduzir linguagem natural em planos auditáveis, reativos e executáveis localmente."

---

### Slide 4 — Disciplina (R1) e Seminário [S3] (R2) (2:00 – 3:30 | 1 min 30 s)
- **Ação:** Ler o lado esquerdo (base) e destacar o cartão verde à direita (extensão).
- **Fala:**
  > "Este trabalho integra quatro conteúdos da disciplina — requisito R1: Árvores de Comportamento para tomada de decisão, percepção visual com YOLO11n, planejamento de trajetórias com desvio de obstáculos e mapeamento proposto para ROS 2.
  > Quanto ao estado da arte — requisito R2 — partimos do artigo [S3] do seminário, de Chekam e colaboradores (2025), que utilizam LLMs para gerar BTs estruturadas em interação humano-robô. Diferente de *SayCan* e *Code as Policies*, que geram planos abertos, ou de *LLM-BRAIn* e *BTGenBot*, que exigem *fine-tuning* em modelos de 7 bilhões de parâmetros, nós estendemos [S3] em três frentes próprias:
  > primeiro, dispensamos *fine-tuning* usando *few-shot* e JSON Schema em um modelo compacto de 1,7 bilhão de parâmetros (`qwen3:1.7b`); segundo, fechamos a malha perceptual sob deslocamento dinâmico do alvo; e terceiro, comparamos quantitativamente a execução local em 6 GB contra a nuvem."

---

### Slide 5 — Simulação 2D e Recuperação em Malha Fechada (3:30 – 4:20 | 50 s)
- **Ação:** Apontar para os quadros (a) e (b) da figura `sim_s3_pt.png` à direita.
- **Fala:**
  > "Para validar a reatividade em uma arena contínua de 10 por 10 metros, implementamos um simulador 2D com desvio de obstáculos por memória de contorno e um sensor de campo de visão de 4,2 metros que alimenta o *blackboard* semântico.
  > Na figura à direita, vemos o cenário S3: no passo 34, o robô contorna o obstáculo rumo à garrafa; no passo 35, o simulador desloca a garrafa para o quadrante superior esquerdo e invalida a posição antiga. No ciclo seguinte, a condição `IsObjectDetected` falha e a árvore retorna sozinha ao ramo de exploração — sem nenhuma nova chamada ao LLM — concluindo a coleta no passo 64."

---

### Slide 6 — Objetivo Geral (4:20 – 5:00 | 40 s)
- **Ação:** Destacar os 3 selos na base do cartão.
- **Fala:**
  > "Portanto, nosso objetivo geral é projetar e avaliar um pipeline interpretável de controle para robôs móveis que converte instruções em linguagem natural em Árvores de Comportamento em JSON, validadas recursivamente por Pydantic, compiladas em `py_trees` e realimentadas por percepção visual — apoiado em planejamento dual, validação estrutural e malha fechada reativa."

---

### Slide 7 — Gramática de Primitivas e Mapeamento ROS 2 (5:00 – 6:00 | 1 min)
- **Ação:** Percorrer as linhas `a)` a `e)`.
- **Fala:**
  > "Para impedir alucinações, o esquema `BehaviorTreePlan` em `src/schema.py` restringe a saída do LLM a um vocabulário fechado: quatro condições perceptuais (`IsObjectDetected`, `IsNearObject`, `IsHoldingObject` e `IsAtBase`) e cinco ações motoras (`ExploreEnvironment`, `MoveToObject`, `PickObject`, `ReturnToBase` e `DropObject`).
  > Todos os nós compostos operam com `memory=False` no `py_trees`, reavaliando as pré-condições desde a raiz a cada *tick*.
  > Embora os experimentos rodem em Python puro para reprodutibilidade estatística, cada módulo mapeia diretamente para nós ROS 2: `/llm_bt_planner_node`, `/bt_executor_node` via `py_trees_ros`, `/yolo_perception_node` e `Nav2`."

---

### Slide 8 — Arquitetura Proposta (6:00 – 7:00 | 1 min)
- **Ação:** Acompanhar as 4 etapas da esquerda para a direita e a barra inferior.
- **Fala:**
  > "Este é o pipeline completo em quatro etapas. Na Etapa 1, a instrução em português vai para o planejador dual — `qwen3:1.7b` local via Ollama ou `gemini-3.5-flash-lite` na nuvem. Na Etapa 2, o JSON gerado passa pelo validador recursivo Pydantic.
  > Na Etapa 3, a árvore válida é compilada no `py_trees` e lê o *blackboard* semântico. Na Etapa 4, o simulador 2D e a percepção fecham o laço. Como o planejamento ocorre uma única vez antes do início da missão, a latência do LLM não afeta a frequência do controlador, que segue o padrão `Seq(Sel(Ci, Ai))`."

---

### Slide 9 — Implementação e Decisões de Projeto (7:00 – 8:00 | 1 min)
- **Ação:** Destacar os 4 cartões e as métricas na barra inferior.
- **Fala:**
  > "Nas decisões de projeto, comparamos os modelos Qwen3 de 0,6B, 1,7B e 4B: o de 0,6B falhou na validação em S4, e o de 1,7B foi o menor a concluir 4 de 4 missões, ocupando apenas 1,4 GB com `think=False` e um exemplo *few-shot* disjunto (`book`).
  > No Gemini, o parâmetro `response_schema` truncava referências recursivas `$ref`; contornamos isso usando modo JSON com validação Pydantic no cliente e *retry* para erros 503.
  > Na mesma RTX 2060 de 6 GB, a rede `yolo11n.pt` processou quadros 640×640 em 11,45 ms. Nossa linha de base é uma BT estática (`static_bt`) fixa para coletar `bottle` sem retorno à base, medindo o ganho da adaptação à instrução."

---

### Slide 10 — Desenho Experimental (8:00 – 8:45 | 45 s)
- **Ação:** Apontar para os números `4`, `3` e `60`, e anunciar o vídeo.
- **Fala:**
  > "Avaliamos três abordagens em quatro cenários: S1 (busca simples), S2 (coleta atrás de barreira com retorno à base), S3 (perturbação dinâmica no passo 35) e S4 (rejeição explícita de distrator `chair` com retorno à base). Foram cinco repetições por cenário, totalizando 60 simulações com limite de 180 passos e uso do sensor geométrico.
  > Antes de ver os números agregados, vamos assistir à demonstração gravada nos cenários S3 e S4 com o modelo local."

---

### Demonstração em Vídeo (8:45 – 11:35 | 2 min 50 s)
- **Ação:** Alternar para a janela do VLC/vídeo já pronta, **ativar o compartilhamento de áudio** e reproduzir `media/ESP004_Gubert_Demo.mp4`.
- **Observação:** Como o vídeo já possui narração gravada, mantenha o microfone em mudo durante a reprodução (ou apenas acompanhe) para evitar eco. Ao final do vídeo, retorne imediatamente para o **Slide 11**.

---

### Slide 11 — Resultados e Discussão (11:35 – 12:35 | 1 min)
- **Ação:** Destacar os 3 cartões de resultados.
- **Fala:**
  > "Como vimos na demonstração e consolidamos no benchmark: o modelo local `qwen3:1.7b` atingiu **100% de sucesso** — 20 de 20 árvores válidas e zero colisões. O Gemini atingiu **95%**, perdendo uma execução por erro transitório `503` da API, e a linha de base estática ficou nos **50%** esperados por construção.
  > Na latência, o modelo local teve mediana de **5,82 segundos**, estabilizando em **5,29 ± 0,31 segundos** após o aquecimento inicial da GPU sob teto de 35 W — mais previsível que a nuvem, que variou de 1,5 a 48,2 segundos. Em execução separada com o LLM residente, a YOLO11n manteve **11,45 ms por quadro**."

---

### Slide 12 — Tabela Comparativa e Conclusão (12:35 – 13:55 | 1 min 20 s) *(Aviso de 13 min pode tocar aqui)*
- **Ação:** Apontar para a tabela (destacando a linha do `qwen3:1.7b`) e depois para os dois blocos inferiores.
- **Fala:**
  > "A tabela resume as métricas com intervalos de confiança de 95% de Wilson e média de passos equivalente entre os dois LLMs nas missões concluídas.
  > Como limitações, o simulador usa cinemática 2D sem oclusão 3D, o benchmark utilizou o sensor geométrico com invalidação pelo simulador no passo 35, e o vocabulário é fixo em nove primitivas.
  > Como trabalhos futuros, planejamos repetir o benchmark com detecção YOLO real e invalidação apenas pela regra de vizinhança de 1,5 m, além de migrar os módulos para nós ROS 2 com `py_trees_ros`, Nav2 e câmera RGB-D em robô físico."

---

### Slide 13 — Encerramento (13:55 – 14:30 | 35 s)
- **Ação:** Exibir o slide final com as referências e o link do GitHub.
- **Fala:**
  > "Em síntese, demonstramos que um modelo local de 1,7 bilhão de parâmetros, guiado por esquema recursivo e *few-shot*, gera BTs válidas e reativas em hardware de consumo. Todo o código, os CSVs e os scripts de reprodução estão disponíveis no GitHub. Muito obrigado, e fico à disposição para as perguntas."

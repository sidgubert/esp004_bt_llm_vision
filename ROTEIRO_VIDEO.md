# Roteiro de gravação — vídeo de demonstração (ESP004)

- **Duração-alvo:** 2 min 50 s. O guia limita o vídeo a 3 minutos (seção 4.3).
- **Arquivo final:** `ESP004_Gubert_Demo.mp4`, entregue no Classroom e com link no README.
- **Uso:** bloco "Demonstração" da apresentação, para os professores e a turma. Pode ser assistido sem você presente, então a narração precisa se explicar sozinha.
- **Gravação:** OBS Studio 30.2 (já instalado), tela inteira e microfone, 1920×1080, 30 fps.

Comandos, saídas e tempos conferidos em 18/12/2026 com o `qwen3:1.7b` local, num clone limpo do GitHub e de novo no repositório. A árvore gerada pode variar entre execuções; se variar, ajuste as falas das cenas 3 e 4.

## Visão geral

| Cena | Tempo | Tela | Conteúdo |
|---|---|---|---|
| 1 | 0:00–0:12 | Artigo, p. 1 | Título do projeto |
| 2 | 0:12–0:39 | Artigo, Fig. 1 (p. 3) | Arquitetura |
| 3 | 0:39–1:08 | Terminal | Geração da árvore em S3 |
| 4 | 1:08–1:42 | VLC | Perturbação e recuperação em S3 |
| 5 | 1:42–2:05 | Terminal e VLC | Distrator e retorno à base em S4 |
| 6 | 2:05–2:25 | Terminal | GPU compartilhada e YOLO |
| 7 | 2:25–2:45 | Artigo, Tabela II (p. 4) | Resultados |
| 8 | 2:45–2:50 | GitHub | Encerramento |

As falas somam cerca de 2 min 40 s lidas a 140 palavras por minuto. Os 10 s restantes cobrem a troca de janelas.

---

## 1. Preparação (antes de apertar REC)

1. Abra um terminal fora do VS Code, maximizado, com fonte grande (Ctrl + + ou Ctrl + Shift + +):
   ```bash
   cd ~/Documentos/dev/esp004_bt_llm_vision
   source .venv/bin/activate
   PS1='$ '    # opcional: prompt curto, sobra mais largura para a árvore
   clear
   ```
2. **Aqueça o modelo local** no máximo 5 minutos antes de gravar:
   ```bash
   python -m src.main --scenario S1_simple_fetch --provider ollama
   ```
   Assim o modelo já estará na GPU quando aparecer o `nvidia-smi` da cena 6. O Ollama descarrega o modelo depois de 5 minutos sem uso.
3. **Ensaie uma vez** os comandos da seção 3 e confira que as duas árvores saem válidas (`Válido: True`).
4. Deixe abertas três janelas:
   - o artigo em PT (`paper/artigo_pt.pdf`) na página 1, com zoom para a largura da página;
   - o navegador na página do repositório: https://github.com/sidgubert/esp004_bt_llm_vision;
   - o terminal.
5. **Nunca mostre chaves de API.** Não abra o `.env` no editor e não rode `cat .env`. No vídeo, use só o modelo local (`--provider ollama`), que não depende de rede.
6. Configure o OBS:
   - fonte "Captura de tela (PipeWire)" e o microfone;
   - em Configurações → Saída, formato MP4;
   - grave 5 s de teste e ouça o áudio.
7. Ative o "Não perturbe" e feche janelas e abas pessoais.

---

## 2. Roteiro cena a cena

As falas estão em citação; leia em ritmo calmo.

### Cena 1 — Abertura (0:00–0:12)
- **Tela:** página 1 do artigo, com título e autores.

> Olá. Esta é a demonstração do projeto Controle Interpretável de Robôs Móveis via Árvores de Comportamento Estruturadas por Modelos de Linguagem e Percepção Visual, da disciplina ESP004.

### Cena 2 — Arquitetura (0:12–0:39)
- **Tela:** Fig. 1 do artigo (página 3), ampliada.
- **Ação:** acompanhe o fluxo com o cursor, da instrução até a execução.

> A instrução em linguagem natural vai para o planejador, o qwen3 local, de 1,7 bilhão de parâmetros, ou o Gemini em nuvem, que devolve uma árvore de comportamento em JSON. O Pydantic a valida contra quatro condições e cinco ações permitidas, e a árvore válida vira um controlador py_trees, executado em malha com o simulador e o sensor de campo de visão.

### Cena 3 — Geração da árvore no cenário S3 (0:39–1:08)
- **Tela:** terminal.
- **Ação:** cole e execute. Comece a fala assim que apertar Enter, porque a geração leva uns 8 s.
  ```bash
  python -m src.main --scenario S3_dynamic_perturbation --provider ollama --record /tmp/demo_s3.mp4
  ```
- **O que aparece** (ensaio de 18/12):
  - o cenário e a instrução;
  - `[LLM] Provedor: ollama (qwen3:1.7b) | Válido: True | Latência: 7873.6 ms`. A latência sai em milissegundos e muda a cada execução; nos ensaios, ficou entre 4,9 e 7,9 s;
  - a árvore em texto: `[-]` é *Sequence*, `[o]` é *Selector* e `-->` é folha:
    ```
    [-] Root_Mission
        [o] Ensure_Detected  -> Check_Detected, Do_Explore
        [o] Ensure_Near      -> Check_Near, Do_Move
        [o] Ensure_Holding   -> Check_Holding, Do_Pick
        [o] Ensure_At_Base   -> Check_Base, Do_Return
        --> Do_Drop
    ```
  - `[SUCESSO] Missão concluída em 64 passos! Colisões: 0`.

> Vamos ao cenário três: buscar a garrafa, mesmo que ela mude de lugar. Em poucos segundos, o modelo local gera uma árvore válida. Ela é legível: uma sequência de seletores que garantem a detecção, a proximidade e a posse do objeto, cada um verificando uma condição e só agindo se ela falhar. O modelo ainda acrescentou um retorno à base, não pedido; o cenário termina na coleta.

- **Por que a última frase:**
  - a instrução de S3 não pede retorno, e o critério de sucesso desse cenário é coletar a garrafa (`require_return: false`). Por isso o episódio termina na coleta, antes de o ramo `Ensure_At_Base` rodar, e o último quadro mostra `Root=RUNNING`. A frase evita que isso pareça falha;
  - se a árvore sair sem esse ramo, troque a frase por "A árvore termina na coleta, como pede a instrução".

### Cena 4 — Execução reativa em S3 (1:08–1:42)
- **Tela:** VLC em tela cheia.
- **Ação:**
  ```bash
  vlc --fullscreen --start-paused --play-and-pause --rate=0.3 --no-video-title-show /tmp/demo_s3.mp4 2>/dev/null
  ```
  1. O vídeo abre pausado no primeiro quadro. Se a tela ficar preta, aperte **E** uma vez para avançar um quadro.
  2. Diga a legenda e aperte **espaço**.
  3. A 0,3×, a reprodução dura cerca de 14 s, e o passo 35 chega uns 8 s depois do play. Acompanhe pelo `Step` no HUD, no alto do vídeo.
  4. O VLC para no último quadro (`Step: 64 | Holding: bottle`). Termine a fala e feche com **Ctrl + Q**.
- **O que acontece no vídeo:**
  - o robô (azul) sai da base, varre o ambiente e segue até a garrafa (laranja);
  - no passo 35, a garrafa salta para o canto superior esquerdo;
  - o robô sobe até o ponto de varredura do canto superior direito e vira à esquerda;
  - ele volta a ver a garrafa dentro do raio de 4,2 m (o círculo claro em volta dele) e vai coletá-la.

> *(com o vídeo pausado)* Na animação, o robô é azul, a garrafa laranja e a base verde.

> *(depois de apertar espaço)* O robô varre o ambiente e segue até a garrafa. No passo 35, a garrafa muda de lugar e o simulador descarta a posição antiga. A condição de detecção falha, e no tique seguinte a árvore volta ao ramo de exploração, sem consultar de novo o modelo. O robô retoma a varredura, reencontra a garrafa e a coleta, sem colisões.

### Cena 5 — Distrator e retorno à base no cenário S4 (1:42–2:05)
- **Tela:** terminal e, em seguida, o VLC.
- **Ação:**
  1. Execute a geração:
     ```bash
     python -m src.main --scenario S4_multi_object_priority --provider ollama --record /tmp/demo_s4.mp4
     ```
     Ela leva cerca de 5 s. Diga a primeira frase enquanto espera; a árvore impressa inclui `Ensure_At_Base` e `Do_Drop`.
  2. Abra o vídeo:
     ```bash
     vlc --fullscreen --play-and-pause --rate=0.4 --no-video-title-show /tmp/demo_s4.mp4 2>/dev/null
     ```
     A 0,4×, ele dura cerca de 15 s e para no último quadro, com o robô na base e o HUD em `Root=SUCCESS`. Feche com **Ctrl + Q**.

> No cenário quatro, a instrução manda ignorar a cadeira, buscar o celular e voltar à base. Aqui o retorno foi pedido: o robô passa pela cadeira, coleta o celular e o entrega na base, sem colisões. A linha de base estática, fixa num único alvo, não conclui este cenário.

### Cena 6 — GPU compartilhada e YOLO (2:05–2:25)
- **Tela:** terminal.
- **Ação:**
  ```bash
  clear; nvidia-smi
  ```
  Aponte a linha do processo `...local/lib/ollama/llama-server`, com cerca de 1,7 GB, na RTX 2060 de 6144 MiB. Depois:
  ```bash
  python -c "import pandas as pd; w = pd.read_csv('results/yolo_s3_latency.csv')['wall_predict_ms']; print(f'YOLO11n: {w.mean():.2f} ± {w.std():.2f} ms por quadro (mediana {w.median():.2f} ms, n = {len(w)})')"
  ```
  A saída é `YOLO11n: 11.45 ± 1.85 ms por quadro (mediana 10.87 ms, n = 64)`.

> O modelo de linguagem segue carregado nesta GPU de 6 gigabytes. Numa execução separada, com ele residente, a YOLO11n levou cerca de 11 milissegundos por quadro. Por enquanto, ela só atribui o escore de confiança; a presença dos objetos vem do sensor geométrico.

- **Não diga** que o YOLO detecta os objetos na missão. No modo híbrido, ele só ajusta a confiança, como dizem o artigo e `src/perception.py`.

### Cena 7 — Resultados (2:25–2:45)
- **Tela:** artigo, Tabela II (página 4).
- **Ação:** destaque com o cursor a coluna de taxa de sucesso. A Fig. 2, na página 5, mostra os mesmos dados em gráfico; use-a se preferir.

> Em vinte execuções por abordagem, nos quatro cenários, o modelo local concluiu 100% das missões, o Gemini 95%, com uma requisição sem resposta da API, e a linha de base estática 50%, todos sem colisões. A latência mediana do planejamento local foi de 5,8 segundos.

### Cena 8 — Encerramento (2:45–2:50)
- **Tela:** página do repositório no GitHub.

> Código, dados e instruções de reprodução estão no GitHub. Obrigado.

---

## 3. Comandos na ordem (para colar durante a gravação)

```bash
python -m src.main --scenario S3_dynamic_perturbation --provider ollama --record /tmp/demo_s3.mp4
vlc --fullscreen --start-paused --play-and-pause --rate=0.3 --no-video-title-show /tmp/demo_s3.mp4 2>/dev/null
python -m src.main --scenario S4_multi_object_priority --provider ollama --record /tmp/demo_s4.mp4
vlc --fullscreen --play-and-pause --rate=0.4 --no-video-title-show /tmp/demo_s4.mp4 2>/dev/null
clear; nvidia-smi
python -c "import pandas as pd; w = pd.read_csv('results/yolo_s3_latency.csv')['wall_predict_ms']; print(f'YOLO11n: {w.mean():.2f} ± {w.std():.2f} ms por quadro (mediana {w.median():.2f} ms, n = {len(w)})')"
```

Os vídeos das missões vão para `/tmp` para não sujar o repositório. Feche cada VLC com Ctrl + Q para o terminal voltar.

---

## 4. Gravação, pós-produção e entrega

1. **Grave numa tomada só.** Use o botão "Pausar" do OBS ao trocar de janela, mas não durante a geração da árvore: os segundos de espera mostram a latência real. Se errar, grave de novo; são 3 minutos.
2. Não há editor de vídeo nem `ffmpeg` instalados. Se precisar aparar o começo ou o fim, instale o `ffmpeg` (`sudo apt install ffmpeg`) e corte sem recodificar:
   ```bash
   ffmpeg -ss 2 -to 172 -i gravacao_obs.mp4 -c copy ESP004_Gubert_Demo.mp4
   ```
   Troque `2` e `172` pelos segundos de início e fim. Sem recodificar, o corte cai no quadro-chave mais próximo.
3. Confira se o arquivo final tem até 3:00 e se chama `ESP004_Gubert_Demo.mp4`. Assista a ele inteiro uma vez, com som.
4. Entregue no Classroom, como MP4 ou como link do YouTube (não listado) ou do Google Drive, e ponha o link no README.
5. Na apresentação, abra o MP4 numa aba do navegador e compartilhe essa aba no Meet, com o áudio da guia ativado (guia, §6.3).
6. **Não guarde o vídeo final em `media/`.**
   - `python -m src.diagnostics` grava um clipe de 4 s em `media/ESP004_Gubert_Demo.mp4` e sobrescreve o que estiver lá.
   - Um vídeo de dezenas de MB também incha o histórico do Git, e o GitHub recusa arquivos acima de 100 MB.
   - Prefira o Drive ou o YouTube e deixe só o link no repositório.

## 5. Checklist do vídeo

- [ ] Tem até 3 minutos.
- [ ] Mostra a instrução, a árvore gerada, a execução e o resultado.
- [ ] Mostra a perturbação de S3 e a recuperação sem nova consulta ao modelo.
- [ ] Não aparece nenhuma chave de API nem o `.env`.
- [ ] O áudio está audível e não aparece nenhuma notificação na tela.
- [ ] O arquivo se chama `ESP004_Gubert_Demo.mp4`, e o link está acessível aos professores.

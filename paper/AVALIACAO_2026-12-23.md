# Nova avaliação do artigo (23/12/2026)

Objeto: `paper/artigo_en.pdf`, versão anônima para o CROS 2027 (6 páginas A4). Mesma rubrica da revisão de 22/12.

> **Limite desta avaliação.** Quem avalia aqui é o Claude Code, que também reescreveu o código e o texto. A nota serve para comparar versões e achar lacunas; não substitui a leitura do orientador nem a dos revisores.

## Nota

| Critério | Peso | 22/12 | 23/12 | Por que mudou |
|---|---|---|---|---|
| Relevância | 15% | 8,0 | **8,0** | Sem mudança: tema dentro do escopo do evento |
| Novidade | 20% | 4,5 | **6,0** | Há um achado próprio (a restrição de vocabulário torna silencioso um erro que seria visível) e uma mitigação medida; o mecanismo é simples |
| Método | 25% | 6,5 | **7,0** | Linhas de base que discriminam, ablações, ICs por instrução; mas os objetos dos exemplos do prompt vazam para as respostas, e o linear 4B não foi testado com replanejamento |
| Validação | 20% | 4,5 | **7,0** | YOLO na malha, 640 planos e 2.480 episódios; continua tudo em simulação, com sala e objetos simplificados |
| Clareza e formatação | 20% | 7,5 | **8,0** | Resumo mais curto, perguntas respondidas uma a uma, tabelas com contagem; texto denso na Seção V-C |
| **Total ponderado** | | **6,1** | **7,2** | |

A primeira leitura deu 7,3. Uma segunda, contra os registros crus, baixou o Método de 7,5 para 7,0 e levou a estas correções no texto:

- metade das trocas de alvo do 1,7B sem objetivos (18 de 36) usa `book` ou `toothbrush`, os objetos dos exemplos do prompt; o artigo atribuía o efeito só à gramática;
- 15 dos 114 planos barrados do Qwen3 0,6B e do Llama 1B tinham os passos certos, e o Granite acertou os passos em 10 de 20, contra 12 do Qwen3 1,7B;
- o artigo dizia observar a piora de Tam et al., mas aqui a restrição aumentou os planos corretos;
- a mediana da nova chamada no replanejamento é 0,85 s, não 1,0 s;
- "utilizável" na conclusão virou a taxa de erro medida (um plano em cada nove).

Recomendação simulada: **aceite com ajustes menores** num evento como o CROS; em um periódico, seria "revisão maior" por falta de robô físico.

## 1. Parecer geral

O artigo passou de uma demonstração em quatro cenários para um estudo que responde às suas três perguntas. O resultado mais sólido é o da Q3: com planos corretos e alvo deslocado, as BTs completam todas as missões com sensor ideal e 85% a 87% delas com YOLO11n, contra 4% e 11% a 16% dos planos lineares, em dois tamanhos de modelo. O mais original é o da Q2: decodificar com esquema dobra os planos corretos aceitos, mas também cria erros que nada no sistema acusa.

Os gargalos que restam são externos ao texto: não há robô físico, a visão é sintética e as 20 instruções não vieram de usuários.

## 2. Análise por seção

- **Introdução.** Problema, lacuna e perguntas estão encadeados. A palavra "Interpretable" saiu do título, porque o artigo não mede a leitura com pessoas; a limitação continua declarada na Seção VI.
- **Trabalhos relacionados.** A tabela posiciona bem o trabalho. Falta discutir verificação formal de planos (por exemplo, com lógica temporal), que é o parente mais próximo da verificação de coerência.
- **Método.** Reproduzível em nível de artigo. O padrão da Eq. (1) é ensinado no prompt; portanto, o modelo preenche uma estrutura mais do que projeta uma. O texto admite isso nas limitações.
- **Configuração.** Protocolo claro. As sementes quase não variam o resultado (17 de 20 instruções iguais nas três), e o texto trata a amostra como 20, não 60.
- **Resultados, Q1.** Honesto sobre os ICs largos. O tamanho só explica o resultado dentro da família Qwen3: o Granite 2B acertou 5 de 20, contra 11 de 20 do Qwen3 1,7B com a mesma semente. O Granite e o modo de raciocínio têm só 20 planos cada, e o Granite rodou na CPU, porque o servidor caía na GPU.
- **Resultados, Q2.** A ablação sem objetivos é conclusiva em 1,7B (32 pontos, IC de 13 a 52) e não em 4B (10 pontos, IC de −7 a 30). A saída livre só foi testada em 1,7B.
- **Resultados, Q3.** Parte da vantagem da BT decorre da construção: ela reavalia condições, e o plano linear, não. O valor está em quantificar isso, inclusive com alvo parado e detector imperfeito. Contra o linear com replanejamento e sensor ideal, a diferença não é conclusiva, e o texto diz isso.
- **Latência.** Frio e quente separados. Não há medida com o notebook na bateria.
- **Conclusão.** Retoma as três perguntas sem dado novo.

## 3. Citações, referências e normas

- 20 referências, 20 citadas, em ordem de aparição: nenhuma órfã, nenhuma fantasma.
- Conferidas na fonte (página do artigo ou Crossref): [2], [4]–[7], [9]–[13], [17]–[20]. De [1], só autores, título e ano. Não reconferidas: [3] (livro) e as páginas de software [8], [14]–[16].
- **Corrigido em relação à versão anterior:** o artigo dizia que Chekam et al. geram árvores com o LLM; no trabalho deles, o LLM escolhe ferramentas de uma árvore predefinida.
- Formato IEEE Conference A4. O texto não traz nomes, instituição nem link do repositório.
- Não foi feita verificação com ferramenta de detecção de plágio.

## 4. Sugestões de reescrita

Já aplicadas nesta rodada:

| Antes | Depois | Motivo |
|---|---|---|
| "Size matters more than any other factor we varied" | "Within the Qwen3 family, model size was decisive" | Declarar objetivos deu o mesmo ganho (+19 planos) que passar de 1,7B para 4B, e o Granite 2B foi pior que o Qwen3 1,7B |
| "a model … was led by the grammar to motorcycle" | "… which suggests that the grammar completed the Portuguese word" | A causa é inferida, não medida |
| "1B-class models did not produce usable trees" | "the 0.6B and 1B models had no correct plan accepted" | 12 árvores do Llama estavam certas e caíram por declaração errada |
| "A short list is easier to write than a tree" | "We found no evidence that trees are harder or easier to write than lists" | Contando os rejeitados por declaração errada, o 1,7B acertou os passos em 37 árvores e 43 listas; no 4B a ordem se inverte (53 e 49) |
| "an operator can see this in one line" | "that declaration can be read in one line" | Não medimos se alguém percebe o erro |
| "The 4B model failed in two ways" | "Six of the seven errors … came from two instructions" | Faltava contar uma inversão de ordem |

Decidida pelos autores: tirar "Interpretable" do título (EN e PT), já que nenhum usuário avaliou a leitura dos objetivos. A nota não muda por isso.

## 5. Perguntas de aprofundamento

1. Se o executor linear repetisse localmente uma ação que falhou, quanto da vantagem da BT com YOLO sobraria?
2. Que proporção dos objetivos declarados errados uma pessoa perceberia em poucos segundos? Sem essa medida, o ganho de segurança é potencial.
3. O efeito da restrição de vocabulário aparece com instruções em inglês, em que a palavra e a classe COCO costumam coincidir?

## Situação dos itens da revisão de 22/12

| Item | Situação |
|---|---|
| 1. Inglês e duplo-cego | Feito no texto; autores e ordem confirmados; **falta deixar o repositório privado antes do envio** |
| 2. Percepção visual e Q2 | Feito |
| 3. Linhas de base | Feito |
| 4. Amostra | Feito (20 instruções, 5 tipos, 3 sementes) |
| 5. Q1 com N maior e outra família | Feito para Qwen3 e Llama (60 planos cada); Granite com 20 |
| 6. Latência e nuvem | Feito; sem medida na bateria |
| 7. Colisões, resumo, `$ref`, tabela, refs. | Feito |

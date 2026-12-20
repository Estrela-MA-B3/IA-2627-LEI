# IA 2026/27: Perseguição, Interceção e Coordenação em Ambientes Dinâmicos

Trabalho prático de Inteligência Artificial (LEI, Universidade do Minho, 2026/2027).

Um simulador em que uma frota de **drones** tenta capturar **intrusos** dentro de um
edifício cujas **portas e barreiras abrem e fecham** ao longo do tempo. Os drones
planeiam rotas com algoritmos de procura (DFS, BFS, Custo Uniforme, A\*, ...),
comunicam entre si e voltam a planear quando o edifício muda.

## Requisitos

- **Python 3.10 ou superior**. A simulação, os algoritmos e os testes só usam a biblioteca standard.
- Para os **gráficos e a estatística**: `pip install matplotlib scipy` (o scipy é opcional:
  sem ele, o teste de Wilcoxon usa a aproximação normal).
- Para a parte dos **LLMs**: o [Ollama](https://ollama.com) com o modelo `llama3.2:3b`
  (`ollama pull llama3.2:3b`). Os testes não precisam dele.
- Um terminal com suporte de cores (Linux, macOS ou o Windows Terminal)

## Estrutura

```
code/
├── src/
│   ├── grafo.py              # o edifício como grafo (nós, arestas, portas)
│   ├── algorithms.py         # algoritmos de procura e heurísticas
│   ├── agentes.py            # drones e intrusos
│   ├── simulador.py          # motor da simulação, pulso a pulso (+ estratégia de referência)
│   ├── estrategias.py        # estratégias de coordenação (a original: postos otimizados + interceção)
│   ├── otimizacao.py         # procura local (hill climbing) dos melhores postos, sobre o simulador
│   ├── otimizar_postos.py    # programa que corre a otimização e guarda os postos
│   ├── llm.py                # cliente do Ollama (JSON, temperatura 0, cache) e prompts
│   ├── otimizar_postos_llm.py  # procura de postos guiada pelo LLM, avaliada pelo simulador
│   ├── comparar_procuras.py  # LLM vs. procura aleatória vs. hill climbing, com o mesmo orçamento
│   ├── experiencias.py       # hipóteses H1–H5: simulações, CSV e testes estatísticos
│   ├── graficos.py           # gráficos PNG a partir dos CSV
│   ├── visual.py             # interface no terminal (mapa, painéis, cores)
│   ├── correr_simulacao.py   # programa principal da simulação
│   └── teste_algoritmos.py   # testes e comparação dos algoritmos
├── mapas/
│   ├── mapa_edificio.json    # edifício com 30 nós e coordenadas (por omissão)
│   ├── mapa_teste.json       # mapa pequeno, usado nos testes
│   └── mapa_armadilhas.json  # mapa que mostra quando os algoritmos não ótimos falham
├── resultados/
│   ├── postos_otimizados.json  # postos encontrados pelo hill climbing (por mapa e frota)
│   ├── postos_llm.json         # postos encontrados pelo LLM (depois de correr a procura com LLM)
│   ├── simulacoes.csv, intrusos.csv, heuristicas.csv, historico_otimizacao.csv
│   ├── resumo_experiencias.md  # hipóteses, médias com IC 95% e testes de Wilcoxon
│   └── graficos/               # PNG para o relatório
└── ferramentas/
    └── gerar_mapa_edificio.py
```

## Como executar

Todos os comandos são corridos **a partir da pasta `code/`**:

```bash
cd code
```

### Simulação com interface (o principal)

```bash
python3 src/correr_simulacao.py --animar              # animação pulso a pulso
python3 src/correr_simulacao.py --animar --pausa 1    # mais lenta (boa para a apresentação)
python3 src/correr_simulacao.py                       # eventos + resultado final
python3 src/correr_simulacao.py --corridas 100        # estatísticas
```

| Opção | O que faz |
|---|---|
| `--animar` | Desenha o mapa e atualiza-o em cada pulso: drones, intrusos, portas abertas/fechadas, bateria, ações e últimos eventos. |
| `--pausa S` | Segundos entre pulsos na animação (por omissão `0.5`). |
| `--corridas N` | Corre `N` simulações seguidas e mostra a **média e o desvio-padrão** de cada métrica. |
| `--seed S` | Semente aleatória (por omissão `1`). A mesma semente dá sempre a mesma simulação (verificado nos testes). |
| `--mapa FICHEIRO` | Usa outro mapa, por exemplo `--mapa mapas/mapa_teste.json`. |
| `--estrategia NOME` | Estratégia de coordenação: `intercecao` (a original, por omissão), `referencia` (perseguição direta) ou as variantes da ablação `so_postos`, `so_intercecao`, `postos_teoricos`. |
| `--sem-cor` | Desliga as cores (útil para guardar a saída num ficheiro). |

As opções podem ser combinadas, por exemplo:

```bash
python3 src/correr_simulacao.py --animar --pausa 1 --seed 7
python3 src/correr_simulacao.py --corridas 100 --seed 1 --sem-cor > resultados.txt
```

### Como ler a animação

| No mapa | Significado |
|---|---|
| Etiqueta `D1` com **fundo azul** | drone (por cima do nó onde está, ou a meio do corredor por onde vai) |
| Etiqueta `I1` com **fundo vermelho** | intruso (por cima do nó onde está, ou a meio do corredor por onde vai) |
| `[Goodies1]` amarelo | sala com bens por roubar (fica branca depois de roubada) |
| `[R1]` ciano / cinzento | estação de recarga disponível / indisponível |
| `◉ Neverland`, `◉ Matrix`, `◉ 4th Dimension` | entradas do edifício, que também servem de saída |
| `Porta1` verde / vermelho | porta aberta / fechada (o mesmo para as barreiras `B1`, `B2`) |
| `C1`…`C8` | corredor principal (e `C8`, o corredor sul) |
| `N1`…`N3` | corredor norte |

Ao lado do mapa aparecem o estado de cada **drone** (posição, barra de bateria e
ação), de cada **intruso** (perfil, valor roubado e estado) e os **últimos eventos**:
`✓` captura, `✗` fuga, `€` roubo, `◉` avistamento, `↻` recarga, `✝` drone sem bateria.

### Testes e comparação dos algoritmos

```bash
python3 src/teste_algoritmos.py
```

Verifica o grafo e as regras da formulação, compara todos os algoritmos de procura
nos mesmos cenários (pulsos do caminho, nós expandidos, se encontraram o ótimo) e
verifica propriedades do simulador: reprodutibilidade, rota de fuga sempre garantida,
bateria nunca negativa e nenhuma morte de drones, mesmo em missões longas e difíceis.
Também testa a estratégia original (sem central, só com o que cada drone sabe, e melhor
do que a referência).

Algoritmos: DFS, BFS, Custo Uniforme, Aprofundamento Iterativo, Bidirecional, Gulosa e A\*.
Heurísticas: nula (referência), linha reta e portas abertas (problema relaxado).

### Estratégias de coordenação

- **Perseguição direta** (`referencia`): cada drone que captura vai para a última posição
  conhecida do intruso; sem informação, fica no posto inicial (as salas com bens).
- **Postos otimizados + interceção** (`intercecao`, a estratégia original):
  - os **postos** de cada drone são escolhidos antes da missão por **procura local
    (hill climbing com reinícios)** sobre o próprio simulador, em seeds de treino, e
    avaliados em seeds de teste diferentes;
  - quando um drone sabe de um intruso, prevê para onde ele vai (salas com bens próximas
    e a saída mais próxima) e vai para o primeiro ponto do caminho onde chega antes dele;
  - não há central: cada drone corre o mesmo algoritmo de atribuição sobre o que sabe,
    e a informação (intrusos, posições dos drones, salas roubadas) passa na comunicação.

Para otimizar os postos de outra frota ou mapa (demora cerca de 1–2 minutos):

```bash
python3 src/otimizar_postos.py --drones misto misto
python3 src/otimizar_postos.py --mapa mapas/mapa_teste.json
```

Sem postos otimizados para um mapa e frota, a estratégia usa postos teóricos (cobertura
dos caminhos entre saídas e salas com bens).

### Experiências e gráficos

```bash
python3 src/experiencias.py          # 3400 simulações (~1 min com 2 processadores) + estatística
python3 src/graficos.py              # PNG em resultados/graficos/
```

| Hipótese | Gráfico |
|---|---|
| H1 — a estratégia original captura mais e deixa roubar menos do que a de referência (+ ablação) | `h1_estrategias.png` |
| H2 — com portas mais dinâmicas há mais replaneamento e menos captura | `h2_dinamica.png` |
| H3 — frotas maiores capturam mais, mas o custo cresce mais depressa | `h3_frotas_custo_captura.png` |
| H4 — a heurística muda o esforço do A\*, não as decisões | `h4_heuristicas.png` |
| H5 — o intruso cauteloso rouba menos, mas foge mais vezes | `h5_perfis.png` |
| Onde acontecem as capturas | `mapa_capturas.png` |
| Procura dos postos: hill climbing vs. LLM | `otimizacao_postos.png` |

Todas as condições usam as **mesmas seeds** (comparações emparelhadas, teste de Wilcoxon);
os postos foram otimizados com seeds diferentes (treino), para não haver sobreajuste.

### LLM: descobrir postos com o Ollama

Com o Ollama a correr (`ollama serve`):

```bash
python3 src/otimizar_postos_llm.py --analisar   # ~15 propostas do LLM, avaliadas pelo simulador
python3 src/experiencias.py --so estrategias    # junta "Postos do LLM + interceção" à comparação
python3 src/graficos.py                         # atualiza o gráfico hill climbing vs. LLM
```

Para comparar o LLM de forma justa (o mesmo número de avaliações para o LLM, para uma procura
aleatória e para um hill climbing de primeira escolha, com 5 repetições dos métodos aleatórios):

```bash
python3 src/comparar_procuras.py     # ~2–3 min; gráfico resultados/graficos/comparacao_procuras.png
```

O LLM recebe o mapa, a frota e os postos já avaliados (com a nota de cada um) e propõe um
conjunto novo em JSON; o simulador avalia-o. As respostas inválidas são rejeitadas, contadas
e devolvidas ao LLM com o erro. Temperatura 0 + cache em `resultados/cache_llm.json`: correr
outra vez dá exatamente o mesmo, sem voltar a chamar o modelo. Com `--analisar`, o LLM escreve
também uma interpretação dos resultados em `resultados/analise_llm.md`, **que tem de ser
verificada** (pode inventar números).

### Gerar de novo o mapa do edifício

```bash
python3 ferramentas/gerar_mapa_edificio.py
```

## Parâmetros da simulação

Os valores por omissão estão na classe `Config`, em `src/simulador.py`. Os tipos de
drone e os perfis de intruso estão no topo de `src/agentes.py`.

| Parâmetro | Valor |
|---|---|
| Duração máxima | 180 pulsos (1 pulso = 1 segundo) |
| Portas / barreiras | mudam com 10% / 2% de probabilidade por pulso, garantindo sempre um caminho até uma saída |
| Estações de recarga | 1% de probabilidade por pulso de ficarem indisponíveis, durante 30 pulsos |
| Tempo de uma aresta | ⌈distância / velocidade⌉ pulsos (igual na procura e na simulação) |
| Bateria | 1% por pulso a mover-se, 1% a cada 3 pulsos parado; vai recarregar com 15% ou quando só lhe chega para a estação (margem de um passo + 5% de reserva); pousa enquanto espera |
| Portas com agentes | uma porta não fecha com alguém lá dentro; quem vai a caminho pode encontrá-la fechada e tem de voltar |
| Captura | ocupa o drone durante 1 pulso (no máximo uma por pulso); um drone em modo de recarga não captura |
| Comunicação | drones a 15 m ou menos partilham o que viram das portas, das estações de recarga, dos intrusos e das capturas (fica sempre a observação mais recente) |
| Validade da informação | uma porta vista fechada volta a contar como aberta passados 20 pulsos |

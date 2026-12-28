# IA 2026/27: Perseguição, Interceção e Coordenação em Ambientes Dinâmicos

Trabalho prático de Inteligência Artificial (LEI, Universidade do Minho, 2026/2027).

Um simulador em que uma frota de **drones** tenta capturar **intrusos** dentro de um
edifício cujas **portas e barreiras abrem e fecham** ao longo do tempo. Os drones
planeiam rotas com algoritmos de procura (DFS, BFS, Custo Uniforme, A\*, ...),
comunicam entre si e voltam a planear quando o edifício muda; o projeto inclui ainda
procura competitiva (Minimax/Alfa-Beta na evasão e variantes avaliadas offline), otimização
de postos (Hill Climbing, Simulated Annealing e Algoritmo Genético) e integração crítica
com LLM local (Ollama).

## Requisitos

- **Python 3.10 ou superior**. A simulação, os algoritmos e os testes só usam a biblioteca standard.
- Para os **gráficos e a estatística**: `pip install matplotlib scipy` (o scipy é opcional:
  sem ele, o teste de Wilcoxon usa a aproximação normal).
- Para a parte dos **LLMs**: o [Ollama](https://ollama.com) com o modelo `llama3.2:3b`
  (`ollama pull llama3.2:3b`). Os testes não precisam dele.
- Um terminal com suporte de cores (Linux, macOS ou o Windows Terminal).

## Estrutura

```
code/
├── src/
│   ├── grafo.py                # o edifício como grafo (nós, arestas, portas)
│   ├── algorithms.py           # procura clássica, heurísticas e procura competitiva
│   ├── agentes.py              # drones (vigilante, caçador, misto) e intrusos (ganancioso, cauteloso)
│   ├── simulador.py            # motor da simulação, pulso a pulso (+ estratégia de referência)
│   ├── estrategias.py          # estratégias de coordenação (original e variantes de ablação)
│   ├── otimizacao.py           # otimização offline de postos (Hill Climbing, Simulated Annealing e Algoritmo Genético)
│   ├── otimizar_postos.py      # corre a otimização por Hill Climbing e guarda os postos
│   ├── llm.py                  # cliente do Ollama (JSON estruturado, temperatura 0, num_ctx, cache) e prompts
│   ├── otimizar_postos_llm.py  # procura de postos guiada pelo LLM e análise preliminar (--analisar / --so-analisar)
│   ├── comparar_procuras.py    # comparação justa (16 avaliações): LLM, Aleatória, HC 1.ª escolha, SA e AG
│   ├── experiencias.py         # H1–H5 + heurísticas e algoritmos competitivos offline: CSV e estatística
│   ├── experiencias_extra.py   # experiências complementares: escalabilidade (48 aval.) e raio de comunicação (0–100 m)
│   ├── graficos.py             # gráficos PNG a partir dos CSV
│   ├── visual.py               # interface no terminal (mapa, painéis, cores)
│   ├── correr_simulacao.py     # programa principal da simulação
│   └── teste_algoritmos.py     # testes unitários, regressão e comparação dos algoritmos
├── mapas/
│   ├── mapa_edificio.json      # edifício com 30 nós e coordenadas (por omissão)
│   ├── mapa_aneis.json         # malha com ciclos, ligações cruzadas e saídas alternativas
│   ├── mapa_teste.json         # mapa pequeno, usado nos testes
│   └── mapa_armadilhas.json    # mapa que mostra quando os algoritmos não ótimos falham
├── resultados/
│   ├── postos_otimizados.json          # postos encontrados pelo Hill Climbing (por mapa e frota)
│   ├── postos_llm.json                 # postos encontrados pelo LLM (com estatísticas e tempos)
│   ├── simulacoes.csv, intrusos.csv, heuristicas.csv, minimax_offline.csv
│   ├── historico_otimizacao.csv, comparacao_procuras.csv
│   ├── escalabilidade_metaheuristicas.csv, sensibilidade_comunicacao.csv
│   ├── resumo_experiencias.md          # H1–H5 e benchmarks competitivos offline
│   ├── resumo_experiencias_extra.md    # escalabilidade das meta-heurísticas e raio de comunicação
│   ├── analise_llm.md                  # análise gerada pelo llama3.2:3b (para verificação crítica)
│   └── graficos/                       # 11 gráficos PNG para o relatório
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
python3 src/correr_simulacao.py --mapa mapas/mapa_aneis.json
```

Seeds recomendadas para uma apresentação reproduzível (estratégia `intercecao`):

```bash
python3 src/correr_simulacao.py --animar --pausa 0.35 --seed 15
python3 src/correr_simulacao.py --animar --pausa 0.35 --mapa mapas/mapa_aneis.json --seed 7
```

No mapa por omissão, a seed 15 mostra recolha de bens, recarga, capturas e uma fuga
(66 pulsos). A seed 7 no mapa em anéis mostra a topologia alternativa, recolha de bens,
recarga, capturas e fuga (71 pulsos). O cabeçalho da animação identifica mapa, estratégia
e seed; o painel de eventos também destaca mudanças em portas e barreiras.

| Opção | O que faz |
|---|---|
| `--animar` | Desenha o mapa e atualiza-o em cada pulso: drones, intrusos, portas abertas/fechadas, bateria, ações e últimos eventos, incluindo alterações da topologia. |
| `--pausa S` | Segundos entre pulsos na animação (por omissão `0.5`). |
| `--corridas N` | Corre `N` simulações seguidas e mostra a **média e o desvio-padrão** de cada métrica. |
| `--seed S` | Semente aleatória (por omissão `1`). A mesma semente dá sempre a mesma simulação (verificado nos testes). |
| `--mapa FICHEIRO` | Usa outro mapa, por exemplo `--mapa mapas/mapa_teste.json`. |
| `--estrategia NOME` | Estratégia de coordenação: `intercecao` (a original, por omissão), `referencia` (perseguição direta), `postos_llm` ou as variantes da ablação `postos_iniciais`, `so_postos`, `so_intercecao`, `postos_teoricos`. |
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
| `[Goodies1]` amarelo | sala com bens por roubar (passa a sala normal/branca depois de roubada) |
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

Verifica o grafo e as regras da formulação, compara todos os algoritmos de procura nos
mesmos cenários (pulsos do caminho, nós expandidos, otimalidade) e valida propriedades do
simulador (reprodutibilidade, rota de fuga sempre garantida, bateria nunca negativa,
comunicação síncrona/simétrica e 0 mortes de drones), além da estratégia original, da
validação/cache do LLM, do Minimax com cortes Alfa-Beta (benchmark e evasão) e das
meta-heurísticas (Simulated Annealing e Algoritmo Genético).

- **Procura clássica:** DFS, BFS, Custo Uniforme, Aprofundamento Iterativo, Bidirecional, Gulosa e A\*.
- **Heurísticas admissíveis/consistentes:** `nula` (referência), `linha_reta`, `portas_abertas` (distância relaxada) e `tempo_relaxado` (tempo discreto relaxado em pulsos, dominante sobre `portas_abertas`).
- **Procura competitiva:** Minimax e Alfa-Beta são a referência; Alfa-Beta com tabela de transposições/move ordering e Expectiminimax com portas dinâmicas são comparados apenas offline. A simulação continua a usar Minimax com Alfa-Beta na evasão.
- **Procura local e meta-heurísticas:** Hill Climbing (maior declive e 1.ª escolha), Simulated Annealing e Algoritmo Genético (seleção por torneio, cruzamento sem duplicados, mutação e elitismo).

O Alfa-Beta existente já ordenava as jogadas por uma heurística geométrica simples. A
variante `minimax_alpha_beta_tt` acrescenta uma tabela de transposições com limites
alfa-beta e tenta primeiro a melhor jogada guardada. `expectiminimax_dinamico` avalia
alterações independentes de portas e barreiras com probabilidades próprias, rejeitando
estados que violem a garantia de rota de evacuação. Como enumera combinações de estados
das portas, o Expectiminimax é medido à profundidade 2 no mapa pequeno `mapa_teste`;
Minimax, Alfa-Beta e Alfa-Beta TT são comparados em estados emparelhados no mapa do
edifício. Ambos os algoritmos novos permanecem fora da simulação ao vivo.

### Estratégias de coordenação

- **Perseguição direta** (`referencia`): cada drone que captura vai para a última posição
  conhecida do intruso; sem informação, mistos e vigilantes ficam no posto inicial e os
  caçadores patrulham as salas com bens.
- **Postos otimizados + interceção** (`intercecao`, estratégia original):
  - os **postos** de cada drone são escolhidos antes da missão por **procura local
    (hill climbing com reinícios)** sobre o simulador, em seeds de treino (`1000–1039`),
    e avaliados em seeds de teste diferentes (`1–100`);
  - quando um drone sabe de um intruso, prevê os destinos prováveis (salas com bens
    próximas e a saída mais próxima) e escolhe o primeiro ponto do caminho onde chega
    antes dele;
  - não há central: cada drone corre o mesmo algoritmo determinístico de atribuição sobre
    o que sabe, partilhando observações na comunicação local.

Os intrusos cautelosos iniciam a fuga quando detetam um drone dentro do raio configurável
(`raio_deteccao_intruso`, 12 m por omissão). Durante a fuga, os intrusos usam Minimax com
cortes Alfa-Beta para equilibrar a distância às saídas com a distância ao drone; sem uma
ameaça próxima, escolhem a saída conhecida mais próxima. Se ainda não conhecem uma saída,
exploram a fronteira já descoberta até encontrar uma. Os gananciosos mantêm a prioridade de
recolher bens até atingirem o objetivo e passam então a usar a mesma resposta evasiva.

Para otimizar os postos de outra frota ou mapa (demora cerca de 1–2 minutos):

```bash
python3 src/otimizar_postos.py --drones misto misto
python3 src/otimizar_postos.py --mapa mapas/mapa_teste.json
```

Sem postos otimizados para um mapa e frota, a estratégia usa postos teóricos (cobertura
dos caminhos entre saídas e salas com bens).

### Experiências e gráficos

```bash
python3 src/experiencias.py          # 3700 simulações (~1 min) + Minimax offline + estatística
python3 src/graficos.py              # gráficos principais em resultados/graficos/
python3 src/experiencias_extra.py    # experiências complementares A (48 aval.) e B (raio 0–100 m)
```

| Experiência / Tema | Gráfico |
|---|---|
| H1 — estratégia original vs. referência + ablação limpa (`postos_iniciais`, `so_postos`, `so_intercecao`, `postos_teoricos`, `postos_llm`) | `h1_estrategias.png` |
| H2 — dinamismo das portas/barreiras (`p = 0.00` a `0.30`): replaneamento e captura | `h2_dinamica.png` |
| H3 — composição e tamanho da frota: compromisso entre captura e custo operacional | `h3_frotas_custo_captura.png` |
| H4 — heurísticas do A\* (`nula`, `linha_reta`, `portas_abertas`, `tempo_relaxado`) dentro e fora da simulação | `h4_heuristicas.png` |
| H5 — perfis de intruso (`ganancioso` vs. `cauteloso`) | `h5_perfis.png` |
| Procura competitiva offline: Minimax, Alfa-Beta, tabela de transposições e Expectiminimax com portas dinâmicas | `minimax_offline.png` e `resumo_experiencias.md` |
| Distribuição espacial das capturas no edifício | `mapa_capturas.png` |
| Evolução da procura de postos: Hill Climbing vs. LLM | `otimizacao_postos.png` |
| Comparação justa (16 avaliações): LLM, Aleatória, HC (1.ª escolha), SA e AG | `comparacao_procuras.png` |
| Extra A — escalabilidade das meta-heurísticas até 48 avaliações | `escalabilidade_metaheuristicas.png` |
| Extra B — sensibilidade ao raio de comunicação (`0` a `100 m`) | `sensibilidade_comunicacao.png` |

Todas as condições usam as **mesmas seeds emparelhadas** (`1..100`, IC 95% por bootstrap e
teste de Wilcoxon de postos sinalizados); os postos foram otimizados com seeds disjuntas
(`1000..1039`) para evitar sobreajuste.

### LLM: descobrir postos e gerar análise preliminar com o Ollama

Com o Ollama a correr (`ollama serve` ou serviço systemd `ollama`):

```bash
python3 src/otimizar_postos_llm.py                # 15 propostas do LLM, avaliadas pelo simulador
python3 src/comparar_procuras.py                  # comparação justa (5 métodos no mesmo orçamento)
python3 src/experiencias.py                       # integra "Postos do LLM + interceção" em H1
python3 src/graficos.py                           # atualiza todos os gráficos
python3 src/otimizar_postos_llm.py --so-analisar  # gera resultados/analise_llm.md (num_ctx=8192)
```

O LLM recebe a planta do mapa, a frota e o histórico avaliado e propõe novos postos em
JSON estruturado; respostas inválidas são rejeitadas e contadas, e propostas repetidas
acionam um recurso aleatório controlado. Temperatura 0 + cache em `resultados/cache_llm.json`
garantem reprodutibilidade. A análise gerada em `resultados/analise_llm.md` (com contexto
alargado `num_ctx=8192` para evitar truncagem) serve como estudo crítico de capacidades e
limitações de modelos locais pequenos (**tem de ser verificada contra `resultados/resumo_experiencias.md`**).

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
| Bateria | 1% por pulso a mover-se, 1% a cada 3 pulsos completos parado (`pulsos_parado % 3 == 0`); vai recarregar com 15% ou quando só lhe chega para a estação (margem de um passo + 5% de reserva); pousa sem gastar bateria enquanto espera em recarga |
| Portas com agentes | uma porta não fecha com alguém lá dentro; o agente vê imediatamente uma porta fechada adjacente antes de entrar na aresta (0 pulsos) e só recua até à origem (gastando o dobro) se fechar durante o trânsito |
| Deteção e captura | deteção e captura apenas no mesmo nó; a captura ocupa 1 pulso (máx. 1 por pulso); drones em recarga não capturam |
| Comunicação | drones a 15 m ou menos partilham, de forma síncrona e simétrica (1 salto por pulso), portas, estações de recarga, salas vazias, intrusos, capturas e disponibilidade (fica sempre a observação mais recente) |
| Validade da informação | uma porta vista fechada ou um avistamento expira passados 20 pulsos |

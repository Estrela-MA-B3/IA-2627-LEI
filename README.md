# IA 2026/27: Perseguição, Interceção e Coordenação em Ambientes Dinâmicos

Trabalho prático de Inteligência Artificial (LEI, Universidade do Minho, 2026/2027).

Um simulador em que uma frota de **drones** tenta capturar **intrusos** dentro de um
edifício cujas **portas e barreiras abrem e fecham** ao longo do tempo. Os drones
planeiam rotas com algoritmos de procura (DFS, BFS, Custo Uniforme, A\*, ...),
comunicam entre si e voltam a planear quando o edifício muda.

## Requisitos

- **Python 3.10 ou superior** (só biblioteca standard, não é preciso instalar nada)
- Um terminal com suporte de cores (Linux, macOS ou o Windows Terminal)

## Estrutura

```
code/
├── src/
│   ├── grafo.py              # o edifício como grafo (nós, arestas, portas)
│   ├── algorithms.py         # algoritmos de procura e heurísticas
│   ├── agentes.py            # drones e intrusos
│   ├── simulador.py          # motor da simulação, pulso a pulso
│   ├── visual.py             # interface no terminal (mapa, painéis, cores)
│   ├── correr_simulacao.py   # programa principal da simulação
│   └── teste_algoritmos.py   # testes e comparação dos algoritmos
├── mapas/
│   ├── mapa_edificio.json    # edifício com 30 nós e coordenadas (por omissão)
│   ├── mapa_teste.json       # mapa pequeno, usado nos testes
│   └── mapa_armadilhas.json  # mapa que mostra quando os algoritmos não ótimos falham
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
bateria nunca negativa e gestão da recarga em missões longas.

Algoritmos: DFS, BFS, Custo Uniforme, Aprofundamento Iterativo, Bidirecional, Gulosa e A\*.
Heurísticas: nula (referência), linha reta e portas abertas (problema relaxado).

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

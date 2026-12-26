# Resumo das experiências

Seeds emparelhadas: 100 por condição (as mesmas em todas). Médias com intervalo de confiança a 95% (bootstrap); diferenças emparelhadas testadas com Wilcoxon de postos sinalizados (bilateral, α = 0,05).

## H1 — A estratégia original captura mais e deixa roubar menos do que a de referência

| Condição | taxa_captura | valor_roubado | custo_operacional | distancia_drones |
|---|---|---|---|---|
| Referência | 54% [50%; 58%] | 1251 [1098; 1404] | 655 [607; 704] | 195 [184; 205] |
| Postos iniciais (sem patrulha) | 69% [65%; 73%] | 645 [495; 795] | 484 [441; 534] | 1.7 [0.0; 4.0] |
| Original | 87% [84%; 90%] | 199 [105; 300] | 372 [342; 412] | 101 [98.1; 105] |
| Postos otimizados + Minimax | 87% [84%; 90%] | 199 [105; 300] | 372 [342; 412] | 101 [98.1; 105] |
| Só postos otimizados | 87% [84%; 90%] | 199 [105; 300] | 372 [342; 412] | 101 [98.1; 105] |
| Só interceção | 69% [65%; 73%] | 645 [495; 795] | 484 [441; 534] | 1.7 [0.0; 4.0] |
| Postos teóricos + interceção | 72% [68%; 76%] | 828 [665; 995] | 489 [448; 534] | 196 [188; 205] |
| Postos do LLM + interceção | 86% [83%; 90%] | 216 [123; 321] | 501 [453; 555] | 47.2 [44.3; 50.8] |

- **taxa_captura**: Original − Referência = 33% [IC 95%: 27%; 38%], p = 1.1e-12 → diferença significativa
- **valor_roubado**: Original − Referência = -1052 [IC 95%: -1231; -875], p = 1.1e-12 → diferença significativa
- **custo_operacional**: Original − Referência = -284 [IC 95%: -343; -225], p = 2.9e-14 → diferença significativa

### Ablação limpa — de onde vem o ganho?

- **taxa_captura**: Postos iniciais (sem patrulha) − Referência = 15% [IC 95%: 11%; 20%], p = 6.1e-07 → diferença significativa
- **valor_roubado**: Postos iniciais (sem patrulha) − Referência = -606 [IC 95%: -762; -447], p = 5.4e-09 → diferença significativa

- **taxa_captura**: Só interceção − Postos iniciais (sem patrulha) = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Só interceção − Postos iniciais (sem patrulha) = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

- **taxa_captura**: Original − Só postos otimizados = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Original − Só postos otimizados = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

- **taxa_captura**: Original − Postos teóricos + interceção = 15% [IC 95%: 10%; 20%], p = 6.2e-06 → diferença significativa
- **valor_roubado**: Original − Postos teóricos + interceção = -629 [IC 95%: -785; -481], p = 1.3e-09 → diferença significativa

- **taxa_captura**: Postos otimizados + Minimax − Original = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Postos otimizados + Minimax − Original = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

### Postos encontrados pelo LLM contra os do hill climbing

- **taxa_captura**: Original − Postos do LLM + interceção = 0% [IC 95%: -2%; 3%], p = 0.86 → diferença não significativa
- **valor_roubado**: Original − Postos do LLM + interceção = -17.0 [IC 95%: -105; 71.0], p = 0.87 → diferença não significativa

## H2 — Portas mais dinâmicas: mais replaneamento, menos captura

| Condição | taxa_captura | valor_roubado | replaneamentos |
|---|---|---|---|
| Referência|0.00 | 57% [52%; 61%] | 1080 [936; 1233] | 4.2 [4.0; 4.5] |
| Original|0.00 | 89% [86%; 92%] | 52.0 [28.0; 80.0] | 3.0 [3.0; 3.0] |
| Referência|0.05 | 53% [49%; 57%] | 1257 [1119; 1398] | 6.3 [5.7; 6.9] |
| Original|0.05 | 89% [86%; 92%] | 133 [58.0; 220] | 4.9 [4.3; 5.5] |
| Referência|0.10 | 54% [50%; 58%] | 1251 [1098; 1404] | 6.3 [5.9; 6.7] |
| Original|0.10 | 87% [84%; 90%] | 199 [105; 300] | 5.9 [5.3; 6.5] |
| Referência|0.20 | 54% [50%; 58%] | 1269 [1110; 1428] | 6.7 [6.2; 7.1] |
| Original|0.20 | 85% [81%; 88%] | 300 [182; 425] | 8.1 [7.3; 8.9] |
| Referência|0.30 | 55% [51%; 59%] | 1248 [1095; 1395] | 7.0 [6.6; 7.5] |
| Original|0.30 | 81% [78%; 84%] | 525 [391; 662] | 8.9 [8.2; 9.7] |

### Efeito do dinamismo (p = 0.30 vs. p = 0.00) dentro de cada estratégia

- **taxa_captura**: Original|0.30 − Original|0.00 = -8% [IC 95%: -12%; -4%], p = 0.00022 → diferença significativa
- **valor_roubado**: Original|0.30 − Original|0.00 = 473 [IC 95%: 337; 611], p = 3.8e-08 → diferença significativa
- **replaneamentos**: Original|0.30 − Original|0.00 = 5.9 [IC 95%: 5.2; 6.7], p = 4.9e-18 → diferença significativa

- **taxa_captura**: Referência|0.30 − Referência|0.00 = -2% [IC 95%: -6%; 2%], p = 0.4 → diferença não significativa
- **valor_roubado**: Referência|0.30 − Referência|0.00 = 168 [IC 95%: 15.0; 327], p = 0.054 → diferença não significativa
- **replaneamentos**: Referência|0.30 − Referência|0.00 = 2.8 [IC 95%: 2.3; 3.3], p = 3.5e-15 → diferença significativa

### Original vs. Referência nos extremos

- **taxa_captura**: Original|0.00 − Referência|0.00 = 32% [IC 95%: 27%; 38%], p = 3.6e-12 → diferença significativa

- **taxa_captura**: Original|0.30 − Referência|0.30 = 26% [IC 95%: 21%; 32%], p = 2.3e-10 → diferença significativa

## H3 — Frotas maiores capturam mais, mas o custo cresce mais depressa

| Condição | taxa_captura | valor_roubado | custo_operacional |
|---|---|---|---|
| Referência|2 mistos | 56% [53%; 60%] | 1548 [1422; 1668] | 368 [345; 393] |
| Original|2 mistos | 71% [67%; 75%] | 715 [569; 870] | 298 [278; 321] |
| Referência|misto + vigilante | 45% [41%; 50%] | 1776 [1626; 1908] | 322 [300; 346] |
| Original|misto + vigilante | 53% [49%; 58%] | 1404 [1246; 1553] | 241 [222; 261] |
| Referência|2 caçadores | 29% [23%; 34%] | 1984 [1818; 2148] | 807 [744; 865] |
| Original|2 caçadores | 69% [64%; 74%] | 855 [690; 1019] | 433 [400; 468] |
| Referência|base (2M+C+V) | 54% [50%; 58%] | 1251 [1098; 1404] | 655 [607; 704] |
| Original|base (2M+C+V) | 87% [84%; 90%] | 199 [105; 300] | 372 [342; 412] |
| Referência|4 mistos | 90% [87%; 93%] | 0.0 [0.0; 0.0] | 417 [392; 444] |
| Original|4 mistos | 99% [97%; 100%] | 4.0 [0.0; 12.0] | 462 [415; 513] |
| Referência|4 caçadores | 43% [37%; 48%] | 1684 [1503; 1860] | 1363 [1228; 1488] |
| Original|4 caçadores | 93% [91%; 96%] | 0.0 [0.0; 0.0] | 605 [561; 656] |

### Comparações estatísticas entre frotas (Wilcoxon emparelhado)

- **taxa_captura**: Original|base (2M+C+V) − Original|2 mistos = 16% [IC 95%: 10%; 21%], p = 1.1e-05 → diferença significativa
- **custo_operacional**: Original|base (2M+C+V) − Original|2 mistos = 73.2 [IC 95%: 41.9; 109], p = 2.4e-06 → diferença significativa

- **taxa_captura**: Original|4 mistos − Original|base (2M+C+V) = 12% [IC 95%: 9%; 15%], p = 8.3e-09 → diferença significativa
- **custo_operacional**: Original|4 mistos − Original|base (2M+C+V) = 90.1 [IC 95%: 50.6; 133], p = 0.0071 → diferença significativa

- **taxa_captura**: Original|4 caçadores − Original|base (2M+C+V) = 7% [IC 95%: 4%; 10%], p = 0.0004 → diferença significativa
- **custo_operacional**: Original|4 caçadores − Original|base (2M+C+V) = 234 [IC 95%: 174; 297], p = 9.2e-14 → diferença significativa

- **taxa_captura**: Original|4 mistos − Referência|4 mistos = 8% [IC 95%: 5%; 11%], p = 3.4e-06 → diferença significativa
- **valor_roubado**: Original|4 mistos − Referência|4 mistos = 4.0 [IC 95%: 0.0; 12.0], p = 0.32 → diferença não significativa
- **custo_operacional**: Original|4 mistos − Referência|4 mistos = 44.7 [IC 95%: -5.7; 97.7], p = 0.5 → diferença não significativa

## H4 — A heurística muda o trabalho do A*, não as decisões

Dentro da simulação:

| Condição | taxa_captura | nos_expandidos |
|---|---|---|
| nula | 87% [84%; 90%] | 59.4 [55.9; 63.3] |
| linha_reta | 87% [84%; 90%] | 28.7 [26.7; 31.0] |
| portas_abertas | 87% [84%; 90%] | 25.2 [23.6; 27.0] |
| tempo_relaxado | 87% [83%; 90%] | 27.1 [25.5; 28.9] |

- **nos_expandidos**: portas_abertas − nula = -34.2 [IC 95%: -36.4; -32.2], p = 2.3e-18 → diferença significativa
- **taxa_captura**: portas_abertas − nula = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa

- **nos_expandidos**: tempo_relaxado − nula = -32.3 [IC 95%: -35.6; -29.1], p = 9.1e-18 → diferença significativa
- **taxa_captura**: tempo_relaxado − nula = 0% [IC 95%: -1%; 1%], p = 1 → diferença não significativa

- **nos_expandidos**: tempo_relaxado − portas_abertas = 1.9 [IC 95%: 0.4; 3.5], p = 0.22 → diferença não significativa
- **taxa_captura**: tempo_relaxado − portas_abertas = 0% [IC 95%: -1%; 1%], p = 1 → diferença não significativa

Fora da simulação (pares origem–destino ao acaso, 0 a 3 portas fechadas):

| Algoritmo | Nós expandidos (média) | Tempo (ms, média) | Ótimo |
|---|---|---|---|
| Custo Uniforme | 14.1 | 0.054 | 100% |
| A* (h nula) | 14.1 | 0.054 | 100% |
| A* (linha reta) | 7.0 | 0.038 | 100% |
| A* (portas abertas) | 5.7 | 0.026 | 100% |
| A* (tempo relaxado) | 5.4 | 0.025 | 100% |
| A* (portas abertas) + pré-cálculo | 35.7 | 0.062 | 100% |
| A* (tempo relaxado) + pré-cálculo | 35.4 | 0.075 | 100% |
| Gulosa (portas abertas) | 5.3 | 0.025 | 91% |

- **Dominância offline (expandidos)**: tempo_relaxado − portas_abertas = -0.23 [IC 95%: -0.34; -0.15], p = 6.8e-07

## H5 — Perfis de intruso (ganancioso, cauteloso e evasivo)

| Condição | Fugiu | Capturado | Valor levado (fugidos) |
|---|---|---|---|
| Referência|ganancioso | 30% | 70% | 1527 € |
| Original|ganancioso | 4% | 96% | 1500 € |
| Referência|cauteloso | 69% | 31% | 271 € |
| Original|cauteloso | 5% | 95% | 1243 € |
| Referência|evasivo | 69% | 30% | 268 € |
| Original|evasivo | 5% | 95% | 1243 € |

Métricas por simulação (IC 95%) e testes de Wilcoxon emparelhados:

| Condição | taxa_captura | fugidos | valor_roubado |
|---|---|---|---|
| Referência|ganancioso | 70% [67%; 72%] | 0.9 [0.8; 1.0] | 1374 [1257; 1479] |
| Original|ganancioso | 96% [94%; 98%] | 0.1 [0.1; 0.2] | 165 [75.0; 270] |
| Referência|cauteloso | 31% [26%; 35%] | 2.1 [1.9; 2.2] | 558 [504; 615] |
| Original|cauteloso | 95% [93%; 97%] | 0.1 [0.1; 0.2] | 174 [90.0; 273] |
| Referência|evasivo | 30% [26%; 35%] | 2.1 [1.9; 2.2] | 558 [504; 615] |
| Original|evasivo | 95% [93%; 97%] | 0.1 [0.1; 0.2] | 174 [90.0; 273] |

- **fugidos**: Referência|cauteloso − Referência|ganancioso = 1.2 [IC 95%: 1.0; 1.3], p = 2.8e-17 → diferença significativa
- **valor_roubado**: Referência|cauteloso − Referência|ganancioso = -816 [IC 95%: -939; -675], p = 2.9e-17 → diferença significativa

- **fugidos**: Original|cauteloso − Original|ganancioso = 0.0 [IC 95%: 0.0; 0.1], p = 0.083 → diferença não significativa
- **valor_roubado**: Original|cauteloso − Original|ganancioso = 9.0 [IC 95%: 0.0; 27.0], p = 0.32 → diferença não significativa

- **taxa_captura**: Referência|evasivo − Referência|ganancioso = -39% [IC 95%: -43%; -35%], p = 6.2e-17 → diferença significativa
- **fugidos**: Referência|evasivo − Referência|ganancioso = 1.2 [IC 95%: 1.1; 1.3], p = 2e-17 → diferença significativa
- **valor_roubado**: Referência|evasivo − Referência|ganancioso = -816 [IC 95%: -939; -675], p = 2.9e-17 → diferença significativa

- **taxa_captura**: Original|evasivo − Original|ganancioso = -1% [IC 95%: -2%; 0%], p = 0.083 → diferença não significativa
- **fugidos**: Original|evasivo − Original|ganancioso = 0.0 [IC 95%: 0.0; 0.1], p = 0.083 → diferença não significativa
- **valor_roubado**: Original|evasivo − Original|ganancioso = 9.0 [IC 95%: 0.0; 27.0], p = 0.32 → diferença não significativa

## Regime tático (deteção adjacente) — ativação real da interceção, Minimax e evasão

| Condição | taxa_captura | valor_roubado | custo_operacional | distancia_drones |
|---|---|---|---|---|
| Só postos otimizados | 64% [62%; 66%] | 150 [60.0; 240] | 344 [327; 366] | 101 [97.8; 104] |
| Original | 64% [62%; 66%] | 150 [60.0; 240] | 344 [327; 366] | 101 [97.8; 104] |
| Postos otimizados + Minimax | 44% [40%; 48%] | 994 [798; 1198] | 720 [645; 800] | 218 [200; 238] |
| Postos iniciais (sem patrulha) | 54% [50%; 58%] | 645 [495; 795] | 484 [440; 536] | 2.1 [0.4; 4.2] |
| Só interceção | 54% [50%; 58%] | 645 [495; 795] | 484 [440; 536] | 2.2 [0.4; 4.6] |
| Original|cauteloso | 5% [3%; 8%] | 9.0 [0.0; 27.0] | 426 [411; 446] | 112 [108; 115] |
| Original|evasivo | 4% [2%; 7%] | 9.0 [0.0; 27.0] | 431 [414; 452] | 112 [109; 115] |
| Minimax|evasivo | 6% [3%; 9%] | 9.0 [0.0; 27.0] | 429 [412; 450] | 151 [147; 156] |

- **taxa_captura**: Original − Só postos otimizados = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Original − Só postos otimizados = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

- **taxa_captura**: Postos otimizados + Minimax − Original = -20% [IC 95%: -24%; -16%], p = 3.5e-13 → diferença significativa
- **valor_roubado**: Postos otimizados + Minimax − Original = 844 [IC 95%: 651; 1033], p = 2.5e-09 → diferença significativa

- **taxa_captura**: Só interceção − Postos iniciais (sem patrulha) = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Só interceção − Postos iniciais (sem patrulha) = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

- **taxa_captura**: Original|evasivo − Original|cauteloso = -1% [IC 95%: -2%; 0%], p = 0.16 → diferença não significativa
- **fugidos**: Original|evasivo − Original|cauteloso = 0.0 [IC 95%: 0.0; 0.1], p = 0.16 → diferença não significativa
- **valor_roubado**: Original|evasivo − Original|cauteloso = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

- **taxa_captura**: Minimax|evasivo − Original|evasivo = 1% [IC 95%: 0%; 3%], p = 0.046 → diferença significativa
- **fugidos**: Minimax|evasivo − Original|evasivo = -0.0 [IC 95%: -0.1; -0.0], p = 0.046 → diferença significativa
- **valor_roubado**: Minimax|evasivo − Original|evasivo = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

## Procura competitiva — Minimax puro vs. Alfa-Beta (teste offline)

| Profundidade | Minimax (nós) | Alfa-Beta (nós) | Redução | Cortes (média) | Tempo MM (ms) | Tempo AB (ms) | Equivalência |
|---|---|---|---|---|---|---|---|
| 2 | 14.9 | 9.6 | -36% | 2.2 | 0.06 | 0.07 | 100% |
| 4 | 180.0 | 43.4 | -76% | 14.0 | 0.72 | 0.25 | 100% |
| 6 | 2172.4 | 182.2 | -92% | 64.6 | 8.63 | 1.03 | 100% |

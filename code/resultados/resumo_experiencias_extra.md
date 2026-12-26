# Resumo das experiências complementares (Extra A e Extra B)

## Extra A — Escalabilidade das meta-heurísticas (16 vs. 48 avaliações, 5 repetições)

| Método | f treino @16 (média ± dp) | f treino @48 (média ± dp) | f teste @48 (média ± dp) | Melhor f teste |
|---|---|---|---|---|
| Procura aleatória | 0.534 ± 0.094 | 0.634 ± 0.072 | 0.627 ± 0.110 | 0.820 |
| Hill climbing (1.ª escolha) | 0.655 ± 0.162 | 0.780 ± 0.009 | 0.810 ± 0.013 | 0.831 |
| Simulated annealing | 0.587 ± 0.149 | 0.722 ± 0.058 | 0.732 ± 0.091 | 0.804 |
| Algoritmo genético | 0.568 ± 0.114 | 0.759 ± 0.026 | 0.781 ± 0.032 | 0.811 |

## Extra B — Sensibilidade ao raio de comunicação (100 seeds emparelhadas)

Postos otimizados da frota base: `{'D1': 'P1', 'D2': 'B2', 'D3': 'Sv3', 'D4': 'Sv2'}` (D4 = vigilante).

| Par de drones | Nós | Distância no grafo (m) | Comunicam a 15 m? |
|---|---|---|---|
| D1–D2 | P1–B2 | 62.0 m | não |
| D1–D3 | P1–Sv3 | 28.0 m | não |
| D1–D4 | P1–Sv2 | 48.0 m | não |
| D2–D3 | B2–Sv3 | 50.0 m | não |
| D2–D4 | B2–Sv2 | 38.0 m | não |
| D3–D4 | Sv3–Sv2 | 44.0 m | não |

### Regime base (deteção no mesmo nó)

| Condição | taxa_captura | valor_roubado | custo_operacional | distancia_drones |
|---|---|---|---|---|
| Original|0m | 87% [84%; 90%] | 208 [109; 309] | 372 [342; 412] | 102 [98.5; 107] |
| Original|15m | 87% [84%; 90%] | 199 [105; 300] | 372 [342; 412] | 101 [98.1; 105] |
| Original|30m | 87% [84%; 90%] | 208 [112; 306] | 372 [341; 412] | 103 [99.2; 107] |
| Original|50m | 87% [84%; 90%] | 208 [112; 306] | 372 [341; 412] | 104 [101; 108] |
| Original|100m | 87% [84%; 90%] | 208 [112; 306] | 372 [341; 412] | 104 [101; 108] |
| Só postos|100m | 87% [84%; 90%] | 208 [112; 306] | 372 [341; 412] | 102 [98.3; 106] |

- **taxa_captura**: Original|50m − Original|15m = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Original|50m − Original|15m = 9.0 [IC 95%: 0.0; 27.0], p = 0.317 → diferença não significativa
- **taxa_captura**: Original|100m − Original|15m = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Original|100m − Original|15m = 9.0 [IC 95%: 0.0; 27.0], p = 0.317 → diferença não significativa
- **taxa_captura**: Original|100m − Só postos|100m = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Original|100m − Só postos|100m = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

### Regime tático (deteção a 1 aresta aberta)

| Condição | taxa_captura | valor_roubado | custo_operacional | distancia_drones |
|---|---|---|---|---|
| Original|0m | 64% [62%; 66%] | 150 [60.0; 240] | 344 [327; 366] | 101 [97.8; 105] |
| Original|15m | 64% [62%; 66%] | 150 [60.0; 240] | 344 [327; 366] | 101 [97.8; 104] |
| Original|30m | 64% [61%; 66%] | 189 [99.0; 288] | 348 [330; 372] | 109 [105; 115] |
| Original|50m | 63% [61%; 65%] | 214 [114; 324] | 348 [328; 372] | 119 [113; 126] |
| Original|100m | 63% [61%; 66%] | 189 [99.0; 288] | 344 [327; 366] | 118 [113; 124] |
| Só postos|100m | 64% [62%; 66%] | 159 [75.0; 249] | 345 [326; 368] | 100 [97.3; 104] |

- **taxa_captura**: Original|50m − Original|15m = -1% [IC 95%: -2%; 0%], p = 0.0833 → diferença não significativa
- **valor_roubado**: Original|50m − Original|15m = 64.0 [IC 95%: 9.0; 139], p = 0.0656 → diferença não significativa
- **taxa_captura**: Original|100m − Original|15m = -1% [IC 95%: -2%; 0%], p = 0.157 → diferença não significativa
- **valor_roubado**: Original|100m − Original|15m = 39.0 [IC 95%: 0.0; 90.0], p = 0.102 → diferença não significativa
- **taxa_captura**: Original|100m − Só postos|100m = -1% [IC 95%: -2%; 0%], p = 0.157 → diferença não significativa
- **valor_roubado**: Original|100m − Só postos|100m = 30.0 [IC 95%: 0.0; 75.0], p = 0.157 → diferença não significativa

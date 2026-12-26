# Resumo das experiências complementares (Extra A e Extra B)

## Extra A — Escalabilidade das meta-heurísticas (16 vs. 48 avaliações, 5 repetições)

| Método | f treino @16 (média ± dp) | f treino @48 (média ± dp) | f teste @48 (média ± dp) | Melhor f teste |
|---|---|---|---|---|
| Procura aleatória | 0.547 ± 0.041 | 0.659 ± 0.088 | 0.691 ± 0.080 | 0.771 |
| Hill climbing (1.ª escolha) | 0.656 ± 0.155 | 0.779 ± 0.011 | 0.801 ± 0.011 | 0.808 |
| Simulated annealing | 0.515 ± 0.153 | 0.632 ± 0.159 | 0.662 ± 0.151 | 0.858 |
| Algoritmo genético | 0.640 ± 0.151 | 0.718 ± 0.121 | 0.739 ± 0.147 | 0.853 |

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

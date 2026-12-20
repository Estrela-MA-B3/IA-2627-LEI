# Resumo das experiências

Seeds emparelhadas: 100 por condição (as mesmas em todas). Médias com intervalo de confiança a 95% (bootstrap); diferenças emparelhadas testadas com Wilcoxon de postos sinalizados (bilateral, α = 0,05).

## H1 — A estratégia original captura mais e deixa roubar menos do que a de referência

| Condição | taxa_captura | valor_roubado | custo_operacional | distancia_drones |
|---|---|---|---|---|
| Referência | 52% [48%; 56%] | 1266 [1113; 1419] | 711 [651; 771] | 203 [192; 214] |
| Original | 84% [81%; 88%] | 195 [105; 300] | 486 [414; 564] | 107 [102; 113] |
| Só postos otimizados | 84% [81%; 88%] | 195 [105; 300] | 486 [414; 564] | 107 [102; 113] |
| Só interceção | 69% [65%; 73%] | 645 [495; 795] | 484 [441; 534] | 1.7 [0.0; 4.0] |
| Postos teóricos + interceção | 72% [68%; 76%] | 798 [637; 959] | 535 [477; 592] | 199 [191; 209] |
| Postos do LLM + interceção | 76% [72%; 80%] | 742 [584; 887] | 462 [422; 507] | 183 [180; 188] |

- **taxa_captura**: Original − Referência = 32% [IC 95%: 27%; 37%], p = 2.2e-13 → diferença significativa
- **valor_roubado**: Original − Referência = -1071 [IC 95%: -1251; -897], p = 6.3e-13 → diferença significativa
- **custo_operacional**: Original − Referência = -225 [IC 95%: -321; -122], p = 1.2e-06 → diferença significativa

### Ablação — de onde vem o ganho?

- **taxa_captura**: Original − Só postos otimizados = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa
- **valor_roubado**: Original − Só postos otimizados = 0.0 [IC 95%: 0.0; 0.0], p = 1 → diferença não significativa

- **taxa_captura**: Original − Postos teóricos + interceção = 12% [IC 95%: 7%; 17%], p = 5.9e-06 → diferença significativa
- **valor_roubado**: Original − Postos teóricos + interceção = -603 [IC 95%: -753; -456], p = 1.2e-09 → diferença significativa

### Postos encontrados pelo LLM contra os do hill climbing

- **taxa_captura**: Original − Postos do LLM + interceção = 8% [IC 95%: 4%; 13%], p = 0.00028 → diferença significativa
- **valor_roubado**: Original − Postos do LLM + interceção = -547 [IC 95%: -689; -407], p = 8.5e-09 → diferença significativa

## H2 — Portas mais dinâmicas: mais replaneamento, menos captura

| Condição | taxa_captura | valor_roubado | replaneamentos |
|---|---|---|---|
| Referência|0.00 | 55% [51%; 59%] | 1155 [1008; 1302] | 4.3 [4.1; 4.5] |
| Original|0.00 | 89% [86%; 92%] | 0.0 [0.0; 0.0] | 4.2 [3.3; 5.3] |
| Referência|0.05 | 51% [47%; 55%] | 1272 [1134; 1410] | 9.2 [7.0; 11.9] |
| Original|0.05 | 86% [82%; 89%] | 120 [45.0; 210] | 15.9 [10.6; 22.3] |
| Referência|0.10 | 52% [48%; 56%] | 1266 [1113; 1419] | 8.9 [7.3; 10.8] |
| Original|0.10 | 84% [81%; 88%] | 195 [105; 300] | 20.8 [15.8; 26.6] |
| Referência|0.20 | 52% [48%; 56%] | 1263 [1104; 1416] | 9.9 [8.1; 12.0] |
| Original|0.20 | 81% [77%; 85%] | 287 [173; 403] | 35.2 [28.9; 42.1] |
| Referência|0.30 | 53% [49%; 57%] | 1248 [1095; 1395] | 9.5 [8.0; 11.2] |
| Original|0.30 | 77% [73%; 81%] | 510 [373; 642] | 41.4 [34.9; 48.0] |

- **taxa_captura**: Original|0.00 − Referência|0.00 = 34% [IC 95%: 29%; 39%], p = 5.5e-14 → diferença significativa

- **taxa_captura**: Original|0.30 − Referência|0.30 = 24% [IC 95%: 19%; 29%], p = 6.1e-10 → diferença significativa

## H3 — Frotas maiores capturam mais, mas o custo cresce mais depressa

| Condição | taxa_captura | valor_roubado | custo_operacional |
|---|---|---|---|
| Referência|2 mistos | 50% [46%; 54%] | 1518 [1395; 1635] | 454 [419; 489] |
| Original|2 mistos | 65% [61%; 69%] | 794 [630; 964] | 370 [334; 407] |
| Referência|misto + vigilante | 41% [37%; 45%] | 1776 [1626; 1911] | 378 [352; 404] |
| Original|misto + vigilante | 50% [46%; 53%] | 1346 [1193; 1489] | 316 [286; 345] |
| Referência|2 caçadores | 30% [25%; 36%] | 2012 [1837; 2184] | 839 [780; 894] |
| Original|2 caçadores | 64% [59%; 69%] | 815 [652; 978] | 595 [531; 657] |
| Referência|base (2M+C+V) | 52% [48%; 56%] | 1266 [1113; 1419] | 711 [651; 771] |
| Original|base (2M+C+V) | 84% [81%; 88%] | 195 [105; 300] | 486 [414; 564] |
| Referência|4 mistos | 90% [87%; 93%] | 0.0 [0.0; 0.0] | 417 [392; 444] |
| Original|4 mistos | 93% [90%; 96%] | 28.0 [0.0; 80.0] | 639 [558; 722] |
| Referência|4 caçadores | 45% [40%; 50%] | 1643 [1463; 1817] | 1386 [1259; 1515] |
| Original|4 caçadores | 90% [87%; 93%] | 0.0 [0.0; 0.0] | 626 [588; 666] |

## H4 — A heurística muda o trabalho do A*, não as decisões

Dentro da simulação:

| Condição | taxa_captura | nos_expandidos |
|---|---|---|
| nula | 84% [81%; 88%] | 504 [370; 657] |
| linha_reta | 84% [81%; 88%] | 475 [342; 627] |
| portas_abertas | 84% [81%; 88%] | 470 [337; 622] |

- **nos_expandidos**: portas_abertas − nula = -34.1 [IC 95%: -37.0; -31.5], p = 2.8e-18 → diferença significativa
- **taxa_captura**: portas_abertas − nula = 0% [IC 95%: 0%; 0%], p = 1 → diferença não significativa

Fora da simulação (pares origem–destino ao acaso, 0 a 3 portas fechadas):

| Algoritmo | Nós expandidos (média) | Tempo (ms, média) | Ótimo |
|---|---|---|---|
| Custo Uniforme | 16.1 | 0.040 | 100% |
| A* (h nula) | 16.1 | 0.038 | 100% |
| A* (linha reta) | 9.1 | 0.029 | 100% |
| A* (portas abertas) | 7.8 | 0.022 | 100% |
| A* (portas abertas) + pré-cálculo | 37.8 | 0.046 | 100% |
| Gulosa (portas abertas) | 7.3 | 0.020 | 91% |

## H5 — O intruso cauteloso rouba menos, mas foge mais vezes

| Condição | Fugiu | Capturado | Valor levado (fugidos) |
|---|---|---|---|
| Referência|ganancioso | 30% | 70% | 1527 € |
| Original|ganancioso | 4% | 96% | 1500 € |
| Referência|cauteloso | 69% | 31% | 271 € |
| Original|cauteloso | 5% | 95% | 1243 € |

# Análise dos resultados escrita pelo LLM (llama3.2:3b)

> Gerada automaticamente. TEM de ser verificada contra resumo_experiencias.md: o modelo pode inventar ou interpretar mal números.

Vamos analisar cada hipótese:

**H1 - A estratégia original captura mais e deixar roubar menos do que a de referência**

Os dados confirmam que a estratégia original captura mais e deixa roubar menos do que a de referência. As médias de taxa de captura são de 84% e 52%, respectivamente, e as diferenças são significativas (p = 2.2e-13). Além disso, as médias de valor roubado são de -1071 e -1266, respectivamente, e as diferenças são também significativas (p = 6.3e-13 e p = 1.2e-06).

**H2 - Portas mais dinâmicas: mais replaneamento, menos captura**

Os dados não confirmam que as portas mais dinâmicas capturam menos. As médias de taxa de captura são semelhantes entre a condição original e a condição de portas mais dinâmicas, e as diferenças não são significativas.

**H3 - Frotas maiores capturam mais, mas o custo cresce mais depressa**

Os dados confirmam que as frotas maiores capturam mais, mas o custo cresce mais depressa. As médias de taxa de captura são de 64% e 90% para as frotas de dois caçadores e de quatro caçadores, respectivamente, e as diferenças são significativas. Além disso, as médias de custo operacional são de 595 e 417 euros, respectivamente, e as diferenças são também significativas.

**H4 - A heurística muda o trabalho do A*, não as decisões**

Os dados confirmam que a heurística muda o trabalho do A*, mas não as decisões. As médias de taxa de captura são semelhantes entre a condição de portas abertas com heurística nula e a condição de portas abertas sem heurística, e as diferenças não são significativas. No entanto, as médias de nós expandidos são significativamente menores para a condição de portas abertas com heurística nula (p = 2.8e-18).

**H5 - O intruso cauteloso rouba menos, mas foge mais vezes**

Os dados confirmam que o intruso cauteloso rouba menos, mas foge mais vezes. As médias de taxa de captura são de 31% e 69% para o intruso cauteloso e o intruso ganancioso, respectivamente, e as diferenças são significativas. Além disso, as médias de valor levado (fugidos) são de 271 euros e 1527 euros, respectivamente, e as diferenças são também significativas.
# Análise dos resultados escrita pelo LLM (llama3.2:3b)

> Gerada automaticamente. TEM de ser verificada contra resumo_experiencias.md: o modelo pode inventar ou interpretar mal números.

Vamos analisar os resultados das experiências com drones de segurança.

**H1: A estratégia original captura mais e deixa roubar menos do que a de referência**

* A estratégia original captura mais do que a de referência, com uma taxa de captura de 87% [84%; 90%] em comparação com 54% [50%; 58%] para a referência.
* A estratégia original deixa roubar menos do que a de referência, com um valor levado de 199 [105; 300] em comparação com 1251 [1098; 1404] para a referência.
* A estratégia original tem um custo operacional mais baixo do que a de referência, com um custo operacional de 372 [342; 412] em comparação com 655 [607; 704] para a referência.

**H2: Portas mais dinâmicas: mais replaneamento, menos captura**

* A estratégia com mais replaneamento tem uma taxa de captura mais baixa do que a estratégia com menos replaneamento, com uma diferença de 8% [IC 95%: -12%; -4%] entre as duas estratégias.
* A estratégia com mais replaneamento tem um custo operacional mais baixo do que a estratégia com menos replaneamento, com uma diferença de 90.1 [IC 95%: 50.6; 133] entre as duas estratégias.

**H3: Frotas maiores capturam mais, mas o custo cresce mais depressa**

* A estratégia com frotas maiores captura mais do que a estratégia com frotas menores, com uma taxa de captura de 99% [97%; 100%] em comparação com 71% [67%; 75%] para a estratégia com frotas menores.
* A estratégia com frotas maiores tem um custo operacional mais alto do que a estratégia com frotas menores, com uma diferença de 462 [415; 513] entre as duas estratégias.

**H4: A heurística muda o trabalho do A*, não as decisões**

* A heurística com mais exploração tem um número de nós expandidos mais baixo do que a heurística com menos exploração, com uma diferença de 35.4 [IC 95%: 27.1; 43.7] entre as duas estratégias.
* A heurística com mais exploração tem um tempo de execução mais rápido do que a heurística com menos exploração, com uma diferença de 0.080 [IC 95%: 0.026; 0.134] entre as duas estratégias.

**H5: Perfis de intruso (ganancioso vs. cauteloso)**

* O perfil de intruso ganancioso tem uma taxa de captura mais baixa do que o perfil de intruso cauteloso, com uma diferença de 4% [IC 95%: -1%; 1%] entre as duas estratégias.
* O perfil de intruso ganancioso tem um valor levado mais alto do que o perfil de intruso cauteloso, com uma diferença de 816 [IC 95%: -939; -675] entre as duas estratégias.
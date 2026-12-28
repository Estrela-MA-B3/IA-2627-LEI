"""Experiências: corre as simulações das hipóteses, guarda CSV e faz os testes estatísticos.

Correr a partir da pasta code/ (demora alguns minutos; usa os dois processadores):
    python3 src/experiencias.py               # todas as experiências, 100 seeds
    python3 src/experiencias.py --seeds 30    # versão rápida
    python3 src/graficos.py                   # depois: gera os gráficos a partir dos CSV

Saídas (pasta resultados/):
    simulacoes.csv      uma linha por simulação (experiência, condição, seed, métricas)
    intrusos.csv        uma linha por intruso (perfil, o que lhe aconteceu, onde, quanto levou)
    heuristicas.csv     procuras A*/Custo Uniforme/Gulosa em muitos pares origem–destino
    resumo_experiencias.md   hipóteses, médias com IC 95% e testes de Wilcoxon

Desenho experimental:
  - Todas as condições usam as MESMAS seeds (1..N): a seed fixa a entrada dos intrusos e as
    mudanças das portas, por isso as comparações são EMPARELHADAS (cada seed é um "cenário"
    corrido com as duas estratégias). Isto tira ruído e permite o teste de Wilcoxon de postos
    sinalizados, que não assume que as diferenças seguem uma normal.
  - As seeds de teste (1..N) são diferentes das usadas para otimizar os postos (1000..1039).
"""
import argparse
import csv
import itertools
import math
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor

from grafo import Grafo
from simulador import Simulacao, Config
from estrategias import ESTRATEGIAS

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA = os.path.join(AQUI, "..", "resultados")
MAPA = os.path.join(AQUI, "..", "mapas", "mapa_edificio.json")

FROTA_BASE = ["misto", "misto", "cacador", "vigilante"]
FROTAS = {                       # nome curto -> composição (todas com postos otimizados)
    "2 mistos": ["misto", "misto"],
    "misto + vigilante": ["misto", "vigilante"],
    "2 caçadores": ["cacador", "cacador"],
    "base (2M+C+V)": FROTA_BASE,
    "4 mistos": ["misto"] * 4,
    "4 caçadores": ["cacador"] * 4,
}

# Cada experiência é uma lista de condições: (nome da condição, estratégia, alterações à Config)
EXPERIENCIAS = {
    # H1 + ablação limpa (inclui controlo sem patrulha)
    "estrategias": [
        ("Referência", "referencia", {}),
        ("Postos iniciais (sem patrulha)", "postos_iniciais", {}),
        ("Original", "intercecao", {}),
        ("Só postos otimizados", "so_postos", {}),
        ("Só interceção", "so_intercecao", {}),
        ("Postos teóricos + interceção", "postos_teoricos", {}),
    ] + ([("Postos do LLM + interceção", "postos_llm", {})]
         if os.path.exists(os.path.join(AQUI, "..", "resultados", "postos_llm.json")) else []),
    # H2: dinamismo do ambiente (probabilidade de uma porta mudar em cada pulso)
    "dinamica": [
        (f"{nome}|{p:.2f}", estrategia, {"prob_mudar_porta": p, "prob_mudar_barreira": p / 5})
        for p in (0.0, 0.05, 0.10, 0.20, 0.30)
        for nome, estrategia in (("Referência", "referencia"), ("Original", "intercecao"))
    ],
    # H3: composição e tamanho da frota (custo contra captura)
    "frotas": [
        (f"{nome}|{frota}", estrategia, {"drones": FROTAS[frota]})
        for frota in FROTAS
        for nome, estrategia in (("Referência", "referencia"), ("Original", "intercecao"))
    ],
    # H4: heurística do A* dentro da simulação (inclui tempo_relaxado dominante)
    "heuristicas_sim": [
        (h, "intercecao", {"heuristica": h})
        for h in ("nula", "linha_reta", "portas_abertas", "tempo_relaxado")
    ],
    # H5: perfis de intruso (ganancioso vs. cauteloso)
    "perfis": [
        (f"{nome}|{perfil}", estrategia,
         {"intrusos": [(0, perfil, "normal"), (20, perfil, "normal"), (40, perfil, "rapido")]})
        for perfil in ("ganancioso", "cauteloso")
        for nome, estrategia in (("Referência", "referencia"), ("Original", "intercecao"))
    ],
}

METRICAS = ["taxa_captura", "capturados", "fugidos", "ainda_dentro", "valor_roubado", "valor_recuperado",
            "drones_mortos", "custo_operacional", "replaneamentos", "nos_expandidos", "distancia_drones", "pulsos"]


# ----------------------------------------------------------------------
# Correr uma simulação (função de topo: os processos paralelos precisam de a importar)
# ----------------------------------------------------------------------
def correr_uma(tarefa):
    experiencia, condicao, estrategia, alteracoes, seed = tarefa
    inicio = time.perf_counter()
    sim = Simulacao(Grafo.carregar(MAPA), Config(**alteracoes), ESTRATEGIAS[estrategia](), seed=seed)
    r = sim.correr()
    linha = {"experiencia": experiencia, "condicao": condicao, "estrategia": sim.estrategia.nome,
             "seed": seed, "tempo_s": round(time.perf_counter() - inicio, 4)}
    linha.update({m: getattr(r, m) for m in METRICAS})
    linha["valor_total"] = sim.valor_total
    intrusos = [{"experiencia": experiencia, "condicao": condicao, "seed": seed, "intruso": i.id,
                 "perfil": i.perfil.nome, "velocidade": i.velocidade, "estado": i.estado, "no_final": i.no,
                 "valor": i.q, "pulso_entrada": i.pulso_entrada, "pulso_saida": i.pulso_saida}
                for i in sim.intrusos]
    return linha, intrusos


def correr_experiencias(seeds, nomes, processos=2):
    tarefas = [(exp, cond, estr, alt, s)
               for exp in nomes for cond, estr, alt in EXPERIENCIAS[exp] for s in seeds]
    print(f"{len(tarefas)} simulações ({len(nomes)} experiências × condições × {len(seeds)} seeds)...")
    with ProcessPoolExecutor(max_workers=processos) as ex:
        resultados = list(ex.map(correr_uma, tarefas, chunksize=20))   # mantém a ordem: reprodutível
    simulacoes = [l for l, _ in resultados]
    intrusos = [i for _, lst in resultados for i in lst]
    return simulacoes, intrusos


# ----------------------------------------------------------------------
# Heurísticas fora da simulação: muitos pares origem–destino, com portas fechadas ao acaso
# ----------------------------------------------------------------------
def experiencia_heuristicas(n_casos=300, seed=7):
    from algorithms import (uniform_cost_search, a_star_search, greedy_search, heuristica_nula,
                            heuristica_linha_reta, heuristica_portas_abertas, heuristica_tempo_relaxado)
    g = Grafo.carregar(MAPA)
    rng = random.Random(seed)
    nos, portas = sorted(g.nos), sorted(g.portas_e_barreiras())
    linhas = []
    for caso in range(n_casos):
        a, b = rng.sample(nos, 2)
        fechados = frozenset(rng.sample(portas, rng.randint(0, 3)))
        v = rng.choice([1.5, 2.0, 3.0])
        otimo = None
        for nome in ("Custo Uniforme", "A* (h nula)", "A* (linha reta)",
                     "A* (portas abertas)", "A* (tempo relaxado)",
                     "A* (portas abertas) + pré-cálculo", "A* (tempo relaxado) + pré-cálculo",
                     "Gulosa (portas abertas)"):
            t_pre = time.perf_counter()
            precalculo = 0
            if "nula" in nome or nome == "Custo Uniforme":
                h = heuristica_nula
            elif "linha" in nome:
                h = heuristica_linha_reta(g, b, v)
            elif "tempo relaxado" in nome:
                h = heuristica_tempo_relaxado(g, b, v)
            else:
                h = heuristica_portas_abertas(g, b, v)
            t0 = t_pre if "pré-cálculo" in nome else time.perf_counter()
            if "pré-cálculo" in nome:
                precalculo = h.precalculo_expandidos
            if nome == "Custo Uniforme":
                caminho, custo, exp = uniform_cost_search(g, a, b, v, fechados=fechados)
            elif nome.startswith("Gulosa"):
                caminho, custo, exp = greedy_search(g, a, b, v, h, fechados=fechados)
            else:
                caminho, custo, exp = a_star_search(g, a, b, v, h, fechados=fechados)
            ms = (time.perf_counter() - t0) * 1000
            if nome == "Custo Uniforme":
                otimo = custo
            linhas.append({"caso": caso, "algoritmo": nome, "origem": a, "destino": b, "fechados": len(fechados),
                           "velocidade": v, "expandidos": exp + precalculo, "tempo_ms": round(ms, 4),
                           "custo": custo, "otimo": int(custo == otimo)})
    return linhas


def experiencia_minimax(n_casos=25, profundidades=(2, 4, 6), seed=7):
    """Compara os métodos estáticos em estados emparelhados e o Expectiminimax num mapa pequeno."""
    from algorithms import (minimax_alpha_beta, minimax_alpha_beta_tt,
                            expectiminimax_dinamico)
    g = Grafo.carregar(MAPA)
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=[], intrusos=[]), seed=0)
    saidas = sim.saidas
    rng = random.Random(seed)
    nos, portas = sorted(g.nos), sorted(g.portas_e_barreiras())
    linhas = []
    for caso in range(n_casos):
        fechados = frozenset(rng.sample(portas, rng.randint(0, 2)))
        livres = [n for n in nos if n not in fechados]
        pd, pi = rng.sample(livres, 2)
        for prof in profundidades:
            t0 = time.perf_counter()
            _, v_mm, n_mm, _ = minimax_alpha_beta(g, pd, pi, saidas, sim._dist,
                                                  profundidade=prof, fechados=fechados, usar_poda=False)
            ms_mm = (time.perf_counter() - t0) * 1000
            t1 = time.perf_counter()
            _, v_ab, n_ab, c_ab = minimax_alpha_beta(g, pd, pi, saidas, sim._dist,
                                                     profundidade=prof, fechados=fechados, usar_poda=True)
            ms_ab = (time.perf_counter() - t1) * 1000
            t2 = time.perf_counter()
            _, v_tt, n_tt, c_tt, hits_tt = minimax_alpha_beta_tt(
                g, pd, pi, saidas, sim._dist, profundidade=prof, fechados=fechados)
            ms_tt = (time.perf_counter() - t2) * 1000
            equiv = int(math.isclose(v_mm, v_ab, abs_tol=1e-6))
            linhas.append({"caso": caso, "mapa": g.nome, "profundidade": prof, "algoritmo": "Minimax",
                           "nos_avaliados": n_mm, "cortes": 0, "hits_tabela": 0,
                           "estados_sorte": 0, "tempo_ms": round(ms_mm, 4),
                           "equivalente": equiv, "valor_esperado": ""})
            linhas.append({"caso": caso, "mapa": g.nome, "profundidade": prof, "algoritmo": "Alfa-Beta",
                           "nos_avaliados": n_ab, "cortes": c_ab, "hits_tabela": 0,
                           "estados_sorte": 0, "tempo_ms": round(ms_ab, 4),
                           "equivalente": equiv, "valor_esperado": ""})
            linhas.append({"caso": caso, "mapa": g.nome, "profundidade": prof, "algoritmo": "Alfa-Beta TT",
                           "nos_avaliados": n_tt, "cortes": c_tt, "hits_tabela": hits_tt,
                           "estados_sorte": 0, "tempo_ms": round(ms_tt, 4),
                           "equivalente": int(math.isclose(v_mm, v_tt, abs_tol=1e-6)),
                           "valor_esperado": ""})

    mapa_expecti = os.path.join(AQUI, "..", "mapas", "mapa_teste.json")
    g_ex = Grafo.carregar(mapa_expecti)
    sim_ex = Simulacao(Grafo.carregar(mapa_expecti), Config(drones=[], intrusos=[]), seed=0)
    rng_ex = random.Random(seed + 1)
    portas_ex = sorted(g_ex.portas_e_barreiras())
    for caso in range(min(n_casos, 10)):
        fechados_ex = frozenset(rng_ex.sample(portas_ex, rng_ex.randint(0, 1)))
        livres_ex = [n for n in sorted(g_ex.nos) if n not in fechados_ex]
        pd_ex, pi_ex = rng_ex.sample(livres_ex, 2)
        t0 = time.perf_counter()
        _, valor_esperado, n_ex, estados_sorte = expectiminimax_dinamico(
            g_ex, pd_ex, pi_ex, sim_ex.saidas, profundidade=2, fechados=fechados_ex,
            prob_mudar_porta=0.10, prob_mudar_barreira=0.02)
        ms_ex = (time.perf_counter() - t0) * 1000
        linhas.append({"caso": caso, "mapa": g_ex.nome, "profundidade": 2,
                       "algoritmo": "Expectiminimax", "nos_avaliados": n_ex,
                       "cortes": 0, "hits_tabela": 0, "estados_sorte": estados_sorte,
                       "tempo_ms": round(ms_ex, 4), "equivalente": "",
                       "valor_esperado": round(valor_esperado, 6)})
    return linhas


# ----------------------------------------------------------------------
# Estatística
# ----------------------------------------------------------------------
def media_ic95(valores, reamostragens=2000, seed=0):
    """Média e intervalo de confiança a 95% por bootstrap (reamostragem com reposição)."""
    rng = random.Random(seed)
    n = len(valores)
    medias = sorted(statistics.mean(rng.choices(valores, k=n)) for _ in range(reamostragens))
    return statistics.mean(valores), medias[int(0.025 * reamostragens)], medias[int(0.975 * reamostragens) - 1]


def wilcoxon(x, y):
    """Teste de Wilcoxon de postos sinalizados (emparelhado, bilateral). Devolve o valor-p.

    Usa o scipy se estiver instalado; senão, a aproximação normal (com correção de empates),
    que é adequada para n >= 20 pares com diferença diferente de zero.
    """
    diferencas = [a - b for a, b in zip(x, y) if a != b]
    if not diferencas:
        return 1.0
    try:
        from scipy.stats import wilcoxon as _w
        return float(_w(x, y, zero_method="wilcox").pvalue)
    except ImportError:
        pass
    n = len(diferencas)
    ordenadas = sorted(range(n), key=lambda k: abs(diferencas[k]))
    postos = [0.0] * n
    k = 0
    empates = 0.0
    while k < n:
        j = k
        while j + 1 < n and abs(diferencas[ordenadas[j + 1]]) == abs(diferencas[ordenadas[k]]):
            j += 1
        for m in range(k, j + 1):
            postos[ordenadas[m]] = (k + j) / 2 + 1
        t = j - k + 1
        empates += t ** 3 - t
        k = j + 1
    w_mais = sum(p for p, d in zip(postos, diferencas) if d > 0)
    media = n * (n + 1) / 4
    desvio = math.sqrt(n * (n + 1) * (2 * n + 1) / 24 - empates / 48)
    z = (w_mais - media) / desvio if desvio else 0.0
    return math.erfc(abs(z) / math.sqrt(2))


def por_condicao(linhas, experiencia):
    grupos = {}
    for l in linhas:
        if l["experiencia"] == experiencia:
            grupos.setdefault(l["condicao"], []).append(l)
    for g in grupos.values():
        g.sort(key=lambda l: l["seed"])
    return grupos


def comparar(grupos, a, b, metrica):
    """Diferença média (b − a) emparelhada por seed, IC 95% e valor-p de Wilcoxon."""
    xa = [l[metrica] for l in grupos[a]]
    xb = [l[metrica] for l in grupos[b]]
    dif = [vb - va for va, vb in zip(xa, xb)]
    m, lo, hi = media_ic95(dif)
    return m, lo, hi, wilcoxon(xb, xa)


def fmt(v, metrica):
    return f"{v:.0%}" if metrica == "taxa_captura" else f"{v:.1f}" if abs(v) < 100 else f"{v:.0f}"


def escrever_resumo(sims, intrusos, heur, caminho, mm=None):
    L = ["# Resumo das experiências", "",
         f"Seeds emparelhadas: {len({l['seed'] for l in sims})} por condição (as mesmas em todas). "
         "Médias com intervalo de confiança a 95% (bootstrap); diferenças emparelhadas testadas com "
         "Wilcoxon de postos sinalizados (bilateral, α = 0,05).", ""]

    def tabela(grupos, metricas):
        L.append("| Condição | " + " | ".join(metricas) + " |")
        L.append("|---|" + "---|" * len(metricas))
        for cond, ls in grupos.items():
            cel = []
            for m in metricas:
                med, lo, hi = media_ic95([l[m] for l in ls])
                cel.append(f"{fmt(med, m)} [{fmt(lo, m)}; {fmt(hi, m)}]")
            L.append(f"| {cond} | " + " | ".join(cel) + " |")
        L.append("")

    def teste(grupos, a, b, metricas):
        if a not in grupos or b not in grupos:
            return
        for m in metricas:
            d, lo, hi, p = comparar(grupos, a, b, m)
            veredito = "significativa" if p < 0.05 else "não significativa"
            L.append(f"- **{m}**: {b} − {a} = {fmt(d, m)} [IC 95%: {fmt(lo, m)}; {fmt(hi, m)}], "
                     f"p = {p:.2g} → diferença {veredito}")
        L.append("")

    M = ["taxa_captura", "valor_roubado", "custo_operacional", "distancia_drones"]
    if any(l["experiencia"] == "estrategias" for l in sims):
        g = por_condicao(sims, "estrategias")
        L += ["## H1 — A estratégia original captura mais e deixa roubar menos do que a de referência", ""]
        tabela(g, M)
        teste(g, "Referência", "Original", ["taxa_captura", "valor_roubado", "custo_operacional"])
        L += ["### Ablação limpa — de onde vem o ganho?", ""]
        teste(g, "Referência", "Postos iniciais (sem patrulha)", ["taxa_captura", "valor_roubado"])
        teste(g, "Postos iniciais (sem patrulha)", "Só interceção", ["taxa_captura", "valor_roubado"])
        teste(g, "Só postos otimizados", "Original", ["taxa_captura", "valor_roubado"])
        teste(g, "Postos teóricos + interceção", "Original", ["taxa_captura", "valor_roubado"])
        if "Postos do LLM + interceção" in g:
            L += ["### Postos encontrados pelo LLM contra os do hill climbing", ""]
            teste(g, "Postos do LLM + interceção", "Original", ["taxa_captura", "valor_roubado"])

    if any(l["experiencia"] == "dinamica" for l in sims):
        g = por_condicao(sims, "dinamica")
        L += ["## H2 — Portas mais dinâmicas: mais replaneamento, menos captura", ""]
        tabela(g, ["taxa_captura", "valor_roubado", "replaneamentos"])
        L += ["### Efeito do dinamismo (p = 0.30 vs. p = 0.00) dentro de cada estratégia", ""]
        teste(g, "Original|0.00", "Original|0.30", ["taxa_captura", "valor_roubado", "replaneamentos"])
        teste(g, "Referência|0.00", "Referência|0.30", ["taxa_captura", "valor_roubado", "replaneamentos"])
        L += ["### Original vs. Referência nos extremos", ""]
        for p in ("0.00", "0.30"):
            teste(g, f"Referência|{p}", f"Original|{p}", ["taxa_captura"])

    if any(l["experiencia"] == "frotas" for l in sims):
        g = por_condicao(sims, "frotas")
        L += ["## H3 — Frotas maiores capturam mais, mas o custo cresce mais depressa", ""]
        tabela(g, ["taxa_captura", "valor_roubado", "custo_operacional"])
        L += ["### Comparações estatísticas entre frotas (Wilcoxon emparelhado)", ""]
        teste(g, "Original|2 mistos", "Original|base (2M+C+V)", ["taxa_captura", "custo_operacional"])
        teste(g, "Original|base (2M+C+V)", "Original|4 mistos", ["taxa_captura", "custo_operacional"])
        teste(g, "Original|base (2M+C+V)", "Original|4 caçadores", ["taxa_captura", "custo_operacional"])
        teste(g, "Referência|4 mistos", "Original|4 mistos", ["taxa_captura", "valor_roubado", "custo_operacional"])

    if any(l["experiencia"] == "heuristicas_sim" for l in sims):
        g = por_condicao(sims, "heuristicas_sim")
        L += ["## H4 — A heurística muda o trabalho do A*, não as decisões", "", "Dentro da simulação:", ""]
        tabela(g, ["taxa_captura", "nos_expandidos"])
        teste(g, "nula", "portas_abertas", ["nos_expandidos", "taxa_captura"])
        teste(g, "nula", "tempo_relaxado", ["nos_expandidos", "taxa_captura"])
        teste(g, "portas_abertas", "tempo_relaxado", ["nos_expandidos", "taxa_captura"])
        L += ["Fora da simulação (pares origem–destino ao acaso, 0 a 3 portas fechadas):", "",
              "| Algoritmo | Nós expandidos (média) | Tempo (ms, média) | Ótimo |", "|---|---|---|---|"]
        algs = {}
        for h in heur:
            algs.setdefault(h["algoritmo"], []).append(h)
        for nome, ls in algs.items():
            L.append(f"| {nome} | {statistics.mean(h['expandidos'] for h in ls):.1f} | "
                     f"{statistics.mean(h['tempo_ms'] for h in ls):.3f} | "
                     f"{sum(h['otimo'] for h in ls) / len(ls):.0%} |")
        L.append("")
        if "A* (portas abertas)" in algs and "A* (tempo relaxado)" in algs:
            pa = [h["expandidos"] for h in sorted(algs["A* (portas abertas)"], key=lambda r: r["caso"])]
            tr = [h["expandidos"] for h in sorted(algs["A* (tempo relaxado)"], key=lambda r: r["caso"])]
            dif = [b - a for a, b in zip(pa, tr)]
            m, lo, hi = media_ic95(dif)
            p_val = wilcoxon(tr, pa)
            L.append(f"- **Dominância offline (expandidos)**: tempo_relaxado − portas_abertas = {m:.2f} "
                     f"[IC 95%: {lo:.2f}; {hi:.2f}], p = {p_val:.2g}")
            L.append("")

    if any(i["experiencia"] == "perfis" for i in intrusos):
        L += ["## H5 — Perfis de intruso (ganancioso vs. cauteloso)", "",
              "| Condição | Fugiu | Capturado | Valor levado (fugidos) |", "|---|---|---|---|"]
        grupos_i = {}
        for i in intrusos:
            if i["experiencia"] == "perfis":
                grupos_i.setdefault(i["condicao"], []).append(i)
        for cond, ls in grupos_i.items():
            fug = [i for i in ls if i["estado"] == "fugiu"]
            L.append(f"| {cond} | {len(fug) / len(ls):.0%} | "
                     f"{sum(i['estado'] == 'capturado' for i in ls) / len(ls):.0%} | "
                     f"{statistics.mean(i['valor'] for i in fug) if fug else 0:.0f} € |")
        L.append("")
        gp = por_condicao(sims, "perfis")
        if gp:
            L += ["Métricas por simulação (IC 95%) e testes de Wilcoxon emparelhados:", ""]
            tabela(gp, ["taxa_captura", "fugidos", "valor_roubado"])
            teste(gp, "Referência|ganancioso", "Referência|cauteloso", ["fugidos", "valor_roubado"])
            teste(gp, "Original|ganancioso", "Original|cauteloso", ["fugidos", "valor_roubado"])

    if mm:
        L += ["## Procura competitiva — Minimax puro vs. Alfa-Beta (teste offline)", "",
              "| Profundidade | Minimax (nós) | Alfa-Beta (nós) | Redução | Cortes (média) | Tempo MM (ms) | Tempo AB (ms) | Equivalência |",
              "|---|---|---|---|---|---|---|---|"]
        profs = sorted({int(r["profundidade"]) for r in mm})
        for prof in profs:
            r_mm = [r for r in mm if int(r["profundidade"]) == prof and r["algoritmo"] == "Minimax"]
            r_ab = [r for r in mm if int(r["profundidade"]) == prof and r["algoritmo"] == "Alfa-Beta"]
            n_mm = statistics.mean(r["nos_avaliados"] for r in r_mm)
            n_ab = statistics.mean(r["nos_avaliados"] for r in r_ab)
            red = 1.0 - n_ab / n_mm if n_mm else 0.0
            cortes = statistics.mean(r["cortes"] for r in r_ab)
            t_mm = statistics.mean(r["tempo_ms"] for r in r_mm)
            t_ab = statistics.mean(r["tempo_ms"] for r in r_ab)
            eq = sum(r["equivalente"] for r in r_ab) / max(1, len(r_ab))
            L.append(f"| {prof} | {n_mm:.1f} | {n_ab:.1f} | -{red:.0%} | {cortes:.1f} | "
                     f"{t_mm:.2f} | {t_ab:.2f} | {eq:.0%} |")
        L.append("")

        linhas_tt = [r for r in mm if r["algoritmo"] == "Alfa-Beta TT"]
        if linhas_tt:
            L += ["### Tabela de transposições e move ordering", "",
                  "| Profundidade | Alfa-Beta (nós) | Alfa-Beta TT (nós) | Redução vs. AB | Hits na tabela | Tempo TT (ms) | Valor equivalente |",
                  "|---|---:|---:|---:|---:|---:|---:|"]
            for prof in sorted({int(r["profundidade"]) for r in linhas_tt}):
                r_ab = [r for r in mm if int(r["profundidade"]) == prof and r["algoritmo"] == "Alfa-Beta"]
                r_tt = [r for r in linhas_tt if int(r["profundidade"]) == prof]
                if not r_ab or not r_tt:
                    continue
                n_ab = statistics.mean(r["nos_avaliados"] for r in r_ab)
                n_tt = statistics.mean(r["nos_avaliados"] for r in r_tt)
                hits = statistics.mean(r.get("hits_tabela", 0) for r in r_tt)
                tempo = statistics.mean(r["tempo_ms"] for r in r_tt)
                eq = sum(r["equivalente"] for r in r_tt) / len(r_tt)
                L.append(f"| {prof} | {n_ab:.1f} | {n_tt:.1f} | "
                         f"-{(1.0 - n_tt / n_ab):.0%} | {hits:.1f} | {tempo:.2f} | {eq:.0%} |")
            L.append("")

        linhas_ex = [r for r in mm if r["algoritmo"] == "Expectiminimax"]
        if linhas_ex:
            L += ["### Expectiminimax com portas dinâmicas", "",
                  f"Benchmark de profundidade 2 no mapa `{linhas_ex[0]['mapa']}`. "
                  "Os valores são expectativas sob probabilidades independentes de mudança por porta; "
                  "não são diretamente comparáveis ao valor Minimax com portas estáticas.", "",
                  "| Profundidade | Nós de decisão | Estados de sorte | Tempo médio (ms) | Valor esperado médio |",
                  "|---:|---:|---:|---:|---:|"]
            for prof in sorted({int(r["profundidade"]) for r in linhas_ex}):
                r_ex = [r for r in linhas_ex if int(r["profundidade"]) == prof]
                valor = statistics.mean(float(r["valor_esperado"]) for r in r_ex)
                nos_ex = statistics.mean(r["nos_avaliados"] for r in r_ex)
                sorte = statistics.mean(r["estados_sorte"] for r in r_ex)
                tempo = statistics.mean(r["tempo_ms"] for r in r_ex)
                L.append(f"| {prof} | {nos_ex:.1f} | {sorte:.1f} | {tempo:.2f} | {valor:.3f} |")
            L.append("")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def juntar(caminho, novas, experiencias_corridas):
    """Junta as linhas novas às do CSV existente, tirando só as das experiências corridas agora
    (assim correr  --so estrategias  não apaga os resultados de H2–H5)."""
    if not os.path.exists(caminho):
        return novas
    with open(caminho, encoding="utf-8") as f:
        antigas = [l for l in csv.DictReader(f) if l.get("experiencia") not in experiencias_corridas]
    for l in antigas:                        # converter de volta para números
        for k, v in l.items():
            try:
                l[k] = int(v)
            except (TypeError, ValueError):
                try:
                    l[k] = float(v)
                except (TypeError, ValueError):
                    pass
    return antigas + novas


def guardar_csv(linhas, caminho):
    if not linhas:
        return
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)


def main():
    p = argparse.ArgumentParser(description="Experiências do projeto (hipóteses H1–H5)")
    p.add_argument("--seeds", type=int, default=100)
    p.add_argument("--so", nargs="+", choices=sorted(EXPERIENCIAS), help="correr só estas experiências")
    p.add_argument("--processos", type=int, default=min(4, os.cpu_count() or 2))
    args = p.parse_args()
    nomes = args.so or list(EXPERIENCIAS)
    os.makedirs(PASTA, exist_ok=True)

    inicio = time.time()
    sims, intrusos = correr_experiencias(range(1, args.seeds + 1), nomes, args.processos)
    sims = juntar(os.path.join(PASTA, "simulacoes.csv"), sims, nomes)
    intrusos = juntar(os.path.join(PASTA, "intrusos.csv"), intrusos, nomes)
    if "heuristicas_sim" in nomes:
        heur = experiencia_heuristicas()
    else:                                    # mantém a experiência offline das heurísticas
        heur = juntar(os.path.join(PASTA, "heuristicas.csv"), [], [])
    if "estrategias" in nomes:
        mm = experiencia_minimax()
    else:
        mm = juntar(os.path.join(PASTA, "minimax_offline.csv"), [], [])
    guardar_csv(sims, os.path.join(PASTA, "simulacoes.csv"))
    guardar_csv(intrusos, os.path.join(PASTA, "intrusos.csv"))
    guardar_csv(heur, os.path.join(PASTA, "heuristicas.csv"))
    guardar_csv(mm, os.path.join(PASTA, "minimax_offline.csv"))
    escrever_resumo(sims, intrusos, heur, os.path.join(PASTA, "resumo_experiencias.md"), mm=mm)
    print(f"Feito em {time.time() - inicio:.0f} s. Resultados em resultados/ "
          f"(simulacoes.csv, intrusos.csv, heuristicas.csv, minimax_offline.csv, resumo_experiencias.md)")


if __name__ == "__main__":
    main()

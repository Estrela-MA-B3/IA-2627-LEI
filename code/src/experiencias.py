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
    # H1 + ablação: estratégia original contra a de referência, e cada parte da original sozinha
    "estrategias": [
        ("Referência", "referencia", {}),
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
    # H4: heurística do A* dentro da simulação (mesmas decisões? quanto trabalho?)
    "heuristicas_sim": [
        (h, "intercecao", {"heuristica": h}) for h in ("nula", "linha_reta", "portas_abertas")
    ],
    # H5: perfis de intruso (3 intrusos do mesmo perfil por simulação)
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
                            heuristica_linha_reta, heuristica_portas_abertas)
    g = Grafo.carregar(MAPA)
    rng = random.Random(seed)
    nos, portas = sorted(g.nos), sorted(g.portas_e_barreiras())
    linhas = []
    for caso in range(n_casos):
        a, b = rng.sample(nos, 2)
        fechados = frozenset(rng.sample(portas, rng.randint(0, 3)))
        v = rng.choice([1.5, 2.0, 3.0])
        otimo = None
        for nome in ("Custo Uniforme", "A* (h nula)", "A* (linha reta)", "A* (portas abertas)",
                     "A* (portas abertas) + pré-cálculo", "Gulosa (portas abertas)"):
            # O tempo do pré-cálculo (Dijkstra da heurística das portas abertas) só conta na
            # linha "+ pré-cálculo"; nas outras mede-se só a procura, como os nós expandidos.
            t_pre = time.perf_counter()
            precalculo = 0
            if "nula" in nome or nome == "Custo Uniforme":
                h = heuristica_nula
            elif "linha" in nome:
                h = heuristica_linha_reta(g, b, v)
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


def escrever_resumo(sims, intrusos, heur, caminho):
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
        L += ["### Ablação — de onde vem o ganho?", ""]
        teste(g, "Só postos otimizados", "Original", ["taxa_captura", "valor_roubado"])
        teste(g, "Postos teóricos + interceção", "Original", ["taxa_captura", "valor_roubado"])
        if "Postos do LLM + interceção" in g:
            L += ["### Postos encontrados pelo LLM contra os do hill climbing", ""]
            teste(g, "Postos do LLM + interceção", "Original", ["taxa_captura", "valor_roubado"])

    if any(l["experiencia"] == "dinamica" for l in sims):
        g = por_condicao(sims, "dinamica")
        L += ["## H2 — Portas mais dinâmicas: mais replaneamento, menos captura", ""]
        tabela(g, ["taxa_captura", "valor_roubado", "replaneamentos"])
        for p in ("0.00", "0.30"):
            teste(g, f"Referência|{p}", f"Original|{p}", ["taxa_captura"])

    if any(l["experiencia"] == "frotas" for l in sims):
        g = por_condicao(sims, "frotas")
        L += ["## H3 — Frotas maiores capturam mais, mas o custo cresce mais depressa", ""]
        tabela(g, ["taxa_captura", "valor_roubado", "custo_operacional"])

    if any(l["experiencia"] == "heuristicas_sim" for l in sims):
        g = por_condicao(sims, "heuristicas_sim")
        L += ["## H4 — A heurística muda o trabalho do A*, não as decisões", "", "Dentro da simulação:", ""]
        tabela(g, ["taxa_captura", "nos_expandidos"])
        teste(g, "nula", "portas_abertas", ["nos_expandidos", "taxa_captura"])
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

    if any(i["experiencia"] == "perfis" for i in intrusos):
        L += ["## H5 — O intruso cauteloso rouba menos, mas foge mais vezes", "",
              "| Condição | Fugiu | Capturado | Valor levado (fugidos) |", "|---|---|---|---|"]
        grupos = {}
        for i in intrusos:
            if i["experiencia"] == "perfis":
                grupos.setdefault(i["condicao"], []).append(i)
        for cond, ls in grupos.items():
            fug = [i for i in ls if i["estado"] == "fugiu"]
            L.append(f"| {cond} | {len(fug) / len(ls):.0%} | "
                     f"{sum(i['estado'] == 'capturado' for i in ls) / len(ls):.0%} | "
                     f"{statistics.mean(i['valor'] for i in fug) if fug else 0:.0f} € |")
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
    p.add_argument("--processos", type=int, default=2)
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
    guardar_csv(sims, os.path.join(PASTA, "simulacoes.csv"))
    guardar_csv(intrusos, os.path.join(PASTA, "intrusos.csv"))
    guardar_csv(heur, os.path.join(PASTA, "heuristicas.csv"))
    escrever_resumo(sims, intrusos, heur, os.path.join(PASTA, "resumo_experiencias.md"))
    print(f"Feito em {time.time() - inicio:.0f} s. Resultados em resultados/ "
          f"(simulacoes.csv, intrusos.csv, heuristicas.csv, resumo_experiencias.md)")


if __name__ == "__main__":
    main()

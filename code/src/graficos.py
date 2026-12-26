"""Gera os gráficos (PNG) a partir dos CSV das experiências.

Correr a partir da pasta code/, depois de src/experiencias.py:
    python3 src/graficos.py

Os PNG ficam em resultados/graficos/ e estão prontos para o relatório. Precisa do matplotlib
(pip install matplotlib).
"""
import csv
import os
import statistics

import matplotlib
matplotlib.use("Agg")                       # gera ficheiros sem abrir janelas
import matplotlib.pyplot as plt             # noqa: E402

from experiencias import media_ic95, FROTAS  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, "..", "resultados")
PASTA = os.path.join(RES, "graficos")

# Paleta categórica validada (ordem fixa; a cor segue a entidade, não a posição)
COR = {"Referência": "#257de0", "Original": "#f47230", "LLM": "#00b894", "extra": "#6a4ce2"}
TEXTO, TEXTO2, GRELHA = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRELHA, "axes.labelcolor": TEXTO2, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlecolor": TEXTO, "xtick.color": TEXTO2, "ytick.color": TEXTO2,
    "axes.grid": True, "grid.color": GRELHA, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "figure.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 2,
})


def ler(nome):
    caminho = os.path.join(RES, nome)
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    for l in linhas:
        for k, v in l.items():
            try:
                l[k] = float(v)
            except (TypeError, ValueError):
                pass
    return linhas


def grupos(linhas, experiencia):
    g = {}
    for l in linhas:
        if l["experiencia"] == experiencia:
            g.setdefault(l["condicao"], []).append(l)
    return g


def guardar(fig, nome):
    os.makedirs(PASTA, exist_ok=True)
    if fig._suptitle is not None:            # título geral acima dos títulos dos painéis
        fig._suptitle.set_y(1.04)
    fig.savefig(os.path.join(PASTA, nome), facecolor="white")
    plt.close(fig)
    print(f"  {nome}")


def barras_ic(ax, nomes, listas, metrica, cores, percent=False):
    """Barras horizontais com a média e o IC 95% (bootstrap) de cada condição."""
    medias, erros = [], []
    for vals in listas:
        m, lo, hi = media_ic95(vals)
        medias.append(m)
        erros.append((m - lo, hi - m))
    y = range(len(nomes))
    ax.barh(y, medias, color=cores, height=0.55, xerr=list(zip(*erros)),
            error_kw={"ecolor": TEXTO2, "elinewidth": 1.2, "capsize": 3})
    ax.set_yticks(list(y), nomes)
    if not ax.yaxis_inverted():
        ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    for k, m in enumerate(medias):
        ax.text(m + erros[k][1], k, f"  {m:.0%}" if percent else f"  {m:.0f}", va="center", color=TEXTO, fontsize=9)
    if percent:
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))


# ----------------------------------------------------------------------
def h1_estrategias(sims):
    g = grupos(sims, "estrategias")
    if not g:
        return
    nomes = list(g)
    cores = [
        COR["Referência"] if n == "Referência" else
        COR["Original"] if n == "Original" else
        COR["extra"] if "Minimax" in n else
        COR["LLM"] if "LLM" in n else "#9c9c9c"
        for n in nomes
    ]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.4), sharey=True)
    barras_ic(a1, nomes, [[l["taxa_captura"] for l in g[n]] for n in nomes], "taxa_captura", cores, percent=True)
    a1.set_title("Taxa de captura")
    barras_ic(a2, nomes, [[l["valor_roubado"] for l in g[n]] for n in nomes], "valor_roubado", cores)
    a2.set_title("Valor roubado (€)")
    fig.suptitle(f"H1 e ablação: estratégias de coordenação ({len(g[nomes[0]])} seeds, média e IC 95%)",
                 x=0.01, ha="left", color=TEXTO, fontsize=12, fontweight="bold")
    guardar(fig, "h1_estrategias.png")


def h2_dinamica(sims):
    g = grupos(sims, "dinamica")
    if not g:
        return
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.6))
    for estrategia in ("Referência", "Original"):
        conds = sorted((c for c in g if c.startswith(estrategia + "|")), key=lambda c: float(c.split("|")[1]))
        xs = [float(c.split("|")[1]) for c in conds]
        for ax, metrica in ((a1, "taxa_captura"), (a2, "replaneamentos")):
            ics = [media_ic95([l[metrica] for l in g[c]]) for c in conds]
            ax.plot(xs, [m for m, _, _ in ics], marker="o", markersize=6, color=COR[estrategia], label=estrategia)
            ax.fill_between(xs, [lo for _, lo, _ in ics], [hi for _, _, hi in ics], color=COR[estrategia], alpha=0.15, lw=0)
            ax.annotate(estrategia, (xs[-1], ics[-1][0]), xytext=(6, 0), textcoords="offset points",
                        va="center", color=TEXTO, fontsize=9)
    a1.set_title("Taxa de captura")
    a1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    a2.set_title("Replaneamentos por simulação")
    for ax in (a1, a2):
        ax.set_xlabel("probabilidade de uma porta mudar, por pulso")
        ax.set_xlim(right=max(xs) * 1.25)
    # sem legenda: cada linha tem o nome na ponta
    fig.suptitle("H2: efeito do dinamismo das portas (média e IC 95%)", x=0.01, ha="left",
                 color=TEXTO, fontsize=12, fontweight="bold")
    guardar(fig, "h2_dinamica.png")


def h3_frotas(sims):
    g = grupos(sims, "frotas")
    if not g:
        return
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for estrategia in ("Referência", "Original"):
        xs, ys, nomes = [], [], []
        for frota in FROTAS:
            ls = g.get(f"{estrategia}|{frota}")
            if ls:
                xs.append(statistics.mean(l["custo_operacional"] for l in ls))
                ys.append(statistics.mean(l["taxa_captura"] for l in ls))
                nomes.append(frota)
        ax.scatter(xs, ys, s=60, color=COR[estrategia], label=estrategia, edgecolor="white", linewidth=1.5, zorder=3)
        if estrategia == "Original":
            for x, y, n in zip(xs, ys, nomes):
                ax.annotate(n, (x, y), xytext=(7, -3), textcoords="offset points", fontsize=8.5, color=TEXTO,
                            bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.8})
    for frota in FROTAS:                    # seta da referência para a original, por frota
        a, b = g.get(f"Referência|{frota}"), g.get(f"Original|{frota}")
        if a and b:
            ax.annotate("", xy=(statistics.mean(l["custo_operacional"] for l in b), statistics.mean(l["taxa_captura"] for l in b)),
                        xytext=(statistics.mean(l["custo_operacional"] for l in a), statistics.mean(l["taxa_captura"] for l in a)),
                        arrowprops={"arrowstyle": "->", "color": "#b3b3b3", "lw": 1})
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_xlabel("custo operacional médio (por missão)")
    ax.set_ylabel("taxa de captura média")
    ax.legend(loc="lower right")
    ax.set_title("H3: custo contra captura, por frota (setas: referência → original)", loc="left")
    guardar(fig, "h3_frotas_custo_captura.png")


def h4_heuristicas(heur, sims):
    if not heur:
        return
    algs = {}
    for h in heur:
        algs.setdefault(h["algoritmo"], []).append(h["expandidos"])
    nomes = list(algs)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.4, 4.2), gridspec_kw={"width_ratios": [1.55, 1], "wspace": 0.45})
    cores = [
        "#9c9c9c" if "Gulosa" in n or "Uniforme" in n else
        COR["extra"] if "tempo relaxado" in n else COR["Referência"]
        for n in nomes
    ]
    barras_ic(a1, nomes, [algs[n] for n in nomes], "expandidos", cores)
    a1.set_title(f"Nós expandidos por procura ({len(algs[nomes[0]])} pares ao acaso)")
    g = grupos(sims, "heuristicas_sim")
    if g:
        rotulos = {"nula": "h nula", "linha_reta": "Linha reta",
                   "portas_abertas": "Portas abertas", "tempo_relaxado": "Tempo relaxado"}
        hs = list(g)
        nomes_s = [rotulos.get(h, h) for h in hs]
        cores_s = [COR["extra"] if h == "tempo_relaxado" else COR["Original"] for h in hs]
        barras_ic(a2, nomes_s, [[l["nos_expandidos"] for l in g[h]] for h in hs], "nos_expandidos", cores_s)
        a2.set_title("Nós expandidos por simulação")
    fig.suptitle("H4: impacto da heurística no esforço de procura (média e IC 95%)", x=0.01, ha="left",
                 color=TEXTO, fontsize=12, fontweight="bold")
    guardar(fig, "h4_heuristicas.png")


def h5_perfis(intrusos):
    ls = [i for i in intrusos if i["experiencia"] == "perfis"]
    if not ls:
        return
    fig, ax = plt.subplots(figsize=(7, 3.4))
    perfis = [p for p in ("ganancioso", "cauteloso", "evasivo")
              if any(i["condicao"].endswith("|" + p) for i in ls)]
    largura = 0.36
    for k, estrategia in enumerate(("Referência", "Original")):
        valores = []
        for perfil in perfis:
            sel = [i for i in ls if i["condicao"] == f"{estrategia}|{perfil}"]
            valores.append(sum(i["estado"] == "fugiu" for i in sel) / max(1, len(sel)))
        xs = [p + (k - 0.5) * (largura + 0.02) for p in range(len(perfis))]
        ax.bar(xs, valores, width=largura, color=COR[estrategia], label=estrategia)
        for x, v in zip(xs, valores):
            ax.text(x, v, f"{v:.0%}", ha="center", va="bottom", fontsize=9, color=TEXTO)
    ax.set_xticks(range(len(perfis)), perfis)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, 0.80)
    ax.set_ylabel("intrusos que fugiram")
    ax.legend()
    ax.set_title("H5: fugas por perfil de intruso", loc="left")
    guardar(fig, "h5_perfis.png")


def mapa_capturas(intrusos):
    """Mapa do edifício com o número de capturas em cada nó (referência vs. original)."""
    from grafo import Grafo, ENTRADA_SAIDA, SALA_BENS
    ls = [i for i in intrusos if i["experiencia"] == "estrategias"]
    if not ls:
        return
    g = Grafo.carregar(os.path.join(AQUI, "..", "mapas", "mapa_edificio.json"))
    fig, eixos = plt.subplots(1, 2, figsize=(12, 4.6))
    maximo = 1
    contagens = {}
    for estrategia in ("Referência", "Original"):
        c = {}
        for i in ls:
            if i["condicao"] == estrategia and i["estado"] == "capturado":
                c[i["no_final"]] = c.get(i["no_final"], 0) + 1
        contagens[estrategia] = c
        maximo = max([maximo] + list(c.values()))
    for ax, estrategia in zip(eixos, ("Referência", "Original")):
        for a in g.nos:
            for b, _ in g.vizinhos(a):
                if a < b:
                    ax.plot([g.nos[a].x, g.nos[b].x], [g.nos[a].y, g.nos[b].y], color=GRELHA, lw=1.5, zorder=1)
        for n, no in g.nos.items():
            k = contagens[estrategia].get(n, 0)
            marcador = "s" if no.tipo == ENTRADA_SAIDA else "D" if no.tipo == SALA_BENS else "o"
            ax.scatter(no.x, no.y, s=25 + 500 * k / maximo, marker=marcador, zorder=2,
                       color=COR[estrategia] if k else "white", edgecolor=COR[estrategia] if k else "#b3b3b3",
                       linewidth=1.2, alpha=0.85 if k else 1)
            if k >= maximo * 0.15:               # rótulo à direita, fora da marca
                ax.annotate(f"{n}: {k}", (no.x, no.y), xytext=(6 + 11 * (k / maximo) ** 0.5, 0),
                            textcoords="offset points", ha="left", va="center", fontsize=8, color=TEXTO,
                            bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.8})
        total = sum(contagens[estrategia].values())
        ax.set_title(f"{estrategia}: {total} capturas", loc="left")
        ax.set_aspect("equal")
        ax.axis("off")
    fig.suptitle("Onde acontecem as capturas (área ∝ nº de capturas; ■ saída, ◆ sala com bens)",
                 x=0.01, ha="left", color=TEXTO, fontsize=12, fontweight="bold")
    guardar(fig, "mapa_capturas.png")


def otimizacao_postos():
    """Convergência da procura de postos: hill climbing e LLM (se houver registos)."""
    from experiencias import FROTA_BASE
    frota = "mapa_edificio|" + ",".join(FROTA_BASE)            # só a frota por omissão
    linhas = [l for l in ler("historico_otimizacao.csv") if l["chave"] == frota]
    if not linhas:
        return
    fig, ax = plt.subplots(figsize=(7.5, 4))
    metodos = list(dict.fromkeys(l["metodo"] for l in linhas))
    for k, metodo in enumerate(metodos):
        sel = sorted((l for l in linhas if l["metodo"] == metodo), key=lambda l: l["avaliacao"])
        melhor, xs, ys = -9, [], []
        for l in sel:
            melhor = max(melhor, l["f"])
            xs.append(l["avaliacao"])
            ys.append(melhor)
        cor = COR["LLM"] if "LLM" in metodo else list(COR.values())[k % 2]
        ax.step(xs, ys, where="post", color=cor, label=metodo)
        ax.annotate(f"{ys[-1]:.2f}", (xs[-1], ys[-1]), xytext=(5, 4 if "LLM" in metodo else 0),
                    textcoords="offset points", va="center", fontsize=9, color=TEXTO,
                    bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.85})
    ax.set_xlabel("estados avaliados (cada um = 40 simulações de treino)")
    ax.set_ylabel("melhor f até aqui (captura − fração roubada)")
    ax.legend(loc="lower right")
    ax.set_title("Procura dos postos (frota por omissão): hill climbing vs. LLM", loc="left")
    guardar(fig, "otimizacao_postos.png")


def minimax_offline(mm):
    if not mm:
        return
    profs = sorted({int(r["profundidade"]) for r in mm})
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.5, 3.5))
    cores_m = {"Minimax": COR["Referência"], "Alfa-Beta": COR["extra"]}
    medias_nos = {}
    for alg in ("Minimax", "Alfa-Beta"):
        nos = [statistics.mean(r["nos_avaliados"] for r in mm if int(r["profundidade"]) == p and r["algoritmo"] == alg)
               for p in profs]
        tms = [statistics.mean(r["tempo_ms"] for r in mm if int(r["profundidade"]) == p and r["algoritmo"] == alg)
               for p in profs]
        medias_nos[alg] = nos
        a1.plot(profs, nos, marker="o", color=cores_m[alg], label=alg)
        a2.plot(profs, tms, marker="o", color=cores_m[alg], label=alg)
    for i, p in enumerate(profs):
        red = 1.0 - medias_nos["Alfa-Beta"][i] / max(1e-9, medias_nos["Minimax"][i])
        a1.annotate(f"-{red:.0%}", (p, medias_nos["Alfa-Beta"][i]), xytext=(0, -14),
                    textcoords="offset points", ha="center", fontsize=8.5, color=COR["extra"])
    a1.set_yscale("log")
    a1.set_ylim(bottom=5)
    a2.set_yscale("log")
    a1.set_title("Nós avaliados por decisão (escala log)")
    a2.set_title("Tempo médio por decisão (ms, escala log)")
    for ax in (a1, a2):
        ax.set_xticks(profs)
        ax.set_xlabel("profundidade máxima da árvore")
        ax.legend(loc="upper left")
    fig.suptitle("Procura competitiva: Minimax puro vs. cortes Alfa-Beta (teste offline)",
                 x=0.01, ha="left", color=TEXTO, fontsize=12, fontweight="bold")
    guardar(fig, "minimax_offline.png")


def tatico_regime(sims):
    g = grupos(sims, "tatico")
    if not g:
        return
    ordem = [n for n in ("Só postos otimizados", "Original", "Postos otimizados + Minimax",
                         "Original|cauteloso", "Original|evasivo", "Minimax|evasivo") if n in g]
    cores = [
        COR["Original"] if n in ("Original", "Original|cauteloso", "Original|evasivo") else
        COR["extra"] if "Minimax" in n else "#9c9c9c"
        for n in ordem
    ]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 4.0), sharey=True)
    barras_ic(a1, ordem, [[l["taxa_captura"] for l in g[n]] for n in ordem], "taxa_captura", cores, percent=True)
    a1.set_title("Taxa de captura")
    barras_ic(a2, ordem, [[l["valor_roubado"] for l in g[n]] for n in ordem], "valor_roubado", cores)
    a2.set_title("Valor roubado (€)")
    fig.suptitle("Regime tático (deteção a 1 aresta aberta): interceção, Minimax e evasão (média e IC 95%)",
                 x=0.01, ha="left", color=TEXTO, fontsize=11.5, fontweight="bold")
    guardar(fig, "tatico_regime.png")


def main():
    sims, intrusos, heur = ler("simulacoes.csv"), ler("intrusos.csv"), ler("heuristicas.csv")
    mm = ler("minimax_offline.csv")
    if not sims and not ler("historico_otimizacao.csv"):
        print("Não há resultados: corre primeiro  python3 src/experiencias.py")
        return
    print("Gráficos em resultados/graficos/:")
    h1_estrategias(sims)
    h2_dinamica(sims)
    h3_frotas(sims)
    h4_heuristicas(heur, sims)
    h5_perfis(intrusos)
    tatico_regime(sims)
    minimax_offline(mm)
    mapa_capturas(intrusos)
    otimizacao_postos()


if __name__ == "__main__":
    main()

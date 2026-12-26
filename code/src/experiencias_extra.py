"""Experiências complementares (não alteram os resultados principais):
  A) Escalabilidade das meta-heurísticas (orçamento 48 vs. 16 avaliações, 5 repetições)
  B) Sensibilidade ao raio de comunicação (0, 15, 30, 50, 100 m; regime base; 100 seeds)

Correr a partir de code/:
    python3 src/experiencias_extra.py
"""
import argparse
import csv
import inspect
import json
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor

from grafo import Grafo
from simulador import Simulacao, Config
from estrategias import ESTRATEGIAS
from otimizacao import (
    avaliar, chave, carregar_postos,
    SEEDS_TREINO, SEEDS_TESTE, FICHEIRO_POSTOS,
)
from experiencias import media_ic95, wilcoxon, fmt, MAPA, FROTA_BASE
import comparar_procuras as CP
import otimizacao as OT

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, "..", "resultados")


def _resolver_fn(nome):
    for mod in (OT, CP):
        if hasattr(mod, nome):
            return getattr(mod, nome)
    raise ImportError(f"Função '{nome}' não encontrada em otimizacao.py nem comparar_procuras.py")


def _chamar_otimizador(fn, *, f, grafo, nos, ids, inicio, orcamento, rng):
    params = inspect.signature(fn).parameters
    pool = {
        "f": f, "grafo": grafo, "nos": nos, "ids": ids,
        "inicio": inicio, "orcamento": orcamento, "rng": rng,
    }
    kwargs = {k: pool[k] for k in params if k in pool}
    res = fn(**kwargs)
    if isinstance(res, tuple):
        for item in reversed(res):
            if isinstance(item, list):
                return item
    return res


def _correr_otim_rep(tarefa):
    nome_metodo, nome_fn, rep, orcamento = tarefa
    grafo = Grafo.carregar(MAPA)
    sim0 = Simulacao(grafo, Config(drones=list(FROTA_BASE)), seed=0)
    inicio = {d.id: d.posto for d in sim0.drones}
    nos = sorted(grafo.nos)
    ids = sorted(inicio)

    cache = {}
    def f(postos):
        k = tuple(sorted(postos.items()))
        if k not in cache:
            cache[k] = avaliar(MAPA, FROTA_BASE, postos, SEEDS_TREINO)
        return cache[k]

    fn = _resolver_fn(nome_fn)
    offsets = {"Procura aleatória": 100, "Hill climbing (1.ª escolha)": 200,
               "Simulated annealing": 300, "Algoritmo genético": 400}
    rng = random.Random(offsets.get(nome_metodo, 500) + rep - 1)
    hist = _chamar_otimizador(
        fn, f=f, grafo=grafo, nos=nos, ids=ids,
        inicio=inicio, orcamento=orcamento, rng=rng,
    )[:orcamento]

    linhas = []
    melhor_f, melhor_p = -1e9, inicio
    for idx, (postos, val) in enumerate(hist, start=1):
        if val > melhor_f:
            melhor_f, melhor_p = val, dict(postos)
        linhas.append({
            "metodo": nome_metodo,
            "repeticao": rep,
            "avaliacao": idx,
            "f": round(val, 4),
            "melhor_ate_aqui": round(melhor_f, 4),
        })

    # Garantir comprimento exato = orcamento caso um método pare antes
    while len(linhas) < orcamento:
        idx = len(linhas) + 1
        linhas.append({
            "metodo": nome_metodo,
            "repeticao": rep,
            "avaliacao": idx,
            "f": round(melhor_f, 4),
            "melhor_ate_aqui": round(melhor_f, 4),
        })

    f_teste = avaliar(MAPA, FROTA_BASE, melhor_p, SEEDS_TESTE)
    resumo_rep = {
        "metodo": nome_metodo,
        "repeticao": rep,
        "f_treino_16": linhas[min(15, orcamento - 1)]["melhor_ate_aqui"],
        "f_treino_final": round(melhor_f, 4),
        "f_teste_final": round(f_teste, 4),
        "avaliacoes_unicas": len(cache),
        "melhores_postos": melhor_p,
    }
    return linhas, resumo_rep


def correr_extra_a(orcamento=48, repeticoes=5, processos=4):
    t0 = time.time()
    metodos = [
        ("Procura aleatória", "procura_aleatoria"),
        ("Hill climbing (1.ª escolha)", "hill_climbing_primeira_escolha"),
        ("Simulated annealing", "simulated_annealing"),
        ("Algoritmo genético", "algoritmo_genetico"),
    ]
    tarefas = [
        (nome, fn, rep, orcamento)
        for nome, fn in metodos
        for rep in range(1, repeticoes + 1)
    ]
    print(f"=== [Extra A] Escalabilidade das meta-heurísticas ({orcamento} aval. × {repeticoes} reps, {processos} proc.) ===")
    with ProcessPoolExecutor(max_workers=processos) as ex:
        resultados = list(ex.map(_correr_otim_rep, tarefas))

    linhas = [l for bloco, _ in resultados for l in bloco]
    resumos = [r for _, r in resultados]

    csv_path = os.path.join(RES, "escalabilidade_metaheuristicas.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fch:
        w = csv.DictWriter(fch, fieldnames=["metodo", "repeticao", "avaliacao", "f", "melhor_ate_aqui"])
        w.writeheader()
        w.writerows(linhas)

    print(f"  Concluído em {time.time() - t0:.1f} s -> resultados/escalabilidade_metaheuristicas.csv")
    return linhas, resumos


def _correr_sim_comm(tarefa):
    regime, condicao, estrategia, alteracoes, seed = tarefa
    sim = Simulacao(Grafo.carregar(MAPA), Config(**alteracoes), ESTRATEGIAS[estrategia](), seed=seed)
    r = sim.correr()
    return {
        "regime": regime,
        "condicao": condicao,
        "raio": alteracoes.get("raio_comunicacao", 15.0),
        "seed": seed,
        "taxa_captura": r.taxa_captura,
        "valor_roubado": r.valor_roubado,
        "custo_operacional": r.custo_operacional,
        "distancia_drones": r.distancia_drones,
        "replaneamentos": r.replaneamentos,
    }


def correr_extra_b(seeds=100, processos=4):
    t0 = time.time()
    raios = [0, 15, 30, 50, 100]
    tarefas = []
    for r in raios:
        alt = {"raio_comunicacao": float(r)}
        tarefas.extend(
            ("base", f"Original|{r}m", "intercecao", alt, s)
            for s in range(1, seeds + 1)
        )
    # Controlo sem interceção no raio máximo (isola o efeito puro da comunicação na interceção)
    tarefas.extend(
        ("base", "Só postos|100m", "so_postos", {"raio_comunicacao": 100.0}, s)
        for s in range(1, seeds + 1)
    )

    print(f"=== [Extra B] Sensibilidade ao raio de comunicação ({len(tarefas)} simulações, {processos} proc.) ===")
    with ProcessPoolExecutor(max_workers=processos) as ex:
        linhas = list(ex.map(_correr_sim_comm, tarefas, chunksize=25))

    csv_path = os.path.join(RES, "sensibilidade_comunicacao.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as fch:
        w = csv.DictWriter(fch, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)

    print(f"  Concluído em {time.time() - t0:.1f} s -> resultados/sensibilidade_comunicacao.csv")
    return linhas, raios


def gerar_graficos(linhas_a, orcamento, linhas_b, raios):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import graficos as G

    # Referências do pipeline principal (LLM 16 aval. e HC completo)
    ref_llm, ref_hc = None, None
    k = chave(Grafo.carregar(MAPA).nome, FROTA_BASE)
    p_llm = os.path.join(RES, "postos_llm.json")
    if os.path.exists(p_llm):
        info = json.load(open(p_llm, encoding="utf-8")).get(k)
        if info:
            ref_llm = info.get("f_treino")
    if os.path.exists(FICHEIRO_POSTOS):
        info = json.load(open(FICHEIRO_POSTOS, encoding="utf-8")).get(k)
        if info:
            ref_hc = info.get("f_treino")

    # Gráfico Extra A: convergência 1..48 avaliações
    cores = {
        "Procura aleatória": "#257de0",
        "Hill climbing (1.ª escolha)": "#f47230",
        "Simulated annealing": "#2ca02c",
        "Algoritmo genético": "#9467bd",
    }
    fig, ax = plt.subplots(figsize=(8.2, 4.5))
    xs = list(range(1, orcamento + 1))
    for idx, (metodo, cor) in enumerate(cores.items()):
        reps = sorted({l["repeticao"] for l in linhas_a if l["metodo"] == metodo})
        curvas = [
            [l["melhor_ate_aqui"] for l in linhas_a if l["metodo"] == metodo and l["repeticao"] == r]
            for r in reps
        ]
        media = [statistics.mean(c[i] for c in curvas) for i in range(orcamento)]
        ax.step(xs, media, where="post", color=cor, lw=2.1, label=f"{metodo} (média de {len(reps)})")
        if len(curvas) > 1:
            for ponto in (16, orcamento):
                if ponto <= orcamento:
                    vals_p = [c[ponto - 1] for c in curvas]
                    ep = statistics.stdev(vals_p) / (len(vals_p) ** 0.5)
                    dx = (idx - 1.5) * 0.25
                    ax.errorbar(ponto + dx, media[ponto - 1], yerr=ep, fmt="o", markersize=3.8,
                                color=cor, elinewidth=1.2, capsize=2.8, alpha=0.85, zorder=4)
        ax.annotate(f"{media[-1]:.2f}", (xs[-1], media[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=8.5, color=cor, fontweight="bold")

    ax.axvline(16, color="#888888", ls=":", lw=1.2)
    ax.text(16.4, ax.get_ylim()[0] + 0.02, "orçamento do LLM (16)", fontsize=8, color="#666666")
    if ref_llm is not None:
        ax.axhline(ref_llm, color=G.COR.get("LLM", "#d62728"), ls="--", lw=1.3,
                   label=f"LLM llama3.2:3b (16 aval.: {ref_llm:.3f})")
    if ref_hc is not None:
        ax.axhline(ref_hc, color="#444444", ls="-.", lw=1.1,
                   label=f"HC maior declive c/ reinícios ({ref_hc:.3f})")

    ax.set_xlabel("avaliações (cada uma = 40 simulações de treino)")
    ax.set_ylabel("melhor f até aqui")
    ax.set_xlim(1, orcamento + 4.5)
    ax.legend(loc="lower right", fontsize=8.2)
    ax.set_title(f"Extra A: escalabilidade das meta-heurísticas até {orcamento} avaliações (barras = ±1 EP em 16 e {orcamento})", loc="left")
    G.guardar(fig, "escalabilidade_metaheuristicas.png")

    # Gráfico Extra B: sensibilidade ao raio de comunicação (regime base)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.2, 4.0), sharex=True)
    cor = G.COR.get("Original", "#f47230")
    cap_m, cap_lo, cap_hi, val_m, val_lo, val_hi = [], [], [], [], [], []
    for r in raios:
        sub = [l for l in linhas_b if l["regime"] == "base" and l["condicao"] == f"Original|{r}m"]
        m, lo, hi = media_ic95([l["taxa_captura"] for l in sub])
        cap_m.append(m * 100); cap_lo.append((m - lo) * 100); cap_hi.append((hi - m) * 100)
        m, lo, hi = media_ic95([l["valor_roubado"] for l in sub])
        val_m.append(m); val_lo.append(m - lo); val_hi.append(hi - m)
    a1.errorbar(raios, cap_m, yerr=[cap_lo, cap_hi], fmt="o-", color=cor, capsize=3, lw=2.0, label="Original (postos + interceção)")
    a2.errorbar(raios, val_m, yerr=[val_lo, val_hi], fmt="o-", color=cor, capsize=3, lw=2.0, label="Original (postos + interceção)")
    ctrl = [l for l in linhas_b if l["regime"] == "base" and l["condicao"] == "Só postos|100m"]
    if ctrl:
        mc, _, _ = media_ic95([l["taxa_captura"] for l in ctrl])
        mv, _, _ = media_ic95([l["valor_roubado"] for l in ctrl])
        a1.axhline(mc * 100, color="#666666", ls="--", lw=1.2, label=f"Só postos a 100 m ({mc*100:.0f}%)")
        a2.axhline(mv, color="#666666", ls="--", lw=1.2, label=f"Só postos a 100 m ({mv:.0f} €)")
    for ax in (a1, a2):
        ax.axvline(15, color="#888888", ls=":", lw=1.2, label="Raio por omissão (15 m)")
        ax.axvline(28, color="#257de0", ls="-.", lw=1.1, label="Menor dist. entre postos (28 m)")
        ax.set_xticks(raios)
        ax.set_xticklabels([f"{r} m" for r in raios])
        ax.set_xlabel("raio de comunicação")
    a1.set_ylim(78, 94)
    a1.set_ylabel("taxa de captura (%)")
    a1.set_title("Taxa de captura (média e IC 95%)")
    a1.legend(loc="lower right", fontsize=8.0)
    a2.set_ylabel("valor roubado (€)")
    a2.set_title("Valor roubado (média e IC 95%)")
    a2.legend(loc="lower right", fontsize=8.0)
    fig.suptitle("Extra B: sensibilidade ao raio de comunicação (100 seeds emparelhadas)",
                 x=0.01, ha="left", color=G.TEXTO, fontsize=11.5, fontweight="bold")
    G.guardar(fig, "sensibilidade_comunicacao.png")
    print("  Gráficos gerados: escalabilidade_metaheuristicas.png, sensibilidade_comunicacao.png")


def escrever_resumo(resumos_a, orcamento, linhas_b, raios):
    L = ["# Resumo das experiências complementares (Extra A e Extra B)", ""]

    # --- Extra A ---
    L.append(f"## Extra A — Escalabilidade das meta-heurísticas (16 vs. {orcamento} avaliações, 5 repetições)")
    L.append("")
    L.append("| Método | f treino @16 (média ± dp) | f treino @48 (média ± dp) | f teste @48 (média ± dp) | Melhor f teste |")
    L.append("|---|---|---|---|---|")
    metodos = list(dict.fromkeys(r["metodo"] for r in resumos_a))
    for m in metodos:
        sub = [r for r in resumos_a if r["metodo"] == m]
        t16 = [r["f_treino_16"] for r in sub]
        t48 = [r["f_treino_final"] for r in sub]
        te = [r["f_teste_final"] for r in sub]
        sd = lambda xs: statistics.stdev(xs) if len(xs) > 1 else 0.0
        L.append(
            f"| {m} | {statistics.mean(t16):.3f} ± {sd(t16):.3f} | "
            f"{statistics.mean(t48):.3f} ± {sd(t48):.3f} | "
            f"{statistics.mean(te):.3f} ± {sd(te):.3f} | {max(te):.3f} |"
        )
    L.append("")

    # --- Extra B: distâncias entre postos otimizados ---
    grafo = Grafo.carregar(MAPA)
    sim0 = Simulacao(grafo, Config(drones=list(FROTA_BASE)), seed=0)
    postos = carregar_postos(grafo.nome, FROTA_BASE) or {d.id: d.posto for d in sim0.drones}
    L.append("## Extra B — Sensibilidade ao raio de comunicação (100 seeds emparelhadas)")
    L.append("")
    L.append(f"Postos otimizados da frota base: `{postos}` (D4 = vigilante).")
    L.append("")
    dids = sorted(postos)
    L.append("| Par de drones | Nós | Distância no grafo (m) | Comunicam a 15 m? |")
    L.append("|---|---|---|---|")
    for i, a in enumerate(dids):
        for b in dids[i + 1:]:
            dist = sim0.distancia(postos[a], postos[b])
            L.append(f"| {a}–{b} | {postos[a]}–{postos[b]} | {dist:.1f} m | {'sim' if dist <= 15 else 'não'} |")
    L.append("")

    for regime, titulo in (("base", "Regime base (deteção no mesmo nó)"),):
        L.append(f"### {titulo}")
        L.append("")
        L.append("| Condição | taxa_captura | valor_roubado | custo_operacional | distancia_drones |")
        L.append("|---|---|---|---|---|")
        condicoes = [f"Original|{r}m" for r in raios] + ["Só postos|100m"]
        grupos = {}
        for c in condicoes:
            sub = sorted((l for l in linhas_b if l["regime"] == regime and l["condicao"] == c), key=lambda x: x["seed"])
            grupos[c] = sub
            cols = []
            for met in ("taxa_captura", "valor_roubado", "custo_operacional", "distancia_drones"):
                m, lo, hi = media_ic95([x[met] for x in sub])
                cols.append(f"{fmt(m, met)} [{fmt(lo, met)}; {fmt(hi, met)}]")
            L.append(f"| {c} | " + " | ".join(cols) + " |")
        L.append("")

        for a, b in (("Original|15m", "Original|50m"), ("Original|15m", "Original|100m"), ("Só postos|100m", "Original|100m")):
            for met in ("taxa_captura", "valor_roubado"):
                xa = [x[met] for x in grupos[a]]
                xb = [x[met] for x in grupos[b]]
                m, lo, hi = media_ic95([vb - va for va, vb in zip(xa, xb)])
                p = wilcoxon(xb, xa)
                sig = "diferença significativa" if p < 0.05 else "diferença não significativa"
                L.append(f"- **{met}**: {b} − {a} = {fmt(m, met)} [IC 95%: {fmt(lo, met)}; {fmt(hi, met)}], p = {p:.3g} → {sig}")
        L.append("")

    out_path = os.path.join(RES, "resumo_experiencias_extra.md")
    with open(out_path, "w", encoding="utf-8") as fch:
        fch.write("\n".join(L))
    print(f"  Resumo escrito em resultados/resumo_experiencias_extra.md")


def main():
    p = argparse.ArgumentParser(description="Experiências complementares A e B")
    p.add_argument("--orcamento", type=int, default=48)
    p.add_argument("--repeticoes", type=int, default=5)
    p.add_argument("--seeds", type=int, default=100)
    p.add_argument("--processos", type=int, default=min(4, os.cpu_count() or 2))
    args = p.parse_args()

    linhas_a, resumos_a = correr_extra_a(args.orcamento, args.repeticoes, args.processos)
    linhas_b, raios = correr_extra_b(args.seeds, args.processos)
    gerar_graficos(linhas_a, args.orcamento, linhas_b, raios)
    escrever_resumo(resumos_a, args.orcamento, linhas_b, raios)


if __name__ == "__main__":
    main()

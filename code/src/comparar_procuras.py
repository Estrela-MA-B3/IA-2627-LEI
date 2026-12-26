"""Comparação JUSTA dos métodos de procura de postos: o mesmo orçamento de avaliações.

Cada avaliação = correr 40 simulações de treino com um conjunto de postos (a função f).
Métodos, todos com o MESMO orçamento (por omissão, o número de avaliações que o LLM usou):
  - LLM (llama3.2:3b): lido de resultados/historico_otimizacao.csv (corrido com o Ollama).
    Com temperatura 0 e cache, o LLM é determinístico: uma só corrida.
  - Procura aleatória: conjuntos de postos válidos ao acaso (a referência mínima: um método
    que não seja melhor do que isto não está a acrescentar nada).
  - Hill climbing de primeira escolha: a partir dos postos iniciais, experimenta um vizinho ao
    acaso e aceita-o se for melhor (com orçamento pequeno, o de maior declive mal sai do sítio).
Os métodos aleatórios repetem-se várias vezes (seeds diferentes) para medir a variação.
No fim, o melhor conjunto de cada corrida é avaliado nas seeds de TESTE.

Correr a partir da pasta code/ (demora alguns minutos):
    python3 src/comparar_procuras.py
    python3 src/comparar_procuras.py --orcamento 30 --repeticoes 5
Saídas: resultados/comparacao_procuras.csv e resultados/graficos/comparacao_procuras.png
"""
import argparse
import csv
import json
import os
import random
import statistics

from grafo import Grafo
from simulador import Simulacao, Config
from otimizacao import (avaliar, vizinhos, chave, simulated_annealing, algoritmo_genetico,
                        SEEDS_TREINO, SEEDS_TESTE, FICHEIRO_HISTORICO)

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, "..", "resultados")
MAPA = os.path.join(AQUI, "..", "mapas", "mapa_edificio.json")


def ler_llm(nome_mapa, drones):
    """Histórico (postos, f) da procura com LLM para esta frota, pela ordem em que foi feita."""
    if not os.path.exists(FICHEIRO_HISTORICO):
        return None, None
    k = chave(nome_mapa, drones)
    with open(FICHEIRO_HISTORICO, encoding="utf-8") as f:
        linhas = [l for l in csv.DictReader(f) if l["chave"] == k and l["metodo"].startswith("LLM")]
    if not linhas:
        return None, None
    linhas.sort(key=lambda l: int(l["avaliacao"]))
    return linhas[0]["metodo"], [(json.loads(l["postos"]), float(l["f"])) for l in linhas]


def procura_aleatoria(f, nos, ids, inicio, orcamento, rng):
    historico = [(inicio, f(inicio))]                  # parte do mesmo ponto que os outros
    while len(historico) < orcamento:
        postos = dict(zip(ids, rng.sample(nos, len(ids))))
        historico.append((postos, f(postos)))
    return historico


def hill_climbing_primeira_escolha(f, grafo, inicio, orcamento, rng):
    atual, valor = dict(inicio), f(inicio)
    historico = [(atual, valor)]
    vistos = {tuple(sorted(atual.items()))}
    por_testar = list(vizinhos(grafo, atual))
    rng.shuffle(por_testar)
    while len(historico) < orcamento:
        candidato = None
        while por_testar:
            cand = por_testar.pop()
            chave_cand = tuple(sorted(cand.items()))
            if chave_cand not in vistos:
                candidato = cand
                vistos.add(chave_cand)
                break
        if candidato is None:                          # esgotou vizinhos: reinício aleatório
            for _ in range(100):
                cand = dict(zip(atual, rng.sample(sorted(grafo.nos), len(atual))))
                chave_cand = tuple(sorted(cand.items()))
                if chave_cand not in vistos:
                    candidato = cand
                    vistos.add(chave_cand)
                    break
            if candidato is None:
                break
            atual, valor = candidato, f(candidato)
            historico.append((atual, valor))
            por_testar = list(vizinhos(grafo, atual))
            rng.shuffle(por_testar)
            continue
        v = f(candidato)
        historico.append((candidato, v))
        if v > valor:
            atual, valor = candidato, v
            por_testar = list(vizinhos(grafo, atual))
            rng.shuffle(por_testar)
    return historico[:orcamento]


def main():
    p = argparse.ArgumentParser(description="Comparação justa: LLM vs. aleatória vs. HC vs. SA vs. AG")
    p.add_argument("--orcamento", type=int, default=None, help="avaliações por corrida (por omissão: as do LLM)")
    p.add_argument("--repeticoes", type=int, default=5)
    args = p.parse_args()

    drones = Config().drones
    grafo = Grafo.carregar(MAPA)
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=drones), seed=0)
    ids = [d.id for d in sim.drones]
    inicio = {d.id: d.posto for d in sim.drones}
    nome_llm, hist_llm = ler_llm(grafo.nome, drones)
    orcamento = args.orcamento or (len(hist_llm) if hist_llm else 16)
    print(f"Orçamento: {orcamento} avaliações por corrida; {args.repeticoes} repetições dos métodos aleatórios")

    cache = {}

    def f(postos):
        k = tuple(sorted(postos.items()))
        if k not in cache:
            cache[k] = avaliar(MAPA, drones, postos, SEEDS_TREINO)
        return cache[k]

    corridas = []                                      # (método, repetição, histórico)
    if hist_llm:
        corridas.append((nome_llm, 0, hist_llm[:orcamento]))
    else:
        print("  (sem histórico do LLM: corre primeiro  python3 src/otimizar_postos_llm.py)")
    for r in range(args.repeticoes):
        corridas.append(("Procura aleatória", r, procura_aleatoria(f, sorted(grafo.nos), ids, inicio,
                                                                     orcamento, random.Random(100 + r))))
        corridas.append(("Hill climbing (1.ª escolha)", r,
                         hill_climbing_primeira_escolha(f, grafo, inicio, orcamento, random.Random(200 + r))))
        corridas.append(("Simulated annealing", r,
                         simulated_annealing(f, grafo, inicio, orcamento, random.Random(300 + r))))
        corridas.append(("Algoritmo genético", r,
                         algoritmo_genetico(f, grafo, inicio, orcamento, random.Random(400 + r))))
        print(f"  repetição {r + 1}/{args.repeticoes} feita")

    linhas, finais = [], {}
    for metodo, r, hist in corridas:
        melhor = -9
        for n, (postos, valor) in enumerate(hist, start=1):
            melhor = max(melhor, valor)
            linhas.append({"metodo": metodo, "repeticao": r, "avaliacao": n, "f": round(valor, 4),
                           "melhor_ate_aqui": round(melhor, 4), "postos": json.dumps(postos, sort_keys=True)})
        postos_melhor = max(hist, key=lambda t: t[1])[0]
        f_teste = avaliar(MAPA, drones, postos_melhor, SEEDS_TESTE)
        finais.setdefault(metodo, []).append((melhor, f_teste))

    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, "comparacao_procuras.csv"), "w", newline="", encoding="utf-8") as fch:
        w = csv.DictWriter(fch, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)

    print(f"\n{'Método':<32}{'f treino (melhor)':>20}{'f teste':>12}")
    for metodo, vals in finais.items():
        tr = [a for a, _ in vals]
        te = [b for _, b in vals]
        extra = lambda xs: f" ± {statistics.stdev(xs):.3f}" if len(xs) > 1 else ""
        print(f"{metodo:<32}{statistics.mean(tr):>14.3f}{extra(tr):<8}{statistics.mean(te):>8.3f}{extra(te)}")
    grafico(linhas, orcamento)


def grafico(linhas, orcamento):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import graficos as G                               # mesmo estilo e paleta dos outros gráficos
    cores = {
        "Procura aleatória": "#257de0",
        "Hill climbing (1.ª escolha)": "#f47230",
        "Simulated annealing": "#2ca02c",
        "Algoritmo genético": "#9467bd",
    }
    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    metodos = list(dict.fromkeys(l["metodo"] for l in linhas))
    finais_rot = []
    for idx, metodo in enumerate(metodos):
        cor = G.COR["LLM"] if metodo.startswith("LLM") else cores.get(metodo, "#555555")
        reps = sorted({l["repeticao"] for l in linhas if l["metodo"] == metodo})
        curvas = [[l["melhor_ate_aqui"] for l in linhas if l["metodo"] == metodo and l["repeticao"] == r]
                  for r in reps]
        xs = list(range(1, orcamento + 1))
        media = [statistics.mean(c[i] for c in curvas) for i in range(orcamento)]
        ax.step(xs, media, where="post", color=cor, lw=2.2,
                label=metodo + (f" (média de {len(reps)})" if len(reps) > 1 else ""))
        if len(curvas) > 1:
            finais = [c[-1] for c in curvas]
            ep = statistics.stdev(finais) / (len(finais) ** 0.5)
            dx = (idx - len(metodos) / 2) * 0.08
            ax.errorbar(orcamento + dx, media[-1], yerr=ep, fmt="o", markersize=4,
                        color=cor, elinewidth=1.3, capsize=3, alpha=0.85, zorder=4)
        finais_rot.append((media[-1], cor, f"{media[-1]:.2f}"))
    # Anti-colisão vertical nos rótulos da direita
    finais_rot.sort(key=lambda t: t[0])
    posicoes = []
    for y_val, cor, txt in finais_rot:
        y_pos = y_val if not posicoes else max(y_val, posicoes[-1][0] + 0.018)
        posicoes.append((y_pos, cor, txt))
    for y_pos, cor, txt in posicoes:
        ax.annotate(txt, (orcamento, y_pos), xytext=(10, 0), textcoords="offset points",
                    va="center", fontsize=9, fontweight="bold", color=cor)
    ax.set_xlabel("avaliações (cada uma = 40 simulações de treino)")
    ax.set_ylabel("melhor f até aqui")
    ax.legend(loc="upper left", fontsize=9)
    ax.set_xlim(right=orcamento + 1.8)
    ax.set_title(f"Procura dos postos com o mesmo orçamento ({orcamento} avaliações; barras = ±1 EP no final)", loc="left")
    G.guardar(fig, "comparacao_procuras.png")


def so_grafico():
    """Refaz o gráfico a partir do CSV, sem voltar a correr as procuras."""
    with open(os.path.join(RES, "comparacao_procuras.csv"), encoding="utf-8") as fch:
        linhas = list(csv.DictReader(fch))
    for l in linhas:
        l["repeticao"], l["avaliacao"] = int(l["repeticao"]), int(l["avaliacao"])
        l["melhor_ate_aqui"] = float(l["melhor_ate_aqui"])
    grafico(linhas, max(l["avaliacao"] for l in linhas))


if __name__ == "__main__":
    import sys
    so_grafico() if "--so-grafico" in sys.argv else main()

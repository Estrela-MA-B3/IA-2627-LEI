"""Otimização OFFLINE dos postos dos drones por procura local sobre o simulador.

Problema de otimização (procura local, capítulo "Para além da procura clássica"):
  - Estado:     um posto (nó) para cada drone da frota.
  - Vizinhos:   mover o posto de UM drone para um nó adjacente, ou trocar os postos
                de dois drones.
  - Avaliação:  desempenho médio da frota em simulações com seeds de TREINO:
                    f = taxa de captura − (valor roubado / valor total)
                (entre −1 e 1; quanto maior, melhor).
  - Algoritmo:  subida de encosta (hill climbing) de maior declive, com reinícios a
                partir de vários estados iniciais. Pára num máximo local.

Os postos encontrados são depois avaliados com seeds de TESTE diferentes, para confirmar
que não são só bons para as simulações em que foram escolhidos (sobreajuste).

É planeamento prévio da missão: corre antes da simulação, com a planta (que os drones
conhecem) e o simulador. Durante a missão, os drones continuam a decidir sem central.
"""

import csv
import json
import os
import statistics

from grafo import Grafo
from simulador import Simulacao, Config

SEEDS_TREINO = range(1000, 1040)     # para escolher os postos
SEEDS_TESTE = range(1, 101)          # para os avaliar (as mesmas das experiências)

AQUI = os.path.dirname(os.path.abspath(__file__))
FICHEIRO_POSTOS = os.path.join(AQUI, "..", "resultados", "postos_otimizados.json")
FICHEIRO_HISTORICO = os.path.join(AQUI, "..", "resultados", "historico_otimizacao.csv")


def chave(nome_mapa, drones):
    """Identifica uma combinação mapa + frota (os postos dependem das duas)."""
    return f"{nome_mapa}|{','.join(drones)}"


def avaliar(mapa, drones, postos, seeds, config_extra=None):
    """Valor médio de f = captura − fração roubada, com os postos dados, nas seeds dadas."""
    from estrategias import EstrategiaIntercecao
    valores = []
    for s in seeds:
        estrategia = EstrategiaIntercecao(postos_fixos=postos)
        sim = Simulacao(Grafo.carregar(mapa), Config(drones=list(drones), **(config_extra or {})),
                        estrategia, seed=s)
        r = sim.correr()
        valores.append(r.taxa_captura - r.valor_roubado / sim.valor_total)
    return statistics.mean(valores)


def vizinhos(grafo, postos):
    """Estados vizinhos: mover um posto para um nó adjacente, ou trocar dois postos."""
    ids = sorted(postos)
    for d in ids:
        for v, _ in sorted(grafo.vizinhos(postos[d])):
            if v not in postos.values():
                novo = dict(postos)
                novo[d] = v
                yield novo
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if postos[a] != postos[b]:
                novo = dict(postos)
                novo[a], novo[b] = postos[b], postos[a]
                yield novo


def hill_climbing(mapa, drones, inicio, seeds=SEEDS_TREINO, max_iter=30, registo=print, historico=None):
    """Subida de encosta de maior declive. Devolve (postos, valor, número de avaliações).

    historico (lista, opcional): recebe (postos, f) de cada estado novo avaliado, pela ordem.
    """
    grafo = Grafo.carregar(mapa)
    cache = {}

    def f(postos):
        k = tuple(sorted(postos.items()))
        if k not in cache:
            cache[k] = avaliar(mapa, drones, postos, seeds)
            if historico is not None:
                historico.append((dict(postos), cache[k]))
        return cache[k]

    atual, valor = dict(inicio), f(inicio)
    for it in range(max_iter):
        melhor, melhor_valor = None, valor
        for viz in vizinhos(grafo, atual):
            v = f(viz)
            if v > melhor_valor + 1e-9:
                melhor, melhor_valor = viz, v
        if melhor is None:                         # máximo local: nenhum vizinho é melhor
            registo(f"    máximo local ao fim de {it} iterações")
            break
        atual, valor = melhor, melhor_valor
        registo(f"    iteração {it + 1}: f = {valor:.3f}  postos = {atual}")
    return atual, valor, len(cache)


def otimizar(mapa, drones, registo=print, historico=None):
    """Hill climbing com reinícios: parte dos postos iniciais da missão e dos postos teóricos."""
    from estrategias import EstrategiaIntercecao
    sim = Simulacao(Grafo.carregar(mapa), Config(drones=list(drones)), seed=0)
    inicios = {
        "postos iniciais (salas com bens)": {d.id: d.posto for d in sim.drones},
        "postos teóricos (cobertura de caminhos)": EstrategiaIntercecao()._calcular_postos(sim),
    }
    melhor = None
    for nome, inicio in inicios.items():
        registo(f"  reinício a partir de {nome}: {inicio}")
        postos, valor, avaliacoes = hill_climbing(mapa, drones, inicio, registo=registo, historico=historico)
        registo(f"  -> f(treino) = {valor:.3f} com {avaliacoes} estados avaliados")
        if melhor is None or valor > melhor[1]:
            melhor = (postos, valor)
    return melhor


def guardar_historico(mapa, drones, metodo, historico):
    """Acrescenta ao CSV o histórico de uma procura (substitui uma corrida anterior do mesmo método)."""
    k = chave(Grafo.carregar(mapa).nome, drones)
    linhas = []
    if os.path.exists(FICHEIRO_HISTORICO):
        with open(FICHEIRO_HISTORICO, encoding="utf-8") as f:
            linhas = [l for l in csv.DictReader(f) if not (l["chave"] == k and l["metodo"] == metodo)]
    for n, (postos, valor) in enumerate(historico, start=1):
        linhas.append({"chave": k, "metodo": metodo, "avaliacao": n, "f": round(valor, 4),
                       "postos": json.dumps(postos, sort_keys=True)})
    os.makedirs(os.path.dirname(FICHEIRO_HISTORICO), exist_ok=True)
    with open(FICHEIRO_HISTORICO, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["chave", "metodo", "avaliacao", "f", "postos"])
        w.writeheader()
        w.writerows(linhas)


def carregar_postos(nome_mapa, drones, ficheiro=FICHEIRO_POSTOS):
    """Postos guardados para este mapa e frota (ou None se ainda não existirem).

    ficheiro: postos do hill climbing (por omissão) ou do LLM (resultados/postos_llm.json)."""
    try:
        with open(ficheiro, encoding="utf-8") as f:
            info = json.load(f).get(chave(nome_mapa, drones))
        return info["postos"] if info else None
    except (OSError, ValueError, KeyError):
        return None


def guardar_postos(mapa, drones, postos, valor_treino, valor_teste):
    dados = {}
    if os.path.exists(FICHEIRO_POSTOS):
        with open(FICHEIRO_POSTOS, encoding="utf-8") as f:
            dados = json.load(f)
    dados[chave(Grafo.carregar(mapa).nome, drones)] = {"postos": postos, "f_treino": round(valor_treino, 4),
                                  "f_teste": round(valor_teste, 4)}
    os.makedirs(os.path.dirname(FICHEIRO_POSTOS), exist_ok=True)
    with open(FICHEIRO_POSTOS, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False, sort_keys=True)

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
import math
import os
import random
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


def simulated_annealing(f, grafo, inicio, orcamento, rng,
                        temp_inicial=0.25, temp_final=0.005):
    """Arrefecimento Simulado (Ficha 5) sob orçamento fixo de avaliações.

    Aceita sempre melhorias (Δf >= 0) e aceita piorias com probabilidade
    P = exp(Δf / T), enquanto T arrefece geometricamente de temp_inicial até temp_final.
    Devolve historico = [(postos, valor), ...] com até `orcamento` avaliações.
    """
    atual, valor = dict(inicio), f(inicio)
    historico = [(dict(atual), valor)]
    vistos = {tuple(sorted(atual.items()))}
    if orcamento <= 1:
        return historico
    fator = (temp_final / temp_inicial) ** (1.0 / max(1, orcamento - 1))
    temp = temp_inicial

    while len(historico) < orcamento:
        opcoes = list(vizinhos(grafo, atual))
        if not opcoes:
            break
        novos = [c for c in opcoes if tuple(sorted(c.items())) not in vistos]
        cand = rng.choice(novos if novos else opcoes)
        vistos.add(tuple(sorted(cand.items())))
        v = f(cand)
        historico.append((dict(cand), v))
        delta = v - valor
        if delta >= 0 or (temp > 1e-12 and rng.random() < math.exp(delta / temp)):
            atual, valor = cand, v
        temp *= fator
    return historico[:orcamento]


def algoritmo_genetico(f, grafo, inicio, orcamento, rng,
                       tam_pop=None, torneio_k=3,
                       taxa_cruzamento=0.8, taxa_mutacao=0.35):
    """Algoritmo Genético (Ficha 9) sob orçamento fixo de avaliações.

    - Genoma: atribuição de nós distintos aos drones (sem repetições).
    - Seleção por torneio (k indivíduos), cruzamento sem duplicados (corte + preenchimento),
      mutação (troca de postos ou passo para vizinho adjacente) e elitismo (melhor passa direto).
    Devolve historico = [(postos, valor), ...] com até `orcamento` avaliações.
    """
    ids = sorted(inicio)
    nos = sorted(grafo.nos)
    n_drones = len(ids)
    if tam_pop is None:
        tam_pop = max(4, min(8, orcamento // 3))
    tam_pop = max(2, min(tam_pop, orcamento))

    historico = []
    vistos = set()

    def avaliar_ind(postos):
        vistos.add(tuple(sorted(postos.items())))
        v = f(postos)
        historico.append((dict(postos), v))
        return v

    def aleatorio():
        return dict(zip(ids, rng.sample(nos, n_drones)))

    def selecionar(pop):
        amostra = rng.sample(pop, min(torneio_k, len(pop)))
        return max(amostra, key=lambda ind: ind[1])[0]

    def cruzar(p1, p2):
        if n_drones <= 1 or rng.random() >= taxa_cruzamento:
            return dict(p1)
        corte = rng.randint(1, n_drones - 1)
        filho = {d: p1[d] for d in ids[:corte]}
        usados = set(filho.values())
        for d in ids[corte:]:
            if p2[d] not in usados:
                filho[d] = p2[d]
                usados.add(p2[d])
            else:
                cand_p2 = [p2[x] for x in ids if p2[x] not in usados]
                livres = cand_p2 or [n for n in nos if n not in usados]
                escolhido = rng.choice(livres)
                filho[d] = escolhido
                usados.add(escolhido)
        return filho

    def mutar(postos):
        if rng.random() >= taxa_mutacao:
            return postos
        novo = dict(postos)
        if n_drones > 1 and rng.random() < 0.5:          # mutação por troca (Swap Mutation)
            a, b = rng.sample(ids, 2)
            novo[a], novo[b] = novo[b], novo[a]
        else:                                            # perturbação local no grafo
            d = rng.choice(ids)
            ocupados = set(novo.values())
            viz = [v for v, _ in grafo.vizinhos(novo[d]) if v not in ocupados]
            livres = viz or [n for n in nos if n not in ocupados]
            if livres:
                novo[d] = rng.choice(livres)
        return novo

    # 1. População inicial (inclui `inicio` para comparação justa com os outros métodos)
    pop = [(dict(inicio), avaliar_ind(inicio))]
    while len(pop) < tam_pop and len(historico) < orcamento:
        cand = aleatorio()
        for _ in range(20):
            if tuple(sorted(cand.items())) not in vistos:
                break
            cand = aleatorio()
        pop.append((cand, avaliar_ind(cand)))

    # 2. Gerações com elitismo (1 elite passa direto sem gastar avaliação)
    while len(historico) < orcamento:
        elite = max(pop, key=lambda ind: ind[1])
        nova_pop = [elite]
        while len(nova_pop) < tam_pop and len(historico) < orcamento:
            filho = None
            for _ in range(15):
                cand = mutar(cruzar(selecionar(pop), selecionar(pop)))
                if tuple(sorted(cand.items())) not in vistos:
                    filho = cand
                    break
            if filho is None:
                filho = mutar(aleatorio())
            nova_pop.append((filho, avaliar_ind(filho)))
        pop = nova_pop
    return historico[:orcamento]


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

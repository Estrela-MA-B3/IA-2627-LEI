"""Testes do grafo e comparação dos algoritmos de procura.

Correr a partir da pasta code/:   python3 src/teste_algoritmos.py
(ou a partir de code/src/:        python3 teste_algoritmos.py)

Mapa de teste (distâncias em metros):

    Ses1 --5-- C1 --4-- P1 --3-- Sv1 (500€)
               |                  |
               |                  7
               |                  |
               8                  S1
               |                  |
               |                  7
               |                  |
               C2 --6-- B1 --6-- C3 --5-- Ses2
               |                  |
               3                  4
               |                  |
               P2                 R1
               |
               3
               |
               Sv2 (1200€)

Mapa de armadilhas (para mostrar quando os algoritmos não ótimos falham):

    Ses1 — Sv1 : 20 m   (ligação direta: 1 passo, mas a mais lenta)
    Ses1 — C1  : 10 m,  C1 — Sv1 : 1 m
    Ses1 — C2  :  3 m,  C2 — Sv1 : 3 m

    Ótimo: Ses1 → C2 → Sv1 (6 m = 2 + 2 = 4 pulsos). O BFS, o Aprofundamento Iterativo e o
    Bidirecional preferem o caminho com menos passos (o direto, 20 m). A Gulosa vê
    que Sv1 está a 0 m do destino e vai direta, sem olhar para o custo da aresta.

Para juntar um algoritmo ou uma heurística nova, basta acrescentá-los a ALGORITMOS (secção 2).
"""
import math
import os

from grafo import Grafo, No, SALA, SALA_BENS, ENTRADA_SAIDA
from algorithms import (consumo_bateria,
                        depth_first_search, breadth_first_search, uniform_cost_search,
                        iterative_deepening_search, bidirectional_search,
                        greedy_search, a_star_search,
                        heuristica_nula, heuristica_linha_reta, heuristica_portas_abertas,
                        heuristica_tempo_relaxado)

AQUI = os.path.dirname(os.path.abspath(__file__))
PASTA_MAPAS = os.path.join(AQUI, "..", "mapas")   # code/src/ -> code/mapas/
MAPA = os.path.join(PASTA_MAPAS, "mapa_teste.json")
MAPA_ARMADILHAS = os.path.join(PASTA_MAPAS, "mapa_armadilhas.json")
MAPA_EDIFICIO = os.path.join(PASTA_MAPAS, "mapa_edificio.json")
MAPA_ANEIS = os.path.join(PASTA_MAPAS, "mapa_aneis.json")
VELOCIDADE = 2  # metros por pulso


def titulo(texto):
    print(f"\n{'=' * 78}\n{texto}\n{'=' * 78}")


def _mapa_pequeno(com_saida, conexo=True):
    """Mapa de 3 nós construído à mão, para testar a validação."""
    g = Grafo("pequeno")
    g.adicionar_no(No("A", ENTRADA_SAIDA if com_saida else "corredor"))
    g.adicionar_no(No("B", "corredor"))
    g.adicionar_no(No("C", "corredor"))
    g.adicionar_aresta("A", "B", 1)
    if conexo:
        g.adicionar_aresta("B", "C", 1)
    return g


# ======================================================================
# 1. TESTES DO GRAFO
# ======================================================================
def testar_grafo():
    titulo("1. GRAFO E REGRAS DA FORMULAÇÃO")
    g = Grafo.carregar(MAPA)
    print(g)

    verificacoes = [
        ("carrega 12 nós", len(g.nos) == 12),
        ("entradas/saídas ordenadas", g.nos_do_tipo(ENTRADA_SAIDA) == ["Ses1", "Ses2"]),
        ("salas com bens ordenadas", g.nos_do_tipo(SALA_BENS) == ["Sv1", "Sv2"]),
        ("conjunto A = portas e barreiras", sorted(g.portas_e_barreiras()) == ["B1", "P1", "P2"]),
        ("não dirigido (ida)", ("C1", 5) in g.vizinhos("Ses1")),
        ("não dirigido (volta)", ("Ses1", 5) in g.vizinhos("C1")),
        ("tempo = distância / velocidade", g.tempo("C1", "C2", velocidade=4) == 2),
        ("tempo em pulsos inteiros (5 m a 2 m/pulso = 3)", g.tempo("Ses1", "C1", velocidade=2) == 3),
        ("F̂: porta desconhecida é acessível", g.acessivel("P1")),
        ("F̂: porta conhecida fechada", not g.acessivel("P1", fechados_conhecidos={"P1"})),
        ("F̂: corredor nunca fecha", g.acessivel("C1", fechados_conhecidos={"C1"})),
    ]

    g_aneis = Grafo.carregar(MAPA_ANEIS)
    arestas_aneis = sum(len(v) for v in g_aneis.adj.values()) // 2
    verificacoes += [
        ("mapa alternativo: três saídas e três salas com bens",
         len(g_aneis.nos_do_tipo(ENTRADA_SAIDA)) == 3
         and len(g_aneis.nos_do_tipo(SALA_BENS)) == 3),
        ("mapa alternativo: malha com ciclos e caminhos alternativos",
         arestas_aneis - len(g_aneis.nos) + 1 >= 5),
    ]

    g.definir_aberto("P1", False)
    verificacoes += [
        ("F real: P1 fechada", not g.acessivel_real("P1")),
        ("F̂: o agente ainda não sabe", g.acessivel("P1")),
    ]
    g.definir_aberto("P1", True)

    valor = g.recolher_bens("Sv1")
    verificacoes += [
        ("recolher bens devolve o valor", valor == 500),
        ("sala sem bens passa a SALA", g.nos["Sv1"].tipo == SALA and g.nos_do_tipo(SALA_BENS) == ["Sv2"]),
    ]

    erros_esperados = [
        ("deteta nó repetido", lambda: g.adicionar_no(No("C1", "corredor"))),
        ("deteta tipo inválido", lambda: g.adicionar_no(No("X1", "cozinha"))),
        ("deteta nó inexistente", lambda: g.adicionar_aresta("C1", "NAO_EXISTE", 3)),
        ("deteta distância negativa", lambda: g.adicionar_aresta("C1", "C3", -2)),
        ("deteta lacete (nó ligado a si próprio)", lambda: g.adicionar_aresta("C1", "C1", 3)),
        ("deteta aresta repetida", lambda: g.adicionar_aresta("C1", "C2", 9)),
        ("deteta mapa sem entrada/saída", lambda: _mapa_pequeno(com_saida=False).validar()),
        ("deteta mapa não conexo", lambda: _mapa_pequeno(com_saida=True, conexo=False).validar()),
    ]
    for nome, acao in erros_esperados:
        try:
            acao()
            verificacoes.append((nome, False))
        except ValueError:
            verificacoes.append((nome, True))

    # Regras de bateria da formulação
    g = Grafo.carregar(MAPA)
    verificacoes += [
        ("consumo: 1% por pulso (5 pulsos -> 5%)", consumo_bateria(5) == 5),
        ("consumo com outra taxa: 6 pulsos a 1%/5 -> 2%", consumo_bateria(6, pulsos_por_porcento=5) == 2),
        ("drone lento gasta mais na mesma aresta (10% vs 3%)",
         uniform_cost_search(g, "Ses1", "C1", 0.5, bateria=10)[0] is None
         and uniform_cost_search(g, "Ses1", "C1", 2, bateria=10)[0] is not None),
        ("B > consumo: não pode chegar com 0% (morre)",
         uniform_cost_search(g, "Ses1", "C1", 2, bateria=3)[0] is None),
    ]

    for nome, ok in verificacoes:
        print(f"  [{'OK' if ok else 'FALHOU'}] {nome}")
    falhas = [n for n, ok in verificacoes if not ok]
    assert not falhas, f"Testes do grafo falharam: {falhas}"


# ======================================================================
# 2. ALGORITMOS A COMPARAR
#    Todos devolvem (caminho, custo, nós_expandidos). Para juntar um novo,
#    basta acrescentá-lo a ALGORITMOS.
# ======================================================================
def nao_informado(algoritmo):
    """Adapta um algoritmo não informado à interface comum do teste."""
    def correr(g, inicio, destino, fechados, bateria):
        return algoritmo(g, inicio, destino, VELOCIDADE, fechados=fechados, bateria=bateria)
    return correr


def informado(algoritmo, fabrica_heuristica):
    """Adapta um algoritmo informado: cria a heurística para o destino de cada cenário.

    Os nós expandidos incluem o trabalho de PRÉ-CÁLCULO da heurística (o Dijkstra da
    heurística das portas abertas), para a comparação com o Custo Uniforme ser justa.
    """
    def correr(g, inicio, destino, fechados, bateria):
        h = fabrica_heuristica(g, destino)
        caminho, custo, expandidos = algoritmo(g, inicio, destino, VELOCIDADE, h,
                                               fechados=fechados, bateria=bateria)
        return caminho, custo, expandidos + getattr(h, "precalculo_expandidos", 0)
    return correr


def h_nula(g, destino):
    return heuristica_nula


def h_linha_reta(g, destino):
    return heuristica_linha_reta(g, destino, VELOCIDADE)


def h_portas_abertas(g, destino):
    return heuristica_portas_abertas(g, destino, VELOCIDADE)


def h_tempo_relaxado(g, destino):
    return heuristica_tempo_relaxado(g, destino, VELOCIDADE)


# nome -> (tipo, função, garante o caminho mais rápido?)
ALGORITMOS = {
    "DFS":                   ("não informada", nao_informado(depth_first_search), False),
    "BFS":                   ("não informada", nao_informado(breadth_first_search), False),
    "Custo Uniforme":        ("não informada", nao_informado(uniform_cost_search), True),
    "Aprofund. Iterativo":   ("não informada", nao_informado(iterative_deepening_search), False),
    "Bidirecional":          ("não informada", nao_informado(bidirectional_search), False),
    "Gulosa (portas ab.)":   ("informada", informado(greedy_search, h_portas_abertas), False),
    "A* (h=0)":              ("informada", informado(a_star_search, h_nula), True),
    "A* (linha reta)":       ("informada", informado(a_star_search, h_linha_reta), True),
    "A* (portas abertas)":   ("informada", informado(a_star_search, h_portas_abertas), True),
    "A* (tempo relaxado)":   ("informada", informado(a_star_search, h_tempo_relaxado), True),
}


# ======================================================================
# 3. CENÁRIOS
#    custo_otimo = tempo do melhor caminho (calculado à mão); None = sem solução
# ======================================================================
CENARIOS = [
    # Tempos em pulsos inteiros: cada aresta custa ⌈distância / velocidade⌉ (velocidade 2 m/pulso).
    dict(nome="Tudo aberto",               inicio="Ses1", destino="Sv2",
         fechados=set(),          bateria=None, custo_otimo=11),
    dict(nome="Porta P1 fechada",          inicio="Ses1", destino="Sv1",
         fechados={"P1"},         bateria=None, custo_otimo=21),
    dict(nome="P1 e B1 fechadas",          inicio="Ses1", destino="Sv1",
         fechados={"P1", "B1"},   bateria=None, custo_otimo=None),
    # O desvio demora 21 pulsos e gasta 21% (1% por pulso): com 21% chegaria com 0% e morria.
    dict(nome="P1 fechada, bateria 21%",   inicio="Ses1", destino="Sv1",
         fechados={"P1"},         bateria=21,   custo_otimo=None),
    dict(nome="P1 fechada, bateria 22%",   inicio="Ses1", destino="Sv1",
         fechados={"P1"},         bateria=22,   custo_otimo=21),
    dict(nome="Destino é porta fechada",   inicio="Ses1", destino="P1",
         fechados={"P1"},         bateria=None, custo_otimo=None),
    dict(nome="Entrada a entrada",         inicio="Ses1", destino="Ses2",
         fechados=set(),          bateria=None, custo_otimo=16),
    dict(nome="Armadilhas (outro mapa)",   inicio="Ses1", destino="Sv1", mapa=MAPA_ARMADILHAS,
         fechados=set(),          bateria=None, custo_otimo=4),
    dict(nome="Malha em anéis (outro mapa)", inicio="Ses1", destino="Sv1", mapa=MAPA_ANEIS,
         fechados=set(),          bateria=None, custo_otimo=15),
    # Mapa do edifício (30 nós, com coordenadas): aqui a heurística em linha reta funciona
    dict(nome="Edifício: de ponta a ponta", inicio="Ses1", destino="Sv4", mapa=MAPA_EDIFICIO,
         fechados=set(),          bateria=None, custo_otimo=41),
    dict(nome="Edifício: barreira B1 fechada", inicio="Ses1", destino="Sv4", mapa=MAPA_EDIFICIO,
         fechados={"B1"},         bateria=None, custo_otimo=42),
    dict(nome="Edifício: P1 e B1 fechadas", inicio="Ses3", destino="Sv1", mapa=MAPA_EDIFICIO,
         fechados={"P1", "B1"},   bateria=None, custo_otimo=33),
]


def formatar(valor):
    return "—" if valor is None else f"{valor:g}"


def comparar_algoritmos():
    titulo("2. COMPARAÇÃO DOS ALGORITMOS  (velocidade = %g m/pulso)" % VELOCIDADE)
    resumo = {nome: {"expandidos": 0, "otimos": 0, "com_solucao": 0, "nao_suporta": 0}
              for nome in ALGORITMOS}
    falhas = []

    for c in CENARIOS:
        fechados_txt = ", ".join(sorted(c["fechados"])) or "nenhum"
        bateria_txt = "ignorada" if c["bateria"] is None else f"{c['bateria']}%"
        mapa = c.get("mapa", MAPA)
        print(f"\n▶ {c['nome']}: {c['inicio']} → {c['destino']}  "
              f"(fechados: {fechados_txt}; bateria: {bateria_txt}; ótimo: {formatar(c['custo_otimo'])})")
        print(f"  {'Algoritmo':<22}{'Pulsos':>7}{'Expand.':>9}{'Ótimo?':>8}   Caminho")
        print(f"  {'-' * 22}{'-' * 7}{'-' * 9}{'-' * 8}   {'-' * 30}")

        for nome, (_, funcao, garante_otimo) in ALGORITMOS.items():
            g = Grafo.carregar(mapa)   # grafo novo em cada corrida (nada partilhado)
            try:
                caminho, custo, expandidos = funcao(g, c["inicio"], c["destino"], c["fechados"], c["bateria"])
            except (NotImplementedError, ValueError) as e:
                motivo = "não suporta bateria" if isinstance(e, NotImplementedError) else "mapa sem coordenadas"
                print(f"  {nome:<22}{'—':>7}{'—':>9}{'n/a':>8}   {motivo}")
                resumo[nome]["nao_suporta"] += 1
                continue

            otimo = (custo is None and c["custo_otimo"] is None) or \
                    (custo is not None and c["custo_otimo"] is not None
                     and math.isclose(custo, c["custo_otimo"]))
            resumo[nome]["expandidos"] += expandidos
            if c["custo_otimo"] is not None:      # só conta cenários onde há caminho
                resumo[nome]["com_solucao"] += 1
                resumo[nome]["otimos"] += otimo

            caminho_txt = " → ".join(caminho) if caminho else "sem caminho"
            if c["custo_otimo"] is None:       # sem solução: o que interessa é dizer "não há caminho"
                marca = "certo" if otimo else "ERRADO"
            else:
                marca = "sim" if otimo else "NÃO"
            print(f"  {nome:<22}{formatar(custo):>7}{expandidos:>9}{marca:>8}   {caminho_txt}")

            # Verificações: quem garante o ótimo tem de o encontrar;
            # todos têm de concordar sobre haver ou não solução.
            if garante_otimo and not otimo:
                falhas.append(f"{nome} não encontrou o ótimo em '{c['nome']}'")
            if (caminho is None) != (c["custo_otimo"] is None):
                falhas.append(f"{nome} errou a existência de solução em '{c['nome']}'")

    titulo("3. RESUMO")
    print("  Ótimos = cenários COM solução em que encontrou o caminho mais rápido.")
    print("  Expandidos dos A* incluem o pré-cálculo da heurística (o Dijkstra das portas abertas).")
    print(f"  {'Algoritmo':<22}{'Tipo':<16}{'Expandidos (total)':>20}{'Ótimos':>10}   Garante o ótimo?")
    print(f"  {'-' * 22}{'-' * 16}{'-' * 20}{'-' * 10}   {'-' * 16}")
    for nome, (tipo, _, garante) in ALGORITMOS.items():
        r = resumo[nome]
        nota = f" ({r['nao_suporta']} n/a)" if r["nao_suporta"] else ""
        print(f"  {nome:<22}{tipo:<16}{r['expandidos']:>20}{r['otimos']:>6}/{r['com_solucao']}"
              f"   {'sim' if garante else 'não'}{nota}")

    assert not falhas, "\n".join(falhas)


# ======================================================================
# 4. SIMULADOR: propriedades que têm de se verificar sempre
# ======================================================================
def testar_simulador():
    from simulador import Simulacao, Config
    titulo("4. SIMULADOR")
    verificacoes = []

    def correr(seed, **kw):
        sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(**kw), seed=seed)
        violacoes = 0
        while not sim.terminou():
            sim.passo()
            violacoes += not sim._existe_rota_de_fuga()
        return sim, sim.resultado(), violacoes

    # Reprodutibilidade: a mesma semente dá exatamente a mesma simulação
    a, ra, _ = correr(5)
    b, rb, _ = correr(5)
    verificacoes.append(("a mesma semente dá a mesma simulação", ra == rb and a.eventos == b.eventos))

    # Garantia de rota de fuga, bateria nunca negativa e NENHUMA morte em missões longas
    violacoes_total, mortes, bateria_negativa = 0, 0, False
    longa = dict(max_pulsos=400, intrusos=[(t, "ganancioso", "normal") for t in range(0, 400, 50)])
    for seed in range(15):
        sim, r, violacoes = correr(seed, **longa)
        violacoes_total += violacoes
        mortes += r.drones_mortos
        bateria_negativa |= any(d.bateria < 0 for d in sim.drones)
    # Casos difíceis encontrados na avaliação: portas a mudar muito, só caçadores, mapa pequeno
    dificil = dict(max_pulsos=600, prob_mudar_porta=0.3, prob_mudar_barreira=0.1, prob_estacao_indisponivel=0.03,
                   intrusos=[(t, "ganancioso", "rapido") for t in range(0, 600, 25)], drones=["cacador"] * 4)
    for mapa, seed in ((MAPA, 52), (MAPA_EDIFICIO, 30), (MAPA, 1003), (MAPA_EDIFICIO, 1010)):
        sim = Simulacao(Grafo.carregar(mapa), Config(**dificil), seed=seed)
        mortes += sim.correr().drones_mortos
        bateria_negativa |= any(d.bateria < 0 for d in sim.drones)
    verificacoes += [
        ("há sempre caminho até uma saída (15 missões de 400 pulsos)", violacoes_total == 0),
        ("a bateria nunca fica negativa", not bateria_negativa),
        ("os drones gerem a recarga: 0 mortes (15 missões longas + 4 muito difíceis)", mortes == 0),
    ]

    verificacoes += testar_correcoes()

    for nome, ok in verificacoes:
        print(f"  [{'OK' if ok else 'FALHOU'}] {nome}")
    falhas = [n for n, ok in verificacoes if not ok]
    assert not falhas, f"Testes do simulador falharam: {falhas}"


def testar_correcoes():
    """Uma verificação para cada problema grave apontado na avaliação (P1 a P4)."""
    from simulador import Simulacao, Config
    from agentes import Drone, Intruso, TIPOS_DRONE, PERFIS_INTRUSO
    v = []

    # P1: atravessar uma aresta gasta bateria em cada pulso; se a porta fechar pelo
    # caminho, voltar para trás gasta outra vez o mesmo tempo e a mesma bateria.
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=[], intrusos=[]), seed=0)
    d = Drone(id="D9", no="C1", velocidade=2.0, tipo=TIPOS_DRONE["misto"], plano=["P1"])
    sim.drones.append(d)
    ida = sim.g.tempo("C1", "P1", 2.0)                    # 4 m a 2 m/pulso = 2 pulsos
    sim._avancar(d)                                       # 1.º pulso a caminho de P1
    bateria_meio = d.bateria
    sim.g.definir_aberto("P1", False)                     # a porta fecha enquanto ele vai
    pulsos = 1
    while d.em_transito():
        sim._avancar(d)
        pulsos += 1
    v += [
        ("P1: gasta bateria a meio da aresta (não só à chegada)", bateria_meio == 99),
        ("P1: porta fechada pelo caminho: volta à origem e fica a saber (F̂)",
         d.no == "C1" and "P1" in d.fechados_conhecidos(sim.pulso, 20) and d.regresso_de is None),
        ("P1: ida e volta demoram e gastam o dobro", pulsos == 2 * ida and d.bateria == 100 - 2 * ida),
    ]

    # P2: com a bateria, a procura não multiplica estados (poda por dominância)
    g = Grafo.carregar(MAPA)
    _, _, sem_bateria = uniform_cost_search(g, "Ses1", "Sv1", 2, fechados={"P1", "B1"})
    _, _, com_bateria = uniform_cost_search(g, "Ses1", "Sv1", 2, fechados={"P1", "B1"}, bateria=100)
    v.append(("P2: sem caminho, a bateria não aumenta os nós expandidos "
              f"({sem_bateria} vs {com_bateria})", com_bateria == sem_bateria))

    # P3: o drone só sabe o estado de uma estação se a viu ou se lho comunicaram
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=["misto", "misto"], intrusos=[]), seed=0)
    d1, d2 = sim.drones
    sim.g.nos["R1"].operacional = False
    acha_antes = sim._acha_operacional(d1, "R1")
    d1.no = "R1"
    sim._observar_estacao(d1)
    d2.no = "C3"                                          # a 4 m de R1: dentro do raio
    sim._comunicar()
    v += [
        ("P3: estação avariada longe: o drone não sabe (acha que funciona)", acha_antes),
        ("P3: depois de a ver, sabe que está avariada", not sim._acha_operacional(d1, "R1")),
        ("P3: e passa a informação a outro drone dentro do raio", not sim._acha_operacional(d2, "R1")),
    ]

    # P4: roubar uma sala não muda a patrulha dos drones nem o que os outros intrusos sabem
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=["cacador"], intrusos=[]), seed=0)
    antes = list(sim.salas_bens)
    i1 = Intruso(id="I8", no="Ses1", velocidade=2.0, perfil=PERFIS_INTRUSO["ganancioso"])
    i2 = Intruso(id="I9", no="Ses1", velocidade=2.0, perfil=PERFIS_INTRUSO["ganancioso"])
    sim._descobrir(i2, "P2")                              # i2 vê Sv2 (vizinha de P2) com bens
    sim._descobrir(i1, "Sv2")
    sim.g.recolher_bens("Sv2")                            # i1 rouba Sv2; i2 não está lá
    v += [
        ("P4: a lista de salas da patrulha não muda quando uma sala é roubada", sim.salas_bens == antes),
        ("P4: outro intruso não sabe do roubo que não viu", i2.valores_vistos.get("Sv2", 0) > 0),
    ]
    sim._descobrir(i2, "Sv2")
    v.append(("P4: ...até lá chegar e ver a sala vazia", i2.valores_vistos["Sv2"] == 0))

    # --- Segunda avaliação (C1, C3, C4, C5) ---
    # C1: sem nenhuma estação alcançável (portas que sabe fechadas), com pouca bateria,
    # o drone entra em modo de recarga e POUSA (não fica a vigiar e a gastar até morrer).
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=["misto"], intrusos=[]), seed=0)
    d = sim.drones[0]
    d.no, d.bateria = "Sv2", 20                           # de Sv2, R1 só se alcança por P1 ou por B1
    for porta in ("P1", "B1"):
        d.observar_porta(porta, False, 0)                 # sabe P1 e B1 fechadas: R1 fica "isolada"
    sim._agir_drone(d, d.no)
    bateria_antes = d.bateria
    for _ in range(10):
        sim._agir_drone(d, d.no)
    v.append(("C1: sem estação alcançável e bateria baixa: entra em recarga e pousa sem gastar",
              d.a_recarregar and d.bateria == bateria_antes and d.acao.startswith("pousado")))

    # C3: um drone não captura dois intrusos no mesmo pulso
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=["misto"], intrusos=[]), seed=0)
    d = sim.drones[0]
    for k in (1, 2):
        sim.intrusos.append(Intruso(id=f"I{k}", no=d.no, velocidade=2.0, perfil=PERFIS_INTRUSO["ganancioso"]))
    sim._detetar_e_capturar()
    d.ocupado = 0                                         # como no passo 7, a ocupação acaba neste pulso
    sim._detetar_e_capturar()
    v.append(("C3: no máximo uma captura por drone em cada pulso",
              sum(i.estado == "capturado" for i in sim.intrusos) == 1))

    # C4: uma observação "fechada" mais antiga, vinda por comunicação, não apaga uma "aberta" mais recente
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=["misto", "misto"], intrusos=[]), seed=0)
    a, b = sim.drones
    a.no = b.no = "C1"
    b.observar_porta("P1", False, 5)                      # b viu P1 fechada no pulso 5
    a.observar_porta("P1", True, 10)                      # a viu P1 aberta no pulso 10
    sim.pulso = 10
    sim._comunicar()
    v.append(("C4: a comunicação fica com a observação mais recente (P1 aberta para os dois)",
              "P1" not in a.fechados_conhecidos(10, 20) and "P1" not in b.fechados_conhecidos(10, 20)))

    # C5: o drone chega ao último sítio onde viu um intruso, não o vê: deixa de o perseguir ali
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=["cacador"], intrusos=[]), seed=0)
    d = sim.drones[0]
    d.intrusos_vistos["I9"] = (d.no, 0)
    sim.pulso = 3
    sim._detetar_e_capturar()
    v.append(("C5: chega ao sítio, não vê o intruso: fica a saber que ele já não está lá",
              d.intrusos_vistos["I9"] == (None, 3)
              and sim.estrategia._intruso_mais_proximo(sim, d) is None))

    # --- Auditoria (F1–F3, F5) ---
    # F1: se outro intruso rouba a sala onde I2 já está, I2 atualiza o valor visto e não fica preso
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=[], intrusos=[]), seed=0)
    i1 = Intruso(id="I1", no="Sv2", velocidade=2.0, perfil=PERFIS_INTRUSO["ganancioso"])
    i2 = Intruso(id="I2", no="Sv2", velocidade=2.0, perfil=PERFIS_INTRUSO["cauteloso"])
    sim._descobrir(i1, "Sv2")
    sim._descobrir(i2, "Sv2")
    sim.intrusos = [i1, i2]
    sim._agir_intruso(i1)
    sim._agir_intruso(i2)
    v.append(("F1: segundo intruso na mesma sala não fica preso quando a sala é roubada",
              i2.valores_vistos["Sv2"] == 0 and (i2.em_transito() or i2.destino != "Sv2")))

    # A animação identifica a corrida e mostra as alterações das portas no registo de eventos.
    from visual import Visualizador
    sim = Simulacao(Grafo.carregar(MAPA), Config(drones=[], intrusos=[],
                                                 prob_mudar_porta=1, prob_mudar_barreira=1), seed=17)
    sim._atualizar_ambiente()
    frame = Visualizador(sim, cores=False).frame()
    v.append(("animação: mostra mapa, estratégia, seed e mudanças na topologia",
              "mapa_teste" in frame and "seed 17" in frame
              and any(tipo == "topologia" for _, tipo, _ in sim.eventos)))

    # Cauteloso reage antes de partilhar o nó com o drone e usa a resposta Minimax para fugir.
    sim = Simulacao(Grafo.carregar(MAPA_ANEIS), Config(drones=["cacador"], intrusos=[]), seed=0)
    d = sim.drones[0]
    d.no = "C4"
    i = Intruso(id="I10", no="P1", velocidade=2.0, perfil=PERFIS_INTRUSO["cauteloso"])
    sim._descobrir(i, "P1")
    sim._agir_intruso(i)
    v.append(("evasão: intruso cauteloso foge de drone próximo por um movimento não ocupado pelo drone",
              i.a_fugir and i.em_transito() and i.transito[0] != d.no))

    # F2: destino fechado devolve 0 expandidos e o drone não entra em loop de replaneamento
    g_ed = Grafo.carregar(MAPA_EDIFICIO)
    _, _, exp_fechado = a_star_search(g_ed, "C7", "B2", 2.0, heuristica_portas_abertas(g_ed, "B2", 2.0),
                                      fechados={"B2"})
    sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(drones=["misto"], intrusos=[]), seed=0)
    d = sim.drones[0]
    d.no = "C7"
    d.observar_porta("B2", False, 0)
    for _ in range(5):
        sim._agir_drone(d, "B2")
    v.append(("F2: destino fechado não expande nós nem repete A* em todos os pulsos",
              exp_fechado == 0 and d.replaneamentos == 1 and d.nos_expandidos == 0))

    # F3: comunicação síncrona e simétrica (1 salto por pulso, independente da ordem dos IDs)
    sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(drones=["misto", "misto", "misto"], intrusos=[]), seed=0)
    d1, d2, d3 = sim.drones
    d1.no, d2.no, d3.no = "C1", "C2", "C3"
    d1.observar_porta("P1", False, 1)
    d3.observar_porta("P3", False, 1)
    sim.pulso = 1
    sim._comunicar()
    salto1_ok = ("P1" in d2.fechados_conhecidos(1, 20) and "P1" not in d3.fechados_conhecidos(1, 20)
                 and "P3" in d2.fechados_conhecidos(1, 20) and "P3" not in d1.fechados_conhecidos(1, 20))
    sim.pulso = 2
    sim._comunicar()
    salto2_ok = ("P1" in d3.fechados_conhecidos(2, 20) and "P3" in d1.fechados_conhecidos(2, 20))
    v.append(("F3: comunicação síncrona e simétrica (1 salto por pulso em ambos os sentidos)",
              salto1_ok and salto2_ok))

    # F4: heurística tempo_relaxado domina portas_abertas (h_tempo >= h_dist em todos os nós)
    h_dist = heuristica_portas_abertas(g_ed, "Sv4", 3.0)
    h_tempo = heuristica_tempo_relaxado(g_ed, "Sv4", 3.0)
    domina = all(h_tempo(n) >= h_dist(n) - 1e-9 for n in g_ed.nos)
    estrita = any(h_tempo(n) > h_dist(n) + 1e-9 for n in g_ed.nos)
    _, c_d, e_d = a_star_search(g_ed, "Ses1", "Sv4", 3.0, h_dist, fechados={"B1"})
    _, c_t, e_t = a_star_search(g_ed, "Ses1", "Sv4", 3.0, h_tempo, fechados={"B1"})
    v.append(("F4: heurística tempo_relaxado domina portas_abertas e mantém otimalidade",
              domina and estrita and c_t == c_d and e_t <= e_d))

    # F5: hill climbing (1.ª escolha) não desperdiça orçamento a repetir estados
    from comparar_procuras import hill_climbing_primeira_escolha
    import random as _rnd
    hist_hc = hill_climbing_primeira_escolha(lambda p: 0.1, g_ed, {"D1": "Sv1", "D2": "Sv2"}, 15, _rnd.Random(0))
    estados_unicos = {tuple(sorted(p.items())) for p, _ in hist_hc}
    v.append(("F5: hill climbing (1.ª escolha) não repete estados dentro do orçamento",
              len(hist_hc) == 15 and len(estados_unicos) == 15))
    return v


# ======================================================================
# 5. ESTRATÉGIA ORIGINAL (postos otimizados + interceção)
# ======================================================================
def testar_estrategia():
    import statistics
    from simulador import Simulacao, Config
    from estrategias import EstrategiaIntercecao, EstrategiaPerseguicaoDireta
    titulo("5. ESTRATÉGIA ORIGINAL")
    v = []

    # Postos: otimizados quando existem para o mapa e a frota; teóricos quando não existem
    sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(), EstrategiaIntercecao(), seed=1)
    sim.passo()
    v.append(("usa os postos otimizados guardados (mapa do edifício, frota por omissão)",
              sim.estrategia.origem_postos == "otimizados"))
    sim = Simulacao(Grafo.carregar(MAPA), Config(), EstrategiaIntercecao(), seed=1)
    sim.passo()
    v.append(("sem postos otimizados para o mapa, usa os teóricos (um por drone, sem repetir)",
              sim.estrategia.origem_postos == "teóricos"
              and len(set(sim.estrategia.postos.values())) == len(sim.drones)))

    # Sem informação sobre intrusos, cada drone vai para o seu posto
    sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(intrusos=[]), EstrategiaIntercecao(), seed=1)
    destinos = sim.estrategia.atribuir(sim)
    v.append(("sem informação, cada drone vai para o seu posto", destinos == sim.estrategia.postos))

    # Interceção: com um avistamento, o drone vai para um nó do caminho do intruso, não para onde ele estava
    sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(drones=["misto", "misto"], intrusos=[]),
                    EstrategiaIntercecao(), seed=1)
    d1, d2 = sim.drones
    for d in (d1, d2):                                     # os dois sabem o mesmo
        d.intrusos_vistos["I1"] = ("C6", 0)
    plano1 = sim.estrategia._plano_coletivo(sim, d1)
    plano2 = sim.estrategia._plano_coletivo(sim, d2)
    v += [
        ("interceção: com a mesma informação, os dois drones calculam o MESMO plano (sem central)",
         plano1 == plano2 and len(plano1) >= 1),
        ("interceção: drones diferentes não ficam com a mesma tarefa", len(set(plano1)) == len(plano1)),
    ]
    # Um drone que não sabe do intruso não age por causa dele (não há conhecimento global)
    d2.intrusos_vistos.clear()
    v.append(("só usa o que o próprio drone sabe (sem avistamento, sem tarefa)",
              d2.id not in sim.estrategia._plano_coletivo(sim, d2)))

    # Desempenho: melhor do que a referência nas seeds de teste, e sem mortes
    def media(fabrica, seeds):
        rs = [Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(), fabrica(), seed=s).correr() for s in seeds]
        return statistics.mean(r.taxa_captura for r in rs), sum(r.drones_mortos for r in rs)
    seeds = range(1, 41)
    ref, _ = media(EstrategiaPerseguicaoDireta, seeds)
    nova, mortes = media(EstrategiaIntercecao, seeds)
    v += [
        (f"captura melhor do que a referência em 40 seeds de teste ({nova:.0%} vs {ref:.0%})", nova > ref),
        ("a estratégia original não perde drones", mortes == 0),
    ]

    from estrategias import ESTRATEGIAS
    from simulador import Simulacao, Config
    est_ctrl = ESTRATEGIAS["postos_iniciais"]()
    sim_ctrl = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(), est_ctrl, seed=0)
    dest_ctrl = est_ctrl.atribuir(sim_ctrl)
    v.append(("ablação controlo (postos_iniciais): nome certo e mantém todos nos postos iniciais",
        est_ctrl.nome == "Postos iniciais (sem patrulha)"
        and all(dest_ctrl[d.id] == d.posto for d in sim_ctrl.drones)))

    for nome, ok in v:
        print(f"  [{'OK' if ok else 'FALHOU'}] {nome}")
    falhas = [n for n, ok in v if not ok]
    assert not falhas, f"Testes da estratégia falharam: {falhas}"


# ======================================================================
# 6. LLM (sem precisar do Ollama: usa um LLM falso e a cache)
# ======================================================================
def testar_llm():
    import json
    from llm import LLMFalso, ClienteOllama, validar_postos, prompt_postos
    from otimizar_postos_llm import procura_llm
    from simulador import Simulacao, Config
    titulo("6. LLM")
    v = []
    g = Grafo.carregar(MAPA_EDIFICIO)
    ids = ["D1", "D2"]
    v += [
        ("valida: aceita postos corretos", validar_postos({"D1": "C1", "D2": "Sv4"}, g, ids)[0] is not None),
        ("valida: rejeita nó que não existe", validar_postos({"D1": "XPTO", "D2": "Sv4"}, g, ids)[0] is None),
        ("valida: rejeita dois drones no mesmo nó", validar_postos({"D1": "C1", "D2": "C1"}, g, ids)[0] is None),
        ("valida: rejeita drones em falta", validar_postos({"D1": "C1"}, g, ids)[0] is None),
        ("valida: rejeita resposta que não é JSON", validar_postos(None, g, ids)[0] is None),
        ("valida: aceita JSON embrulhado {\"postos\": {...}}",
         validar_postos({"postos": {"D1": "C1", "D2": "Sv4"}}, g, ids)[0] == {"D1": "C1", "D2": "Sv4"}),
    ]

    # O prompt só leva informação da planta e dos resultados do simulador (nada do estado real)
    sim = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(drones=["misto", "vigilante"]), seed=0)
    prompt = prompt_postos(g, sim.drones, [({"D1": "Sv1", "D2": "Sv2"}, 0.25)])
    v.append(("o prompt descreve o mapa, a frota (quem captura) e o histórico avaliado",
              "Sv4: sala com bens (1500 €)" in prompt and "NÃO captura" in prompt and "f = 0.250" in prompt))

    # Procura com um LLM que responde sempre mal: não rebenta, usa o recurso aleatório e conta-o
    falso = LLMFalso(lambda p: "não sei")
    postos, f, hist, stats = procura_llm(falso, MAPA_EDIFICIO, ["misto", "vigilante"], iteracoes=2,
                                         seeds=range(1000, 1003), registo=lambda *_: None)
    v.append(("LLM com respostas inválidas: a procura continua (recurso aleatório) e conta as falhas",
              stats["invalidas"] == 4 and stats["recurso_aleatorio"] == 2 and len(hist) == 3))

    # Cache: a mesma pergunta não volta a chamar o modelo (reprodutível sem o Ollama)
    cliente = ClienteOllama(cache=None, url="http://localhost:1")      # porta errada: não pode ligar
    cliente.cache[cliente._chave("pergunta", True)] = json.dumps({"D1": "C1"})
    v.append(("cache: resposta guardada é devolvida sem chamar o modelo",
              cliente.pedir_json("pergunta") == {"D1": "C1"} and cliente.chamadas == 0))

    for nome, ok in v:
        print(f"  [{'OK' if ok else 'FALHOU'}] {nome}")
    falhas = [n for n, ok in v if not ok]
    assert not falhas, f"Testes do LLM falharam: {falhas}"


def testar_minimax():
    from algorithms import (minimax_alpha_beta, minimax_alpha_beta_tt,
                            expectiminimax_dinamico)
    titulo("7. PROCURA COMPETITIVA (MINIMAX, ALFA-BETA E EXPECTIMINIMAX)")
    g = Grafo.carregar(MAPA_EDIFICIO)
    saidas = g.nos_do_tipo(ENTRADA_SAIDA)
    v = []

    # Equivalência de valor entre Minimax puro e Alfa-Beta + medição dos cortes
    pares = [("C4", "C6"), ("C2", "Sv3"), ("B1", "C7"), ("Sv1", "C3")]
    mesmo_valor, total_mm, total_ab, total_cortes = True, 0, 0, 0
    for pd, pi in pares:
        _, v_mm, n_mm, _ = minimax_alpha_beta(g, pd, pi, saidas, profundidade=4, usar_poda=False)
        _, v_ab, n_ab, c_ab = minimax_alpha_beta(g, pd, pi, saidas, profundidade=4, usar_poda=True)
        mesmo_valor &= math.isclose(v_mm, v_ab)
        total_mm += n_mm
        total_ab += n_ab
        total_cortes += c_ab
    reducao = 1.0 - total_ab / total_mm
    v += [
        ("Minimax e Alfa-Beta devolvem exatamente o mesmo valor (4 cenários, prof=4)", mesmo_valor),
        (f"Alfa-Beta reduz nós avaliados ({total_ab} vs {total_mm}, -{reducao:.0%}, {total_cortes} cortes)",
         total_ab < total_mm and total_cortes > 0),
    ]

    # Captura imediata quando o intruso está num nó adjacente
    jog, val, _, _ = minimax_alpha_beta(g, "C6", "C7", saidas, profundidade=3, maximizador=True)
    v.append(("captura imediata: escolhe o nó do intruso adjacente", jog == "C7" and val > 900))

    # Respeita portas conhecidas como fechadas (F̂)
    jog_f, _, _, _ = minimax_alpha_beta(g, "C4", "C5", saidas, profundidade=3, fechados={"B1"})
    v.append(("respeita F̂: nunca escolhe uma porta conhecida como fechada", jog_f != "B1"))

    # A tabela de transposições mantém o valor ótimo e reutiliza estados em mapas cíclicos.
    g_aneis = Grafo.carregar(MAPA_ANEIS)
    saidas_aneis = g_aneis.nos_do_tipo(ENTRADA_SAIDA)
    base = minimax_alpha_beta(g_aneis, "Ses1", "Sv2", saidas_aneis, profundidade=6)
    tt = minimax_alpha_beta_tt(g_aneis, "Ses1", "Sv2", saidas_aneis, profundidade=6)
    v.append(("Alfa-Beta + tabela: mesmo valor e reutiliza estados",
              math.isclose(base[1], tt[1]) and tt[4] > 0 and tt[2] <= base[2]))

    # Com portas estáticas (p=0), Expectiminimax reduz-se ao valor do Minimax.
    base = minimax_alpha_beta(g, "Ses1", "Sv1", saidas, profundidade=2)
    estatico = expectiminimax_dinamico(
        g, "Ses1", "Sv1", saidas, profundidade=2,
        prob_mudar_porta=0, prob_mudar_barreira=0)
    v.append(("Expectiminimax com p=0 equivale ao Minimax", math.isclose(base[1], estatico[1])))

    # Com portas dinâmicas, a procura avalia estados de sorte e devolve valor finito.
    dinamico = expectiminimax_dinamico(
        g, "Ses1", "Sv1", saidas, profundidade=2,
        prob_mudar_porta=0.1, prob_mudar_barreira=0.02)
    v.append(("Expectiminimax dinâmico expande resultados de portas e avalia expectativa",
              math.isfinite(dinamico[1]) and dinamico[3] > 0))

    for nome, ok in v:
        print(f"  [{'OK' if ok else 'FALHOU'}] {nome}")
    falhas = [n for n, ok in v if not ok]
    assert not falhas, f"Testes do Minimax falharam: {falhas}"


def testar_metaheuristicas():
    import random as _rnd
    from otimizacao import simulated_annealing, algoritmo_genetico
    titulo("8. META-HEURÍSTICAS (SIMULATED ANNEALING E ALGORITMO GENÉTICO)")
    g = Grafo.carregar(MAPA_EDIFICIO)
    inicio = {"D1": "Sv1", "D2": "Sv2", "D3": "Sv3", "D4": "Sv4"}
    alvo = {"D1": "P1", "D2": "B2", "D3": "C3", "D4": "C5"}

    # Função objetivo sintética rápida: recompensa proximidade a `alvo` (máximo = 1.0)
    from simulador import Simulacao, Config
    sim_ref = Simulacao(Grafo.carregar(MAPA_EDIFICIO), Config(), seed=0)
    def f_sint(postos):
        d_tot = sum(sim_ref.distancia(postos[d], alvo[d]) for d in alvo)
        return 1.0 / (1.0 + d_tot / 40.0)

    def valido(hist, orc):
        return (len(hist) == orc and all(
            set(p) == set(inicio) and len(set(p.values())) == len(inicio)
            and all(n in g.nos for n in p.values()) for p, _ in hist))

    h_sa = simulated_annealing(f_sint, g, inicio, 40, _rnd.Random(42))
    h_ag = algoritmo_genetico(f_sint, g, inicio, 40, _rnd.Random(42))
    h_sa16 = simulated_annealing(f_sint, g, inicio, 16, _rnd.Random(7))
    h_ag16 = algoritmo_genetico(f_sint, g, inicio, 16, _rnd.Random(7))

    v = [
        ("SA respeita orçamento (40) e mantém postos válidos sem duplicados", valido(h_sa, 40)),
        ("SA melhora sobre o estado inicial na função objetivo sintética",
         max(val for _, val in h_sa) > h_sa[0][1]),
        ("SA funciona com orçamento reduzido (16, igual ao LLM)", valido(h_sa16, 16)),
        ("AG respeita orçamento (40) e mantém postos válidos sem duplicados", valido(h_ag, 40)),
        ("AG melhora sobre o estado inicial com torneio, cruzamento, mutação e elitismo",
         max(val for _, val in h_ag) > h_ag[0][1]),
        ("AG funciona com orçamento reduzido (16, igual ao LLM)", valido(h_ag16, 16)),
    ]
    for nome, ok in v:
        print(f"  [{'OK' if ok else 'FALHOU'}] {nome}")
    falhas = [n for n, ok in v if not ok]
    assert not falhas, f"Testes das meta-heurísticas falharam: {falhas}"


if __name__ == "__main__":
    testar_grafo()
    comparar_algoritmos()
    testar_simulador()
    testar_estrategia()
    testar_llm()
    testar_minimax()
    testar_metaheuristicas()
    print("\nTodos os testes passaram.")

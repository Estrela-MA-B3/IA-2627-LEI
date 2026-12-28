"""Algoritmos de procura para o planeamento de rotas dos drones.

Todos os algoritmos seguem a formulação do relatório:
- Estado: (nó, bateria). Se bateria for None, a bateria é ignorada.
- Teste objetivo: o drone está no nó destino.
- Operador Mover: ir para um nó vizinho, com as pré-condições
    1) o vizinho é acessível segundo o que o drone sabe (F̂: `fechados`);
    2) B > consumo: o drone tem de chegar com bateria (com B = 0 o drone morre).
- Custo de cada passo: tempo = ⌈distância / velocidade⌉, em pulsos inteiros (igual à simulação).
- Consumo de cada passo: consumo = ⌈tempo / pulsos_por_porcento⌉ (por omissão 1% por pulso).
  Depende da velocidade do PRÓPRIO drone, por isso drones diferentes gastam de forma diferente.

Todos recebem os mesmos parâmetros e devolvem o mesmo formato, para se poderem comparar:

    algoritmo(grafo, inicio, destino, velocidade, fechados, bateria, pulsos_por_porcento)
        -> (caminho, custo, nós_expandidos)

    caminho e custo são None quando não há solução.
    Os algoritmos informados recebem ainda uma heurística (função nó -> tempo estimado).

Procura não informada: DFS, BFS, Custo Uniforme, Aprofundamento Iterativo, Bidirecional.
Procura informada:     Gulosa (Greedy), A*.
Heurísticas:           nula (referência), linha reta, portas abertas e tempo relaxado (dominante).
Procura competitiva:   Minimax, Alfa-Beta, Alfa-Beta com tabela e Expectiminimax dinâmico.
"""

import heapq
import itertools
import math
from collections import deque

INFINITO = float("inf")


# ======================================================================
# Funções auxiliares (partilhadas por todos os algoritmos)
# ======================================================================
PULSOS_POR_PORCENTO = 1   # 1% de bateria por cada pulso a mover-se


def consumo_bateria(tempo, pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """consumo(N_i, N_f) = ⌈tempo / pulsos_por_porcento⌉, em % de bateria (formulação)."""
    return math.ceil(tempo / pulsos_por_porcento)


def _sucessores(grafo, no, bateria, fechados, velocidade, pulsos_por_porcento):
    """Aplica o operador Mover: devolve os sucessores válidos de um estado.

    Gera tuplos (vizinho, tempo em pulsos, nova_bateria) só para os vizinhos que
    cumprem as pré-condições:
        1) acessível segundo F̂ (o que o drone sabe);
        2) B > consumo: o drone tem de chegar com bateria, porque com B = 0 morre.
    """
    for vizinho, _ in grafo.vizinhos(no):
        if not grafo.acessivel(vizinho, fechados):      # pré-condição 1: F̂
            continue
        tempo = grafo.tempo(no, vizinho, velocidade)    # custo do passo, em pulsos
        nova_bat = bateria
        if bateria is not None:                         # pré-condição 2: bateria
            nova_bat = bateria - consumo_bateria(tempo, pulsos_por_porcento)
            if nova_bat <= 0:                           # chegar com 0% = morrer
                continue
        yield vizinho, tempo, nova_bat


def custo_do_caminho(grafo, caminho, velocidade):
    """Soma do tempo de cada passo do caminho (None se não houver caminho)."""
    if caminho is None:
        return None
    return sum(grafo.tempo(a, b, velocidade) for a, b in zip(caminho, caminho[1:]))


def _ja_visto_com_mais_bateria(melhor_bateria, no, bat):
    """Para as procuras sem custo (DFS, BFS, Gulosa): evita repetir estados.

    Só vale a pena voltar a um nó se chegarmos lá com MAIS bateria do que antes,
    porque com mais bateria podem existir caminhos que antes eram impossíveis.
    Devolve True se o estado deve ser ignorado; caso contrário regista-o.
    """
    b = 0 if bat is None else bat
    if no in melhor_bateria and b <= melhor_bateria[no]:
        return True
    melhor_bateria[no] = b
    return False


def _dominado(bateria_expandida, no, bat):
    """Poda por DOMINÂNCIA para o Custo Uniforme e o A* (com heurística consistente).

    Nestes algoritmos, os estados de um mesmo nó saem da fila por ordem crescente de g.
    Por isso, quando o nó n já foi expandido com bateria b', qualquer estado (n, b) que
    apareça depois tem g maior ou igual. Se além disso b <= b', é pior em tudo:
    chega mais tarde e com menos bateria. Não pode levar a uma solução melhor e
    pode ser ignorado.

    Sem esta poda o estado (nó, bateria) multiplica os estados: o mesmo nó com 80%,
    79%, 78%... era expandido muitas vezes (226 nós em vez de 5 num caso sem caminho).
    """
    if no not in bateria_expandida:
        return False
    return bat is None or bat <= bateria_expandida[no]


# ======================================================================
# PROCURA NÃO INFORMADA
# ======================================================================
def depth_first_search(grafo, inicio, destino, velocidade,
                       fechados=frozenset(), bateria=None,
                       pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura em Profundidade (DFS), versão iterativa com uma PILHA (LIFO).

    Expande sempre o nó mais profundo. Não é ótima: o caminho encontrado
    depende da ordem dos vizinhos, não da qualidade do caminho.
    """
    if inicio != destino and not grafo.acessivel(destino, fechados):
        return None, None, 0
    pilha = [(inicio, bateria, [inicio])]   # (nó, bateria, caminho até esse nó)
    melhor_bateria = {}
    expandidos = 0

    while pilha:
        no, bat, caminho = pilha.pop()       # LIFO: sai o último que entrou
        if _ja_visto_com_mais_bateria(melhor_bateria, no, bat):
            continue
        expandidos += 1

        if no == destino:                    # teste objetivo
            return caminho, custo_do_caminho(grafo, caminho, velocidade), expandidos

        # reversed(): o primeiro vizinho da lista é o primeiro a ser explorado
        for vizinho, _, nova_bat in reversed(list(_sucessores(grafo, no, bat, fechados, velocidade, pulsos_por_porcento))):
            if vizinho not in caminho:       # evitar ciclos no próprio caminho
                pilha.append((vizinho, nova_bat, caminho + [vizinho]))

    return None, None, expandidos


def breadth_first_search(grafo, inicio, destino, velocidade,
                         fechados=frozenset(), bateria=None,
                         pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura em Largura (BFS), com uma FILA (FIFO).

    Expande primeiro todos os nós a menor profundidade. Encontra o caminho com
    MENOS PASSOS, que não é necessariamente o mais rápido (as arestas têm
    distâncias diferentes). Só seria ótima se todos os passos custassem o mesmo.
    """
    if inicio == destino:
        return [inicio], 0.0, 1
    if not grafo.acessivel(destino, fechados):
        return None, None, 0

    fila = deque([(inicio, bateria, [inicio])])
    melhor_bateria = {}
    _ja_visto_com_mais_bateria(melhor_bateria, inicio, bateria)
    expandidos = 0

    while fila:
        no, bat, caminho = fila.popleft()    # FIFO: sai o primeiro que entrou
        expandidos += 1

        for vizinho, _, nova_bat in _sucessores(grafo, no, bat, fechados, velocidade, pulsos_por_porcento):
            if _ja_visto_com_mais_bateria(melhor_bateria, vizinho, nova_bat):
                continue
            novo_caminho = caminho + [vizinho]
            # Teste objetivo ao GERAR: no BFS isto é seguro e poupa uma camada inteira
            if vizinho == destino:
                return novo_caminho, custo_do_caminho(grafo, novo_caminho, velocidade), expandidos
            fila.append((vizinho, nova_bat, novo_caminho))

    return None, None, expandidos


def uniform_cost_search(grafo, inicio, destino, velocidade,
                        fechados=frozenset(), bateria=None,
                        pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura de Custo Uniforme, com uma FILA DE PRIORIDADE ordenada por g(n).

    Expande sempre o nó com menor custo acumulado (tempo). É ÓTIMA.
    É o A* com h(n) = 0.
    """
    if inicio != destino and not grafo.acessivel(destino, fechados):
        return None, None, 0
    contador = itertools.count()             # desempate: sai o que entrou primeiro
    fronteira = [(0.0, next(contador), inicio, bateria, [inicio])]
    melhor_g = {(inicio, bateria): 0.0}
    bateria_expandida = {}                   # nó -> maior bateria com que já foi expandido
    expandidos = 0

    while fronteira:
        g, _, no, bat, caminho = heapq.heappop(fronteira)
        if g > melhor_g.get((no, bat), INFINITO):    # entrada desatualizada
            continue
        if _dominado(bateria_expandida, no, bat):    # já se chegou aqui mais cedo e com mais bateria
            continue
        bateria_expandida[no] = bat
        expandidos += 1

        if no == destino:                    # teste objetivo ao EXPANDIR (garante o ótimo)
            return caminho, g, expandidos

        for vizinho, tempo, nova_bat in _sucessores(grafo, no, bat, fechados, velocidade, pulsos_por_porcento):
            if _dominado(bateria_expandida, vizinho, nova_bat):
                continue
            novo_g = g + tempo
            if novo_g < melhor_g.get((vizinho, nova_bat), INFINITO):
                melhor_g[(vizinho, nova_bat)] = novo_g
                heapq.heappush(fronteira, (novo_g, next(contador), vizinho, nova_bat, caminho + [vizinho]))

    return None, None, expandidos


def _depth_limited_search(grafo, inicio, destino, limite, fechados, bateria,
                          velocidade, pulsos_por_porcento):
    """Procura em Profundidade Limitada: um DFS que não passa da profundidade `limite`.

    Devolve (caminho, expandidos). caminho é None se não encontrar até esse limite.
    """
    pilha = [(inicio, bateria, [inicio])]
    expandidos = 0

    while pilha:
        no, bat, caminho = pilha.pop()
        expandidos += 1
        if no == destino:
            return caminho, expandidos
        if len(caminho) - 1 >= limite:       # chegou ao limite: não gera sucessores
            continue
        for vizinho, _, nova_bat in reversed(list(_sucessores(grafo, no, bat, fechados, velocidade, pulsos_por_porcento))):
            if vizinho not in caminho:
                pilha.append((vizinho, nova_bat, caminho + [vizinho]))

    return None, expandidos


def iterative_deepening_search(grafo, inicio, destino, velocidade,
                               fechados=frozenset(), bateria=None,
                               pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura Iterativa (Aprofundamento Iterativo).

    Corre a Profundidade Limitada com limite 0, 1, 2, ... até encontrar o destino.
    Junta a memória pequena do DFS com a garantia do BFS de encontrar o caminho
    com menos passos. Repete trabalho nas primeiras camadas (os nós expandidos
    somam todas as iterações).

    ATENÇÃO: como não guarda nós visitados entre ramos, o custo cresce de forma
    exponencial quando NÃO há solução (numa grelha 6x6 demora mais de um minuto).
    Serve para a comparação de algoritmos, não para usar dentro do simulador.
    """
    if inicio != destino and not grafo.acessivel(destino, fechados):
        return None, None, 0
    total_expandidos = 0
    # Um caminho sem repetir nós tem no máximo (número de nós - 1) passos
    for limite in range(len(grafo.nos)):
        caminho, expandidos = _depth_limited_search(grafo, inicio, destino, limite, fechados,
                                                    bateria, velocidade, pulsos_por_porcento)
        total_expandidos += expandidos
        if caminho is not None:
            return caminho, custo_do_caminho(grafo, caminho, velocidade), total_expandidos
    return None, None, total_expandidos


def bidirectional_search(grafo, inicio, destino, velocidade,
                         fechados=frozenset(), bateria=None,
                         pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura Bidirecional: um BFS a partir do início e outro a partir do destino.

    Pára quando as duas procuras se encontram. Funciona porque o grafo é não
    dirigido (pode-se andar para trás). Encontra um caminho com poucos passos,
    mas não garante o mais rápido.

    Limitação: NÃO suporta a bateria. A procura para trás não sabe com que
    bateria se chega a cada nó, porque isso depende do caminho desde o início.
    """
    if bateria is not None:
        raise NotImplementedError("A procura bidirecional não suporta a bateria")
    if inicio == destino:
        return [inicio], 0.0, 1
    # A procura para trás começa NO destino: se o drone sabe que ele está fechado,
    # não pode lá chegar (os outros algoritmos verificam isto ao gerar sucessores).
    if not grafo.acessivel(destino, fechados):
        return None, None, 0

    # pai[n] = de onde viemos para chegar a n, em cada uma das procuras
    pai_frente = {inicio: None}
    pai_tras = {destino: None}
    fila_frente = deque([inicio])
    fila_tras = deque([destino])
    expandidos = 0

    def expandir_camada(fila, pais, pais_do_outro_lado):
        """Expande uma camada inteira de uma das procuras. Devolve o nó de encontro (ou None)."""
        nonlocal expandidos
        for _ in range(len(fila)):
            no = fila.popleft()
            expandidos += 1
            for vizinho, _, _ in _sucessores(grafo, no, None, fechados, velocidade, pulsos_por_porcento):
                if vizinho in pais:
                    continue
                pais[vizinho] = no
                if vizinho in pais_do_outro_lado:   # as duas procuras encontraram-se
                    return vizinho
                fila.append(vizinho)
        return None

    while fila_frente and fila_tras:
        # Expande sempre o lado com a fronteira mais pequena (menos trabalho)
        if len(fila_frente) <= len(fila_tras):
            encontro = expandir_camada(fila_frente, pai_frente, pai_tras)
        else:
            encontro = expandir_camada(fila_tras, pai_tras, pai_frente)

        if encontro is not None:
            # Reconstruir: início -> encontro (pela frente) + encontro -> destino (por trás)
            caminho = []
            n = encontro
            while n is not None:
                caminho.append(n)
                n = pai_frente[n]
            caminho.reverse()
            n = pai_tras[encontro]
            while n is not None:
                caminho.append(n)
                n = pai_tras[n]
            return caminho, custo_do_caminho(grafo, caminho, velocidade), expandidos

    return None, None, expandidos


# ======================================================================
# PROCURA INFORMADA
# ======================================================================
def greedy_search(grafo, inicio, destino, velocidade, heuristica,
                  fechados=frozenset(), bateria=None,
                  pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura Gulosa (Greedy): expande sempre o nó com menor h(n).

    Só olha para a estimativa do que falta, ignora o custo já gasto (g).
    Costuma ser rápida a encontrar uma solução, mas NÃO é ótima.
    """
    if inicio != destino and not grafo.acessivel(destino, fechados):
        return None, None, 0
    contador = itertools.count()
    fronteira = [(heuristica(inicio), next(contador), inicio, bateria, [inicio])]
    melhor_bateria = {}
    expandidos = 0

    while fronteira:
        _, _, no, bat, caminho = heapq.heappop(fronteira)   # o de menor h
        if _ja_visto_com_mais_bateria(melhor_bateria, no, bat):
            continue
        expandidos += 1

        if no == destino:
            return caminho, custo_do_caminho(grafo, caminho, velocidade), expandidos

        for vizinho, _, nova_bat in _sucessores(grafo, no, bat, fechados, velocidade, pulsos_por_porcento):
            if vizinho not in caminho:
                heapq.heappush(fronteira, (heuristica(vizinho), next(contador),
                                           vizinho, nova_bat, caminho + [vizinho]))

    return None, None, expandidos


def a_star_search(grafo, inicio, destino, velocidade, heuristica,
                  fechados=frozenset(), bateria=None,
                  pulsos_por_porcento=PULSOS_POR_PORCENTO):
    """Procura A*: expande sempre o nó com menor f(n) = g(n) + h(n).

    g(n) -> custo real desde o início (tempo)
    h(n) -> estimativa do tempo que falta até ao destino (a heurística)

    É ÓTIMA se a heurística for admissível (nunca sobrestima o custo real).
    Com a poda por dominância (por causa da bateria), precisa de uma heurística
    CONSISTENTE; as quatro heurísticas deste módulo são.
    """
    if inicio != destino and not grafo.acessivel(destino, fechados):
        return None, None, 0
    # Desempate: quando dois nós têm o mesmo f, sai o que entrou primeiro.
    # Sem isto, o heapq tentaria comparar os caminhos (listas).
    contador = itertools.count()

    # Fronteira = fila de prioridade ordenada por (f, -g, desempate): em empates de f, prefere maior g (menor h)
    fronteira = [(heuristica(inicio), 0.0, next(contador), 0.0, inicio, bateria, [inicio])]
    melhor_g = {(inicio, bateria): 0.0}      # melhor g conhecido para cada estado (nó, bateria)
    bateria_expandida = {}                   # nó -> maior bateria com que já foi expandido
    expandidos = 0

    while fronteira:
        _, _, _, g, no, bat, caminho = heapq.heappop(fronteira)   # o de menor f
        if g > melhor_g.get((no, bat), INFINITO):              # entrada desatualizada
            continue
        # Poda por dominância: válida porque as heurísticas usadas são CONSISTENTES
        # (com h consistente, os estados de um mesmo nó saem por ordem crescente de g).
        if _dominado(bateria_expandida, no, bat):
            continue
        bateria_expandida[no] = bat
        expandidos += 1

        # Teste objetivo ao EXPANDIR (e não ao gerar): garante a otimalidade.
        # Quando o destino sai da fila, não há nenhum caminho por explorar com f menor.
        if no == destino:
            return caminho, g, expandidos

        for vizinho, tempo, nova_bat in _sucessores(grafo, no, bat, fechados, velocidade, pulsos_por_porcento):
            if _dominado(bateria_expandida, vizinho, nova_bat):
                continue
            novo_g = g + tempo                                  # custo do operador: tempo (pulsos)
            if novo_g < melhor_g.get((vizinho, nova_bat), INFINITO):
                melhor_g[(vizinho, nova_bat)] = novo_g
                heapq.heappush(fronteira, (novo_g + heuristica(vizinho), -novo_g, next(contador),
                                           novo_g, vizinho, nova_bat, caminho + [vizinho]))

    return None, None, expandidos


# ======================================================================
# HEURÍSTICAS
# ======================================================================
def heuristica_nula(no):
    """h(n) = 0. Com esta heurística, o A* comporta-se como o Custo Uniforme.

    Serve de referência: qualquer heurística boa tem de expandir MENOS nós do que esta.
    """
    return 0.0


def heuristica_linha_reta(grafo, destino, velocidade):
    """Heurística da LINHA RETA: distância euclidiana até ao destino / velocidade.

    Precisa de coordenadas nos nós. É ADMISSÍVEL porque nenhum caminho é mais curto do
    que a linha reta (o grafo recusa arestas mais curtas do que a linha reta) e o custo
    real de cada aresta, ⌈d/v⌉, nunca é menor do que d/v. É CONSISTENTE pela
    desigualdade triangular da distância euclidiana.

    Comparada com a das portas abertas, é menos informada (subestima mais), mas não
    precisa de nenhum pré-cálculo: cada valor custa só uma conta.
    Devolve uma função nó -> tempo estimado.
    """
    if not grafo.tem_coordenadas():
        raise ValueError(f"A heurística em linha reta precisa de coordenadas; o mapa {grafo.nome!r} não as tem")

    def h(no):
        return grafo.distancia_em_linha_reta(no, destino) / velocidade
    return h


def heuristica_portas_abertas(grafo, destino, velocidade):
    """Heurística do PROBLEMA RELAXADO: tempo até ao destino se todas as portas
    estivessem abertas e a bateria fosse infinita.

    O problema relaxado tem menos restrições, logo o seu custo nunca é maior do
    que o custo real: a heurística é ADMISSÍVEL (usa distância / velocidade sem
    arredondar, que nunca é maior do que a soma dos ⌈d/v⌉ do caminho). Como são
    distâncias de caminhos mais curtos, respeitam a desigualdade triangular:
    também é CONSISTENTE.

    Tem um custo escondido: calcula-se com o algoritmo de Dijkstra a partir do
    destino, que percorre o grafo inteiro. Esse trabalho deve ser somado aos nós
    expandidos pelo A* quando se comparam algoritmos (fica em h.precalculo_expandidos).
    Devolve uma função nó -> tempo estimado.
    """
    dist = {destino: 0.0}
    heap = [(0.0, destino)]
    expandidos = 0
    while heap:
        d, no = heapq.heappop(heap)
        if d > dist[no]:
            continue
        expandidos += 1
        for vizinho, distancia in grafo.vizinhos(no):   # ignora portas fechadas de propósito
            nd = d + distancia
            if nd < dist.get(vizinho, INFINITO):
                dist[vizinho] = nd
                heapq.heappush(heap, (nd, vizinho))

    def h(no):
        return dist.get(no, INFINITO) / velocidade
    h.precalculo_expandidos = expandidos    # nós expandidos pelo Dijkstra do pré-cálculo
    return h


def heuristica_tempo_relaxado(grafo, destino, velocidade):
    """Heurística do PROBLEMA RELAXADO EM PULSOS: custo exato (em pulsos inteiros)
    até ao destino se todas as portas estivessem abertas e a bateria fosse infinita.

    Ao contrário de `heuristica_portas_abertas` (que soma metros e divide no fim),
    usa o custo discreto real de cada aresta: tempo(u, v) = ⌈dist(u, v) / velocidade⌉.
    É ADMISSÍVEL, CONSISTENTE e DOMINA `heuristica_portas_abertas`:
        h_tempo(n) >= h_portas_abertas(n) >= h_linha_reta(n) >= 0.
    """
    tempo_min = {destino: 0}
    heap = [(0, destino)]
    expandidos = 0
    while heap:
        t, no = heapq.heappop(heap)
        if t > tempo_min[no]:
            continue
        expandidos += 1
        for vizinho, _ in grafo.vizinhos(no):           # ignora portas fechadas de propósito
            nt = t + grafo.tempo(no, vizinho, velocidade)
            if nt < tempo_min.get(vizinho, INFINITO):
                tempo_min[vizinho] = nt
                heapq.heappush(heap, (nt, vizinho))

    def h(no):
        return float(tempo_min.get(no, INFINITO))
    h.precalculo_expandidos = expandidos
    return h


# ======================================================================
# PROCURA EM CONTEXTOS COMPETITIVOS (MINIMAX E CORTES ALFA-BETA)
# ======================================================================
def _distancias_locais(grafo):
    """Distâncias (m) entre todos os pares do grafo (ou subgrafo M̂), sem portas fechadas."""
    dist = {}
    for origem in grafo.nos:
        d = {origem: 0.0}
        heap = [(0.0, origem)]
        while heap:
            c, n = heapq.heappop(heap)
            if c > d[n]:
                continue
            for v, peso in grafo.vizinhos(n):
                nc = c + peso
                if nc < d.get(v, INFINITO):
                    d[v] = nc
                    heapq.heappush(heap, (nc, v))
        dist[origem] = d
    return dist


def _minimax_alpha_beta(grafo, pos_drone, pos_intruso, saidas, dist,
                        profundidade, maximizador, fechados, usar_poda, usar_tabela):
    if dist is None:
        dist = _distancias_locais(grafo)
    saidas_set = set(saidas)
    stats = [0, 0, 0]   # [nós avaliados, cortes, acertos da tabela]
    tabela = {}

    def d_entre(a, b):
        v = dist.get(a, {}).get(b, 500.0)
        return 500.0 if v == INFINITO else float(v)

    def dist_saida(n):
        return min((d_entre(n, s) for s in saidas_set), default=500.0)

    def avaliar(pd, pi, prof):
        if pd == pi:
            return 1000.0 + prof               # captura (prefere capturar mais cedo)
        if pi in saidas_set:
            return -1000.0 - prof              # fuga (intruso prefere fugir mais cedo)
        return dist_saida(pi) - 1.5 * d_entre(pd, pi)

    def jogadas_validas(pos):
        viz = [v for v, _ in grafo.vizinhos(pos) if grafo.acessivel(v, fechados)]
        return viz + [pos]                     # inclui esperar no nó atual

    def rec(pd, pi, prof, eh_max, alfa, beta):
        stats[0] += 1
        if prof == 0 or pd == pi or pi in saidas_set:
            return None, avaliar(pd, pi, prof)

        chave = (pd, pi, prof, eh_max)
        alpha_inicial, beta_inicial = alfa, beta
        entrada = tabela.get(chave) if usar_tabela else None
        jogada_guardada = None
        if entrada is not None:
            jogada_guardada, valor_guardado, limite = entrada
            stats[2] += 1
            if limite == "exato":
                return jogada_guardada, valor_guardado
            if limite == "inferior":
                alfa = max(alfa, valor_guardado)
            else:
                beta = min(beta, valor_guardado)
            if beta <= alfa:
                stats[1] += 1
                return jogada_guardada, valor_guardado

        if eh_max:
            opcoes = sorted(jogadas_validas(pd), key=lambda n: (d_entre(n, pi), n))
            if jogada_guardada in opcoes:
                opcoes.remove(jogada_guardada)
                opcoes.insert(0, jogada_guardada)
            melhor_no, melhor_val = opcoes[0], -INFINITO
            for n in opcoes:
                _, val = rec(n, pi, prof - 1, False, alfa, beta)
                if val > melhor_val:
                    melhor_val, melhor_no = val, n
                if usar_poda:
                    alfa = max(alfa, melhor_val)
                    if beta <= alfa:
                        stats[1] += 1
                        break
        else:
            opcoes = sorted(jogadas_validas(pi), key=lambda n: (dist_saida(n) - d_entre(pd, n), n))
            if jogada_guardada in opcoes:
                opcoes.remove(jogada_guardada)
                opcoes.insert(0, jogada_guardada)
            melhor_no, melhor_val = opcoes[0], INFINITO
            for n in opcoes:
                _, val = rec(pd, n, prof - 1, True, alfa, beta)
                if val < melhor_val:
                    melhor_val, melhor_no = val, n
                if usar_poda:
                    beta = min(beta, melhor_val)
                    if beta <= alfa:
                        stats[1] += 1
                        break
        if usar_tabela:
            if melhor_val <= alpha_inicial:
                limite = "superior"
            elif melhor_val >= beta_inicial:
                limite = "inferior"
            else:
                limite = "exato"
            tabela[chave] = (melhor_no, melhor_val, limite)
        return melhor_no, melhor_val

    jogada, valor = rec(pos_drone, pos_intruso, profundidade, maximizador, -INFINITO, INFINITO)
    return jogada, valor, *stats


def minimax_alpha_beta(grafo, pos_drone, pos_intruso, saidas, dist=None,
                       profundidade=4, maximizador=True,
                       fechados=frozenset(), usar_poda=True):
    """Minimax clássico com cortes alfa-beta e ordenação geométrica básica.

    Devolve (melhor_no, valor, nós_avaliados, cortes). Com usar_poda=False corre
    Minimax puro, para provar equivalência e medir os cortes.
    """
    return _minimax_alpha_beta(grafo, pos_drone, pos_intruso, saidas, dist,
                               profundidade, maximizador, fechados, usar_poda, False)[:4]


def minimax_alpha_beta_tt(grafo, pos_drone, pos_intruso, saidas, dist=None,
                          profundidade=4, maximizador=True, fechados=frozenset()):
    """Alfa-beta com tabela de transposições e melhor jogada guardada primeiro.

    Devolve (melhor_no, valor, nós_avaliados, cortes, acertos_tabela). A tabela é
    local à procura e guarda limites exatos/inferiores/superiores para reutilizar
    estados alcançados por ordens de jogadas diferentes.
    """
    return _minimax_alpha_beta(grafo, pos_drone, pos_intruso, saidas, dist,
                               profundidade, maximizador, fechados, True, True)


def expectiminimax_dinamico(grafo, pos_drone, pos_intruso, saidas, dist=None,
                            profundidade=2, maximizador=True, fechados=frozenset(),
                            prob_mudar_porta=0.10, prob_mudar_barreira=0.02):
    """Expectiminimax offline com atualizações independentes e probabilísticas das portas.

    Entre decisões alternadas, cada porta/barreira não ocupada pode alternar o estado
    de forma independente. Enumeram-se exatamente os resultados possíveis; cada fecho
    que eliminaria todas as rotas dos nós acessíveis até uma saída é revertido (a
    salvaguarda do simulador).

    Devolve (melhor_no, valor_esperado, nós_avaliados, estados_de_sorte). A procura é
    exponencial no número de portas/barreiras, pelo que se recomenda profundidade 2–3
    e mapas pequenos para os benchmarks offline.
    """
    if profundidade < 0:
        raise ValueError("A profundidade não pode ser negativa")
    if not 0 <= prob_mudar_porta <= 1 or not 0 <= prob_mudar_barreira <= 1:
        raise ValueError("As probabilidades de mudança têm de estar entre 0 e 1")
    if not saidas:
        raise ValueError("Expectiminimax requer pelo menos uma saída")

    saidas_set = set(saidas)
    portas = sorted(n.id for n in grafo.nos.values() if n.abre_e_fecha())
    if not set(fechados) <= set(portas):
        raise ValueError("`fechados` contém nós que não são portas ou barreiras")
    probabilidades = {
        p: (prob_mudar_barreira if grafo.nos[p].tipo == "barreira" else prob_mudar_porta)
        for p in portas
    }
    if dist is None:
        dist = _distancias_locais(grafo)
    stats = [0, 0]   # [nós avaliados, estados de sorte expandidos]
    cache_sorte = {}

    def d_entre(a, b):
        valor = dist.get(a, {}).get(b, 500.0)
        return 500.0 if valor == INFINITO else float(valor)

    def dist_saida(no):
        return min((d_entre(no, s) for s in saidas_set), default=500.0)

    def avaliar(pd, pi, prof):
        if pd == pi:
            return 1000.0 + prof
        if pi in saidas_set:
            return -1000.0 - prof
        return dist_saida(pi) - 1.5 * d_entre(pd, pi)

    def tem_rota_para_saidas(fechados_estado):
        alcancaveis = set(saidas_set) - set(fechados_estado)
        pilha = list(alcancaveis)
        while pilha:
            no = pilha.pop()
            for vizinho, _ in grafo.vizinhos(no):
                if vizinho not in fechados_estado and vizinho not in alcancaveis:
                    alcancaveis.add(vizinho)
                    pilha.append(vizinho)
        return all(n in alcancaveis for n in grafo.nos if n not in fechados_estado)

    def estados_apos_mudancas(fechados_estado, pd, pi):
        chave = (fechados_estado, pd, pi)
        if chave in cache_sorte:
            return cache_sorte[chave]

        ocupados = {pd, pi}
        resultados = {}

        def enumerar(indice, estado, probabilidade):
            if indice == len(portas):
                resultados[estado] = resultados.get(estado, 0.0) + probabilidade
                return

            porta = portas[indice]
            chance = 0.0 if porta in ocupados else probabilidades[porta]
            enumerar(indice + 1, estado, probabilidade * (1.0 - chance))
            if chance:
                novo = set(estado)
                if porta in novo:
                    novo.remove(porta)
                else:
                    novo.add(porta)
                novo_estado = frozenset(novo)
                if not tem_rota_para_saidas(novo_estado):
                    novo_estado = estado
                enumerar(indice + 1, novo_estado, probabilidade * chance)

        enumerar(0, fechados_estado, 1.0)
        saida = tuple(sorted(resultados.items(), key=lambda item: tuple(sorted(item[0]))))
        cache_sorte[chave] = saida
        return saida

    def jogadas_validas(no, fechados_estado):
        vizinhos = [v for v, _ in grafo.vizinhos(no) if v not in fechados_estado]
        return sorted(vizinhos) + [no]

    def valor_esperado(pd, pi, prof, eh_max, fechados_estado):
        if prof <= 1 or pd == pi or pi in saidas_set:
            return rec(pd, pi, prof - 1, not eh_max, fechados_estado)
        estados = estados_apos_mudancas(fechados_estado, pd, pi)
        stats[1] += len(estados)
        return sum(probabilidade * rec(pd, pi, prof - 1, not eh_max, estado)
                   for estado, probabilidade in estados)

    def rec(pd, pi, prof, eh_max, fechados_estado):
        stats[0] += 1
        if prof == 0 or pd == pi or pi in saidas_set:
            return avaliar(pd, pi, prof)
        posicao = pd if eh_max else pi
        opcoes = jogadas_validas(posicao, fechados_estado)
        melhor_val = -INFINITO if eh_max else INFINITO
        melhor_no = opcoes[0]
        for no in opcoes:
            novo_pd, novo_pi = (no, pi) if eh_max else (pd, no)
            valor = valor_esperado(novo_pd, novo_pi, prof, eh_max, fechados_estado)
            if (eh_max and valor > melhor_val) or (not eh_max and valor < melhor_val):
                melhor_no, melhor_val = no, valor
        return melhor_val

    if profundidade == 0:
        return None, avaliar(pos_drone, pos_intruso, 0), 1, 0

    # A jogada escolhida na raiz tem de ser devolvida juntamente com a sua expectativa.
    opcoes = jogadas_validas(pos_drone if maximizador else pos_intruso, frozenset(fechados))
    melhor_no = opcoes[0]
    melhor_val = -INFINITO if maximizador else INFINITO
    for no in opcoes:
        pd, pi = (no, pos_intruso) if maximizador else (pos_drone, no)
        valor = valor_esperado(pd, pi, profundidade, maximizador, frozenset(fechados))
        if (maximizador and valor > melhor_val) or (not maximizador and valor < melhor_val):
            melhor_no, melhor_val = no, valor
    return melhor_no, melhor_val, stats[0], stats[1]

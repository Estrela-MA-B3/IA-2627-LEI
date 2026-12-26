"""Estratégias de coordenação dos drones.

Uma estratégia recebe a simulação e devolve, para cada drone, o nó para onde deve ir:

    estrategia.atribuir(sim) -> {id_drone: nó destino}

O simulador trata do resto (planear o caminho com A*, recarregar, capturar). Cada drone
decide SÓ com o que ele próprio sabe (o que viu e o que lhe comunicaram): não há central.

Estratégias:
  - EstrategiaPerseguicaoDireta (referência, em simulador.py): ir para a última posição
    conhecida do intruso; sem informação, ficar no posto inicial.
  - EstrategiaIntercecao (original): ir para onde o intruso VAI passar, a partir de postos
    escolhidos para cobrir as saídas e as salas mais valiosas.
"""

from agentes import VELOCIDADES_INTRUSO
from algorithms import minimax_alpha_beta
from simulador import EstrategiaPerseguicaoDireta  # noqa: F401  (reexportada para as experiências)

# Os drones não sabem a velocidade de cada intruso: assumem a mais rápida possível
# (caso pior). Assim, um ponto de interceção considerado "a tempo" está mesmo a tempo.
VELOCIDADE_INTRUSO_MAXIMA = max(VELOCIDADES_INTRUSO.values())
PENALIDADE_ATRASADO = 1000.0   # custo extra quando o drone já não chega antes do intruso


class EstrategiaIntercecao:
    """Postos otimizados + interceção antecipada (estratégia original).

    1. POSTOS: onde fica cada drone quando não tem tarefa. Três origens possíveis:
       - OTIMIZADOS (por omissão): encontrados ANTES da missão por procura local (hill
         climbing com reinícios) sobre o simulador, em seeds de treino (ver otimizacao.py);
       - TEÓRICOS (se ainda não houver otimizados para este mapa e frota): os drones que
         capturam cobrem o máximo de valor dos caminhos saída -> sala com bens (melhorado
         por trocas, como nas k-medianas); os vigilantes ficam nos nós de mais passagem;
       - INICIAIS (só na ablação "sem postos"): o posto inicial de cada drone.

    2. PREVISÃO: quando um drone sabe de um intruso (visto há menos de T_v pulsos), prevê os
       destinos prováveis: as salas com bens mais próximas desse ponto (que não saiba já
       roubadas) e a saída mais próxima.

    3. PONTO DE INTERCEÇÃO: para cada destino previsto, percorre os nós do caminho mais curto
       do intruso até lá e escolhe o PRIMEIRO onde o drone chega antes dele (com a velocidade
       máxima de intruso, caso pior). Se não chegar a tempo a nenhum, vai para o próprio
       destino (emboscada), com uma penalidade no custo.

    4. ATRIBUIÇÃO SEM CENTRAL: cada drone corre o MESMO algoritmo determinístico sobre o que
       sabe (intrusos avistados, posições dos outros drones, salas que viu roubadas). Com a
       mesma informação, todos chegam à mesma atribuição e cada um faz a sua parte:
       - 1.ª ronda: cada intruso recebe o drone que o interceta mais depressa;
       - 2.ª ronda: um segundo drone cobre outro destino provável do mesmo intruso.
       Quem não tem tarefa vai para o seu posto.

    Os parâmetros permitem desligar partes (estudo de ablação nas experiências).
    """

    nome = "Postos otimizados + interceção"

    def __init__(self, usar_intercecao=True, usar_postos=True, postos_otimizados=True,
                 postos_fixos=None, postos_do_llm=False, ficheiro_postos=None,
                 salas_previstas=2, max_drones_por_intruso=2,
                 usar_minimax=False, raio_minimax=25.0, profundidade_minimax=4):
        self.usar_intercecao = usar_intercecao
        self.usar_postos = usar_postos
        self.postos_otimizados = postos_otimizados
        self.postos_do_llm = postos_do_llm
        self.ficheiro_postos = ficheiro_postos
        self.salas_previstas = salas_previstas
        self.max_drones_por_intruso = max_drones_por_intruso
        self.usar_minimax = usar_minimax
        self.raio_minimax = raio_minimax
        self.profundidade_minimax = profundidade_minimax
        self.postos = dict(postos_fixos) if postos_fixos else None   # id drone -> nó do posto
        if not usar_intercecao and not usar_postos:
            self.nome = "Postos iniciais (sem patrulha)"
        elif not usar_intercecao:
            self.nome = "Só postos otimizados"
        elif not usar_postos:
            self.nome = "Só interceção"
        elif not postos_otimizados:
            self.nome = "Postos teóricos + interceção"
        elif postos_do_llm:
            self.nome = "Postos do LLM + interceção"
        elif usar_minimax:
            self.nome = "Postos otimizados + Minimax"
        self.origem_postos = "fixos" if postos_fixos else None

    # ------------------------------------------------------------------
    def atribuir(self, sim):
        if self.postos is None:
            self.postos, self.origem_postos = self._escolher_postos(sim)
        destinos = {}
        for d in sim.drones:
            if not d.vivo:
                continue
            if self.usar_minimax and d.tipo.captura and not d.a_recarregar:
                jogada = self._jogada_minimax(sim, d)
                if jogada is not None:
                    destinos[d.id] = jogada
                    continue
            if self.usar_intercecao and d.tipo.captura:
                plano = self._plano_coletivo(sim, d)   # o que TODOS devem fazer, segundo o que d sabe
                if d.id in plano:
                    destinos[d.id] = plano[d.id]
                    continue
            destinos[d.id] = self.postos[d.id]
        return destinos

    # ------------------------------------------------------------------
    # 1. Postos
    # ------------------------------------------------------------------
    def _escolher_postos(self, sim):
        """Postos otimizados por procura local (se existirem para este mapa e frota);
        senão, os postos teóricos de cobertura; sem postos, o posto inicial de cada drone."""
        if not self.usar_postos:
            return {d.id: d.posto for d in sim.drones}, "iniciais"
        if self.postos_otimizados:
            import os
            from otimizacao import carregar_postos, FICHEIRO_POSTOS
            ficheiro = self.ficheiro_postos or (
                os.path.join(os.path.dirname(FICHEIRO_POSTOS), "postos_llm.json")
                if self.postos_do_llm else FICHEIRO_POSTOS)
            postos = carregar_postos(sim.g.nome, [_nome_tipo(d) for d in sim.drones], ficheiro)
            if postos and set(postos) == {d.id for d in sim.drones}:
                return postos, "do LLM" if self.postos_do_llm else "otimizados"
        return self._calcular_postos(sim), "teóricos"

    def _calcular_postos(self, sim):
        """Postos TEÓRICOS: cobrir os caminhos saída -> sala com bens (ponto de partida da otimização)."""
        valores = {s: sim.g.nos[s].valor for s in sim.salas_bens}
        candidatos = sorted(sim.g.nos)

        # Um drone só apanha quem PASSA pelo nó onde está. Cada intruso faz (aproximadamente)
        # saída -> sala com bens -> saída. Para cada par (saída, sala) guardam-se os nós dos
        # caminhos mais curtos entre eles; o par vale o valor da sala.
        pares = []
        for s in sim.saidas:
            for sala, valor in sorted(valores.items()):
                total = sim.distancia(s, sala)
                caminho = frozenset(n for n in candidatos
                                    if abs(sim.distancia(s, n) + sim.distancia(n, sala) - total) < 1e-6)
                pares.append((caminho, valor))

        def custo(postos):
            # 1.º critério: valor dos pares que NENHUM posto interceta (a minimizar);
            # 2.º critério (desempate): distância média pesada até ao posto mais próximo,
            #     para preferir postos centrais, que chegam depressa a todo o lado.
            nao_cobertos = sum(v for caminho, v in pares if not caminho.intersection(postos))
            distancia = sum(v * min(sim.distancia(n, p) for p in postos for n in caminho) for caminho, v in pares)
            return nao_cobertos * 1e6 + distancia

        # (a) Só quem CAPTURA cobre os alvos: um vigilante num posto não impede nenhum roubo.
        capturam = sorted((d for d in sim.drones if d.tipo.captura), key=lambda d: d.id)
        escolhidos = []
        for _ in range(len(capturam)):
            restantes = [n for n in candidatos if n not in escolhidos] or candidatos
            escolhidos.append(min(restantes, key=lambda n: (custo(escolhidos + [n]), n)))
        # Melhoria por TROCAS (pesquisa local, como no algoritmo PAM das k-medianas): o guloso
        # escolhe primeiro um nó central e fica preso a ele. Troca-se um posto por outro nó
        # enquanto isso baixar o custo (hill climbing; termina porque o custo desce sempre).
        melhorou = True
        while melhorou:
            melhorou = False
            atual = custo(escolhidos)
            for k in range(len(escolhidos)):
                for n in candidatos:
                    if n in escolhidos:
                        continue
                    teste = escolhidos[:k] + [n] + escolhidos[k + 1:]
                    if custo(teste) < atual - 1e-9:
                        escolhidos, atual, melhorou = teste, custo(teste), True
        postos, livres = {}, list(escolhidos)
        for d in capturam:                                   # cada um fica com o posto mais perto
            p = min(livres, key=lambda n: (sim.distancia(d.no, n), n))
            postos[d.id] = p
            livres.remove(p)

        # (b) Os vigilantes servem para VER: ficam nos nós por onde passam mais caminhos mais
        # curtos entre saídas e salas com bens (centralidade de intermediação, só desses
        # pares), sem repetir os postos de quem captura.
        passagem = {n: 0 for n in candidatos}
        for s in sim.saidas:
            for sala in valores:
                total = sim.distancia(s, sala)
                for n in candidatos:
                    if n not in (s, sala) and abs(sim.distancia(s, n) + sim.distancia(n, sala) - total) < 1e-6:
                        passagem[n] += 1
        ocupados = set(postos.values())
        for d in sorted((d for d in sim.drones if not d.tipo.captura), key=lambda d: d.id):
            livres = [n for n in candidatos if n not in ocupados] or candidatos
            p = max(livres, key=lambda n: (passagem[n], -sim.distancia(d.no, n), n))
            postos[d.id] = p
            ocupados.add(p)
        return postos

    def _jogada_minimax(self, sim, d):
        """Tática a curta distância: usa Minimax com cortes alfa-beta contra o intruso próximo."""
        proximos = [
            (sim.distancia(d.no, no), iid, no)
            for iid, (no, visto) in sorted(d.intrusos_vistos.items())
            if no is not None and iid not in d.intrusos_capturados
            and sim.pulso - visto < sim.cfg.validade_info
            and sim.distancia(d.no, no) <= self.raio_minimax
        ]
        if not proximos:
            return None
        _, _, no_intruso = min(proximos)
        fechados = d.fechados_conhecidos(sim.pulso, sim.cfg.validade_info)
        jogada, _, _, _ = minimax_alpha_beta(
            sim.g, d.no, no_intruso, sim.saidas, sim._dist,
            profundidade=self.profundidade_minimax, maximizador=True, fechados=fechados)
        return jogada

    # ------------------------------------------------------------------
    # 2–4. Previsão, ponto de interceção e atribuição
    # ------------------------------------------------------------------
    def _plano_coletivo(self, sim, d):
        """Atribuição de tarefas a TODOS os drones, calculada só com o que o drone d sabe."""
        intrusos = sorted(
            ((iid, no, visto) for iid, (no, visto) in d.intrusos_vistos.items()
             if no is not None and iid not in d.intrusos_capturados
             and sim.pulso - visto < sim.cfg.validade_info),
            key=lambda t: (-t[2], t[0]))                       # os avistamentos mais recentes primeiro
        if not intrusos:
            return {}

        # Drones que d sabe estarem disponíveis para capturar, na última posição conhecida
        disponiveis = {}
        for did, (no, visto, disponivel) in sorted(d.drones_conhecidos.items()):
            if did == d.id or (disponivel and sim.pulso - visto < 3 * sim.cfg.validade_info):
                disponiveis[did] = no
        disponiveis[d.id] = d.no
        velocidades = {o.id: o.tipo.velocidade for o in sim.drones}   # tipos da frota: conhecidos (planta da missão)
        if not d.tipo.captura or d.a_recarregar:
            disponiveis.pop(d.id, None)

        # Tarefas: (intruso, destino previsto) -> para cada drone, (custo, nó alvo)
        tarefas = {}
        for iid, no, visto in intrusos:
            for destino in self._destinos_previstos(sim, d, no):
                for did, pos in disponiveis.items():
                    tarefas[(iid, destino, did)] = self._ponto_intercecao(
                        sim, pos, velocidades[did], no, visto, destino)

        # Atribuição gulosa por rondas: na ronda k, cada intruso que já tem k drones recebe
        # mais um (o que chega mais depressa), para um destino previsto ainda não coberto.
        plano, ocupados = {}, set()
        cobertos = {iid: set() for iid, _, _ in intrusos}      # destinos já cobertos de cada intruso
        for ronda in range(self.max_drones_por_intruso):
            for iid, _, _ in intrusos:
                if len(cobertos[iid]) != ronda:
                    continue
                opcoes = [(custo, did, destino, alvo)
                          for (i, destino, did), (custo, alvo) in tarefas.items()
                          if i == iid and did not in ocupados and destino not in cobertos[iid]]
                if not opcoes:
                    continue
                _, did, destino, alvo = min(opcoes)            # desempate determinístico (id, nó)
                plano[did] = alvo
                ocupados.add(did)
                cobertos[iid].add(destino)
        return plano

    def _destinos_previstos(self, sim, d, no):
        """Para onde é provável que o intruso vá: salas com bens próximas e a saída mais próxima."""
        salas = [s for s in sim.salas_bens if s not in d.salas_vazias]
        salas.sort(key=lambda s: (sim.distancia(no, s), s))
        saida = min(sim.saidas, key=lambda s: (sim.distancia(no, s), s))
        destinos = salas[:self.salas_previstas] + [saida]
        return list(dict.fromkeys(destinos))     # sem repetidos, pela mesma ordem

    def _ponto_intercecao(self, sim, pos_drone, v_drone, no_intruso, visto, destino):
        """(custo, nó): o primeiro nó do caminho do intruso até `destino` onde o drone chega antes dele."""
        atraso = sim.pulso - visto
        total = sim.distancia(no_intruso, destino)
        melhor = None
        for n in sorted(sim.g.nos):
            # n está num caminho mais curto do intruso até ao destino?
            if abs(sim.distancia(no_intruso, n) + sim.distancia(n, destino) - total) > 1e-6:
                continue
            t_intruso = sim.distancia(no_intruso, n) / VELOCIDADE_INTRUSO_MAXIMA - atraso
            t_drone = sim.distancia(pos_drone, n) / v_drone
            if t_drone <= t_intruso and (melhor is None or (t_intruso, n) < (melhor[0], melhor[1])):
                melhor = (t_intruso, n, t_drone)
        if melhor is not None:
            return melhor[2], melhor[1]
        # Não chega a tempo a nenhum ponto do caminho: emboscada no destino (penalizada)
        return PENALIDADE_ATRASADO + sim.distancia(pos_drone, destino) / v_drone, destino


def _nome_tipo(drone):
    """Chave do tipo de drone (como em Config.drones: 'misto', 'cacador', 'vigilante')."""
    from agentes import TIPOS_DRONE
    return next(k for k, t in TIPOS_DRONE.items() if t is drone.tipo)


ESTRATEGIAS = {
    "referencia": EstrategiaPerseguicaoDireta,
    "intercecao": EstrategiaIntercecao,
    "so_postos": lambda: EstrategiaIntercecao(usar_intercecao=False),
    "so_intercecao": lambda: EstrategiaIntercecao(usar_postos=False),
    "postos_teoricos": lambda: EstrategiaIntercecao(postos_otimizados=False),
    "postos_llm": lambda: EstrategiaIntercecao(postos_do_llm=True),
    "minimax": lambda: EstrategiaIntercecao(usar_minimax=True),
    "postos_iniciais": lambda: EstrategiaIntercecao(usar_intercecao=False, usar_postos=False),
}

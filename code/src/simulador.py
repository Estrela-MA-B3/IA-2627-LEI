"""Simulador dinâmico: drones contra intrusos num edifício cujas portas mudam.

A simulação avança pulso a pulso (1 pulso = 1 segundo). Em cada pulso:

    1. o ambiente muda (portas, barreiras, estações de recarga);
    2. entram os intrusos previstos para este pulso;
    3. os intrusos decidem e movem-se (exploram, roubam, fogem);
    4. deteção e capturas;
    5. os drones comunicam entre si (dentro do raio);
    6. a estratégia de coordenação escolhe um destino para cada drone;
    7. os drones decidem e movem-se (replaneiam se for preciso, recarregam, vigiam);
    8. deteção e capturas;
    9. verifica-se o fim da simulação.

As regras seguem o documento "Regras da simulação"; os valores estão em Config.
"""

import random
from dataclasses import dataclass, field

from agentes import (Drone, Intruso, MapaConhecido,
                     TIPOS_DRONE, PERFIS_INTRUSO, VELOCIDADES_INTRUSO)
from algorithms import (a_star_search, uniform_cost_search, heuristica_portas_abertas,
                        minimax_alpha_beta, consumo_bateria, INFINITO)
from grafo import PORTA, SALA_BENS, ENTRADA_SAIDA, ESTACAO_RECARGA


# ======================================================================
# Configuração (todos os parâmetros num só sítio, para as experiências)
# ======================================================================
@dataclass
class Config:
    max_pulsos: int = 180
    prob_mudar_porta: float = 0.10
    prob_mudar_barreira: float = 0.02
    prob_estacao_indisponivel: float = 0.01
    duracao_estacao_indisponivel: int = 30
    limiar_recarga: int = 15                 # %
    reserva_bateria: int = 5                 # % de folga na decisão de recarregar (imprevistos pelo caminho)
    raio_comunicacao: float = 15.0           # metros, medidos no grafo
    validade_info: int = 20                  # T_v: pulsos até uma porta "fechada" voltar a contar como aberta
    # Bateria: 1% por pulso a mover-se e 1% a cada 3 pulsos parado. Com estes valores um drone
    # que se mova sempre chega aos 15% por volta do pulso 85, e a recarga entra em jogo
    # dentro dos 180 pulsos da simulação (com 1% a cada 5 pulsos isso nunca acontecia).
    pulsos_por_porcento_mover: int = 1
    pulsos_por_porcento_vigiar: int = 3
    pulsos_captura: int = 1                  # a captura ocupa o drone durante 1 pulso
    # Heurística do A* dos drones: "portas_abertas", "tempo_relaxado" (dominante em pulsos),
    # "linha_reta" (precisa de coordenadas) ou "nula" (o A* fica igual ao Custo Uniforme).
    heuristica: str = "portas_abertas"
    detecao_adjacente: bool = False          # True: avistamento a 1 aresta aberta (captura só no mesmo nó)
    drones: list = field(default_factory=lambda: ["misto", "misto", "cacador", "vigilante"])
    # (pulso de entrada, perfil, velocidade)
    intrusos: list = field(default_factory=lambda: [(0, "ganancioso", "normal"),
                                                    (0, "cauteloso", "normal"),
                                                    (30, "ganancioso", "rapido")])


@dataclass
class Resultado:
    pulsos: int
    capturados: int
    fugidos: int
    ainda_dentro: int
    valor_roubado: float          # valor levado pelos intrusos que fugiram
    valor_recuperado: float       # valor que os intrusos capturados levavam
    drones_mortos: int
    custo_operacional: float
    replaneamentos: int
    nos_expandidos: int
    distancia_drones: float

    @property
    def taxa_captura(self):
        total = self.capturados + self.fugidos + self.ainda_dentro
        return self.capturados / total if total else 0.0


# ======================================================================
# Simulação
# ======================================================================
class Simulacao:
    def __init__(self, grafo, config=None, estrategia=None, seed=0, verbose=False):
        self.g = grafo
        self.cfg = config or Config()
        self.estrategia = estrategia or EstrategiaPerseguicaoDireta()
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.pulso = 0
        self.eventos = []

        self.portas = self.g.portas_e_barreiras()
        self.saidas = self.g.nos_do_tipo(ENTRADA_SAIDA)
        self.estacoes = self.g.nos_do_tipo(ESTACAO_RECARGA)
        self.indisponivel = {}                       # estação -> pulsos que faltam
        self.valor_total = sum(n.valor for n in self.g.nos.values() if n.tipo == SALA_BENS)
        # Lista FIXA das salas com bens, tirada da planta no início. Os drones conhecem a
        # planta, mas não sabem quais já foram roubadas: uma sala roubada passa a SALA no
        # grafo, por isso usar nos_do_tipo(SALA_BENS) durante a simulação era "batota".
        self.salas_bens = self.g.nos_do_tipo(SALA_BENS)
        self._dist = self._distancias_todos_pares()  # para o raio de comunicação e a heurística
        self._tempos = {}                            # velocidade -> tabela de tempos (heuristica="tempo_relaxado")

        self.drones = self._colocar_drones()
        self.intrusos = []
        self._por_entrar = sorted(self.cfg.intrusos, key=lambda x: x[0])

    # ------------------------------------------------------------------
    # Preparação
    # ------------------------------------------------------------------
    def _distancias_todos_pares(self):
        """Distância (m) do caminho mais curto entre todos os pares, com as portas abertas."""
        dist = {}
        for origem in self.g.nos:
            h = heuristica_portas_abertas(self.g, origem, 1.0)   # Dijkstra a partir de `origem`
            dist[origem] = {n: h(n) for n in self.g.nos}
        return dist

    def _colocar_drones(self):
        """Estado inicial: cada drone vai para a sala com bens com MENOS drones (empate: menor índice)."""
        salas = self.salas_bens or self.saidas
        contagem = {s: 0 for s in salas}
        drones = []
        for i, nome_tipo in enumerate(self.cfg.drones, start=1):
            tipo = TIPOS_DRONE[nome_tipo]
            sala = min(salas, key=lambda s: contagem[s])   # min devolve o primeiro em caso de empate
            contagem[sala] += 1
            drones.append(Drone(id=f"D{i}", no=sala, velocidade=tipo.velocidade, tipo=tipo, posto=sala))
        # O plano de colocação inicial é conhecido por todos (faz parte da missão)
        for d in drones:
            d.drones_conhecidos = {o.id: (o.no, 0, o.tipo.captura) for o in drones}
        return drones

    def log(self, texto, tipo="info"):
        """Regista um evento. tipo: entrada, roubo, fuga, captura, avistamento, recarga, morte, estacao, info."""
        self.eventos.append((self.pulso, tipo, texto))
        if self.verbose:
            print(f"[{self.pulso:3d}] {texto}")

    # ------------------------------------------------------------------
    # Ciclo principal
    # ------------------------------------------------------------------
    def correr(self):
        while not self.terminou():
            self.passo()
        return self.resultado()

    def terminou(self):
        if self.pulso >= self.cfg.max_pulsos:
            return True
        ninguem_por_entrar = not self._por_entrar
        nenhum_ativo = not any(i.ativo() for i in self.intrusos)
        return ninguem_por_entrar and nenhum_ativo and self.pulso > 0

    def passo(self):
        self._atualizar_ambiente()
        self._entrar_intrusos()
        for intruso in self.intrusos:
            if intruso.ativo():
                self._agir_intruso(intruso)
        self._detetar_e_capturar()
        self._comunicar()
        destinos = self.estrategia.atribuir(self)
        for drone in self.drones:
            if drone.vivo:
                self._agir_drone(drone, destinos.get(drone.id))
        self._detetar_e_capturar()
        self.pulso += 1

    # ------------------------------------------------------------------
    # 1. Ambiente
    # ------------------------------------------------------------------
    def _atualizar_ambiente(self):
        # Uma porta não fecha com alguém lá dentro (ou a sair dela). Quem vai a caminho
        # de uma porta pode encontrá-la fechada quando chega, e tem de voltar para trás.
        ocupados = {a.no for a in self._agentes_ativos()}
        for p in self.portas:
            no = self.g.nos[p]
            prob = self.cfg.prob_mudar_porta if no.tipo == PORTA else self.cfg.prob_mudar_barreira
            if self.rng.random() >= prob:
                continue
            if not no.aberto:
                self.g.definir_aberto(p, True)
            elif p not in ocupados:               # não se fecha uma porta com alguém lá dentro
                self.g.definir_aberto(p, False)
                if not self._existe_rota_de_fuga():
                    self.g.definir_aberto(p, True)   # garantia: há sempre caminho até uma saída

        for e in self.estacoes:
            if e in self.indisponivel:
                self.indisponivel[e] -= 1
                if self.indisponivel[e] <= 0:
                    del self.indisponivel[e]
                    self.g.nos[e].operacional = True
            elif self.rng.random() < self.cfg.prob_estacao_indisponivel:
                self.indisponivel[e] = self.cfg.duracao_estacao_indisponivel
                self.g.nos[e].operacional = False
                self.log(f"estação {e} fica indisponível", "estacao")

    def _existe_rota_de_fuga(self):
        """De qualquer nó acessível (estado REAL) existe caminho até uma saída?"""
        vistos = set(self.saidas)
        pilha = list(self.saidas)
        while pilha:
            no = pilha.pop()
            for v, _ in self.g.vizinhos(no):
                if v not in vistos and self.g.acessivel_real(v):
                    vistos.add(v)
                    pilha.append(v)
        return all(n in vistos for n in self.g.nos if self.g.acessivel_real(n))

    # ------------------------------------------------------------------
    # 2–3. Intrusos
    # ------------------------------------------------------------------
    def _entrar_intrusos(self):
        while self._por_entrar and self._por_entrar[0][0] <= self.pulso:
            _, perfil, vel = self._por_entrar.pop(0)
            entrada = self.rng.choice(self.saidas)
            p = PERFIS_INTRUSO[perfil]
            i = Intruso(id=f"I{len(self.intrusos) + 1}", no=entrada, velocidade=VELOCIDADES_INTRUSO[vel],
                        perfil=p, pulso_entrada=self.pulso)
            self._descobrir(i, entrada)
            self.intrusos.append(i)
            self.log(f"{i.id} ({perfil}, {vel}) entra por {entrada}", "entrada")

    def _descobrir(self, intruso, no):
        """Ao chegar a um nó, o intruso passa a conhecer esse nó e os vizinhos (M̂ cresce).

        Também vê o que há nesses nós NESTE momento: guarda o valor de cada sala com bens
        que vê. Esse valor não se atualiza sozinho: se outro intruso roubar a sala depois,
        este só o descobre quando lá voltar (ou passar ao lado).
        """
        intruso.visitados.add(no)
        vistos = [no] + [v for v, _ in self.g.vizinhos(no)]
        intruso.conhecidos.update(vistos)
        for n in vistos:
            if self.g.nos[n].tipo == SALA_BENS or n in intruso.valores_vistos:
                intruso.valores_vistos[n] = self.g.nos[n].valor

    def _agir_intruso(self, i):
        if i.em_transito():
            self._avancar(i)
            return

        # Atualiza o valor observado no nó atual (evita ficar preso se outro intruso já o roubou)
        if i.no in i.valores_vistos:
            i.valores_vistos[i.no] = self.g.nos[i.no].valor

        i.acao = "foge" if i.a_fugir else "explora"
        # Recolher bens (1 pulso)
        no = self.g.nos[i.no]
        if no.tipo == SALA_BENS and no.valor > 0 and not i.a_fugir and not i.objetivo_cumprido():
            i.acao = "rouba"
            i.q += self.g.recolher_bens(i.no)
            i.valores_vistos[i.no] = 0.0
            self.log(f"{i.id} rouba {i.no} (Q = {i.q:g} €)", "roubo")
            return

        # Já cumpriu o objetivo: fugir. (Se não houver mais nada para roubar no que conhece
        # nem nada por explorar, também foge: isso é decidido em _escolher_destino_intruso.)
        if i.objetivo_cumprido():
            i.a_fugir = True

        if i.a_fugir and i.no in self.saidas:
            i.estado = "fugiu"
            i.pulso_saida = self.pulso
            self.log(f"{i.id} foge por {i.no} com {i.q:g} €", "fuga")
            return

        # Perfil evasivo: se viu um drone recentemente, escolhe o próximo passo com Minimax (MIN) sobre M̂
        if i.perfil.usa_evasao and i.a_fugir:
            prox = self._evadir_com_minimax(i)
            if prox is not None and prox != i.no:
                i.destino = prox
                i.plano = [prox]
                self._avancar(i)
                return

        destino = self._escolher_destino_intruso(i)
        if destino is None:
            return
        if destino != i.destino or not i.plano:
            mapa = MapaConhecido(self.g, i.conhecidos)
            caminho, _, _ = uniform_cost_search(mapa, i.no, destino, i.velocidade,
                                                fechados=i.fechados_conhecidos(self.pulso, self.cfg.validade_info))
            i.destino = destino
            i.plano = caminho[1:] if caminho else []
        self._avancar(i)

    def _evadir_com_minimax(self, i):
        """Evasão adversarial do perfil evasivo usando apenas o mapa conhecido (M̂) e drones vistos."""
        recentes = [(visto, no) for no, visto in i.drones_vistos.values()
                    if no in i.conhecidos and self.pulso - visto < self.cfg.validade_info]
        if not recentes:
            return None
        _, pos_drone = max(recentes)
        mapa = MapaConhecido(self.g, i.conhecidos)
        saidas_conhecidas = [s for s in self.saidas if s in i.conhecidos]
        fechados = i.fechados_conhecidos(self.pulso, self.cfg.validade_info)
        jogada, _, _, _ = minimax_alpha_beta(
            mapa, pos_drone, i.no, saidas_conhecidas, dist=None,
            profundidade=3, maximizador=False, fechados=fechados)
        return jogada

    def _escolher_destino_intruso(self, i):
        """Exploração (o intruso só conhece M̂): fugir, roubar uma sala conhecida, ou explorar."""
        mapa = MapaConhecido(self.g, i.conhecidos)
        fechados = i.fechados_conhecidos(self.pulso, self.cfg.validade_info)

        def mais_proximo(candidatos):
            melhor, melhor_custo = None, INFINITO
            for c in candidatos:
                _, custo, _ = uniform_cost_search(mapa, i.no, c, i.velocidade, fechados=fechados)
                if custo is not None and custo < melhor_custo:
                    melhor, melhor_custo = c, custo
            return melhor

        if i.a_fugir:
            return mais_proximo([s for s in self.saidas if s in i.conhecidos])
        # sorted(): os conjuntos não têm ordem fixa; ordenar torna as simulações reprodutíveis
        # Só as salas onde VIU bens (o valor atual de uma sala longe não está à vista)
        salas = [n for n, valor in sorted(i.valores_vistos.items()) if valor > 0]
        if salas:
            return mais_proximo(salas)
        fronteira = [n for n in sorted(i.conhecidos) if n not in i.visitados and self.g.acessivel(n, fechados)]
        alvo = mais_proximo(fronteira)
        if alvo is None:                      # nada para explorar: desiste e foge
            i.a_fugir = True
            return mais_proximo([s for s in self.saidas if s in i.conhecidos])
        return alvo

    # ------------------------------------------------------------------
    # Movimento (comum a drones e intrusos)
    # ------------------------------------------------------------------
    def _avancar(self, agente):
        """Avança UM pulso no plano. Atravessar uma aresta demora ⌈tempo⌉ pulsos.

        A bateria do drone gasta-se em cada pulso de movimento (1% por pulso, por omissão).
        No fim de uma aresta o total gasto é ⌈tempo / pulsos_por_porcento⌉, o mesmo valor
        que a procura usa, por isso os planos continuam a bater certo com a simulação.

        Se a porta de destino fechar enquanto o agente atravessa a aresta, ele só o
        descobre quando lá chega: fica a saber que está fechada (F̂) e tem de VOLTAR
        para trás pela mesma aresta, o que gasta outra vez o mesmo tempo e bateria.
        """
        if not agente.em_transito():
            if not agente.plano:
                return False
            prox = agente.plano[0]
            if not self.g.acessivel_real(prox):          # está à frente da porta e vê-a fechada
                self._porta_fechada(agente, prox)
                return False
            agente.observar_porta(prox, True, self.pulso)   # vê-a aberta: F̂ volta a 1 para esta porta
            pulsos = max(1, self.g.tempo(agente.no, prox, agente.velocidade))
            agente.transito = (prox, pulsos)
            agente.pulsos_na_aresta = 0

        # Um pulso de movimento: gasta bateria (drones)
        if isinstance(agente, Drone):
            if agente.pulsos_na_aresta % self.cfg.pulsos_por_porcento_mover == 0:
                agente.bateria -= 1
            if agente.bateria <= 0:
                outro_lado = agente.regresso_de or agente.transito[0]
                agente.vivo = False
                agente.transito = None
                self.log(f"{agente.id} fica sem bateria entre {agente.no} e {outro_lado} e morre", "morte")
                return True
        agente.pulsos_na_aresta += 1

        prox, faltam = agente.transito
        faltam -= 1
        if faltam > 0:
            agente.transito = (prox, faltam)
            return True

        agente.transito = None
        if agente.regresso_de is not None:              # acabou de voltar para trás: está de novo na origem
            agente.distancia += self.g.distancia(agente.no, agente.regresso_de)
            agente.regresso_de = None
            return True
        if not self.g.acessivel_real(prox):              # fechou enquanto atravessava: tem de voltar
            agente.distancia += self.g.distancia(agente.no, prox)
            self._porta_fechada(agente, prox)
            agente.regresso_de = prox
            agente.transito = (agente.no, agente.pulsos_na_aresta)   # o mesmo caminho, de volta
            agente.pulsos_na_aresta = 0
            return True
        agente.distancia += self.g.distancia(agente.no, prox)
        agente.no = prox
        agente.plano.pop(0)
        if not isinstance(agente, Drone):
            self._descobrir(agente, prox)
        return True

    def _porta_fechada(self, agente, porta):
        """O agente descobre uma porta fechada: atualiza F̂ e obriga a replanear."""
        agente.observar_porta(porta, False, self.pulso)
        agente.plano = []

    # ------------------------------------------------------------------
    # 4/8. Deteção e captura (só no mesmo nó)
    # ------------------------------------------------------------------
    def _detetar_e_capturar(self):
        self._observacao_negativa()
        for i in self.intrusos:
            if not i.ativo() or i.em_transito():
                continue
            for d in self.drones:
                if not d.vivo or d.em_transito() or d.no != i.no:
                    continue
                if i.id not in d.intrusos_vistos or d.intrusos_vistos[i.id][0] != i.no:
                    if not d.tipo.captura:
                        self.log(f"{d.id} avista {i.id} em {i.no}", "avistamento")
                d.intrusos_vistos[i.id] = (i.no, self.pulso)
                # No máximo uma captura por drone em cada pulso (a captura ocupa-o esse pulso)
                # Um drone em modo de recarga não captura: vai a caminho da base ou está pousado,
                # e a bateria que lhe resta está contada para chegar à estação.
                if (d.tipo.captura and not d.a_recarregar and d.ocupado == 0
                        and d.ultima_captura != self.pulso):
                    i.estado = "capturado"
                    i.pulso_saida = self.pulso
                    d.ocupado = self.cfg.pulsos_captura            # a captura ocupa o drone 1 pulso
                    d.ultima_captura = self.pulso
                    for outro in self.drones:                      # quem está no nó vê a captura
                        if outro.vivo and not outro.em_transito() and outro.no == i.no:
                            outro.intrusos_capturados.add(i.id)
                    self.log(f"{d.id} captura {i.id} em {i.no} (levava {i.q:g} €)", "captura")
                    break
                i.drones_vistos[d.id] = (d.no, self.pulso)
                if i.perfil.foge_ao_ver_drone and not i.a_fugir:
                    i.a_fugir = True
                    i.plano = []
                    self.log(f"{i.id} vê {d.id} em {i.no} e foge", "avistamento")
        if not self.cfg.detecao_adjacente:
            return
        for i in self.intrusos:
            if not i.ativo() or i.em_transito() or not self.g.acessivel_real(i.no):
                continue
            for d in self.drones:
                if not d.vivo or d.em_transito() or d.no == i.no or not self.g.acessivel_real(d.no):
                    continue
                if i.no not in self.g.adj[d.no]:
                    continue
                if i.id not in d.intrusos_vistos or d.intrusos_vistos[i.id][0] != i.no:
                    self.log(f"{d.id} avista {i.id} em {i.no}", "avistamento")
                d.intrusos_vistos[i.id] = (i.no, self.pulso)
                i.drones_vistos[d.id] = (d.no, self.pulso)
                if i.perfil.foge_ao_ver_drone and not i.a_fugir:
                    i.a_fugir = True
                    i.plano = []
                    self.log(f"{i.id} vê {d.id} em {d.no} e foge", "avistamento")

    def _observacao_negativa(self):
        """Um drone que está no último sítio onde um intruso foi visto, e não o vê lá,
        fica a saber que ele JÁ NÃO ESTÁ ali: (None, pulso). Isto é uma observação nova,
        por isso também se propaga na comunicação e substitui o avistamento antigo.
        (Usa só o que o drone vê no próprio nó.)"""
        presentes = {(i.no, i.id) for i in self.intrusos if i.ativo() and not i.em_transito()}
        for d in self.drones:
            if not d.vivo or d.em_transito():
                continue
            visiveis = {d.no}
            if self.cfg.detecao_adjacente and self.g.acessivel_real(d.no):
                visiveis |= {v for v in self.g.adj[d.no] if self.g.acessivel_real(v)}
            for iid, (no, visto) in list(d.intrusos_vistos.items()):
                if no in visiveis and (no, iid) not in presentes and visto < self.pulso:
                    d.intrusos_vistos[iid] = (None, self.pulso)
            # Também vê se a sala onde está ainda tem os bens
            if d.no in self.salas_bens and self.g.nos[d.no].valor <= 0:
                d.salas_vazias[d.no] = self.pulso

    # ------------------------------------------------------------------
    # 5. Comunicação entre drones (dentro do raio)
    # ------------------------------------------------------------------
    def _comunicar(self):
        vivos = [d for d in self.drones if d.vivo]
        for d in vivos:                                   # cada drone sabe onde está e se está livre
            d.drones_conhecidos[d.id] = (d.no, self.pulso, d.tipo.captura and not d.a_recarregar)
        # Fotografia do estado antes da troca: comunicação síncrona (1 salto por pulso)
        # e simétrica, independente da ordem dos IDs dos drones.
        snap = {
            d.id: (dict(d.portas_vistas), dict(d.intrusos_vistos), set(d.intrusos_capturados),
                   dict(d.estacoes), dict(d.drones_conhecidos), dict(d.salas_vazias))
            for d in vivos
        }
        for a in vivos:
            for b in vivos:
                if a.id == b.id or self._dist[a.no][b.no] > self.cfg.raio_comunicacao:
                    continue
                portas, intrusos, capturados, estacoes, drones_c, vazias = snap[a.id]
                for porta, (aberta, visto) in portas.items():
                    b.observar_porta(porta, aberta, visto)
                for iid, (no, visto) in intrusos.items():
                    if visto > b.intrusos_vistos.get(iid, (None, -1))[1]:
                        b.intrusos_vistos[iid] = (no, visto)
                b.intrusos_capturados |= capturados
                for e, (operacional, visto) in estacoes.items():
                    if visto > b.estacoes.get(e, (True, -1))[1]:
                        b.estacoes[e] = (operacional, visto)
                for did, info in drones_c.items():
                    if info[1] > b.drones_conhecidos.get(did, (None, -1, False))[1]:
                        b.drones_conhecidos[did] = info
                for sala, visto in vazias.items():
                    b.salas_vazias[sala] = max(visto, b.salas_vazias.get(sala, -1))

    # ------------------------------------------------------------------
    # 7. Drones
    # ------------------------------------------------------------------
    def _agir_drone(self, d, destino):
        d.pulsos_ativo += 1
        if d.em_transito():
            self._avancar(d)
            return
        if d.ocupado > 0:                                   # a terminar uma captura
            d.ocupado -= 1
            d.acao = "captura"
            self._vigiar(d)
            return

        self._observar_estacao(d)
        estacao = self._precisa_de_recarregar(d)
        if estacao is not None:
            d.a_recarregar = True
            destino = estacao
        if d.a_recarregar and d.no in self.estacoes and self.g.nos[d.no].operacional:
            d.acao = "recarrega"
            d.bateria = min(100, d.bateria + 1)            # Carregar: +1% por pulso
            if d.bateria >= 100:
                d.a_recarregar = False
                self.log(f"{d.id} recarregado em {d.no}", "recarga")
            return

        if destino is None or destino == d.no:
            if d.a_recarregar:
                d.acao = "pousado à espera de estação"
                return                                      # pousado: não gasta bateria
            d.acao = "vigia"
            self._vigiar(d)
            return
        alvos = {no for no, _ in d.intrusos_vistos.values() if no is not None}
        if d.a_recarregar:
            d.acao = f"→ {destino} (recarga)"
        elif d.tipo.captura and destino in alvos:
            d.acao = f"persegue → {destino}"
        else:
            d.acao = f"→ {destino}"

        fechados = d.fechados_conhecidos(self.pulso, self.cfg.validade_info)
        plano_invalido = any(p in fechados for p in d.plano)
        if destino != d.destino or not d.plano or plano_invalido:
            chave_falha = (d.no, destino, frozenset(fechados))
            ja_falhou = (d.falha_plano is not None
                         and d.falha_plano[:3] == chave_falha
                         and d.bateria <= d.falha_plano[3])
            if not ja_falhou:
                h = self._heuristica(destino, d.velocidade)
                caminho, _, expandidos = a_star_search(self.g, d.no, destino, d.velocidade, h,
                                                       fechados=fechados, bateria=d.bateria,
                                                       pulsos_por_porcento=self.cfg.pulsos_por_porcento_mover)
                d.replaneamentos += 1
                d.nos_expandidos += expandidos
                d.destino = destino
                d.plano = caminho[1:] if caminho else []
                d.falha_plano = None if caminho else (*chave_falha, d.bateria)
        if d.plano:
            self._avancar(d)
        elif d.a_recarregar:
            # A caminho de recarregar mas sem caminho possível (portas fechadas): pousa e
            # espera sem gastar bateria, até as portas reabrirem ou a informação expirar.
            d.acao = "pousado: sem caminho"
        else:
            d.acao = "sem caminho: espera"
            self._vigiar(d)

    def _heuristica(self, destino, velocidade):
        """Função h(n) para o A*, conforme Config.heuristica. Todas são admissíveis e consistentes."""
        if self.cfg.heuristica == "nula":
            return lambda n: 0.0
        if self.cfg.heuristica == "linha_reta":
            if not self.g.tem_coordenadas():
                raise ValueError(f"A heurística em linha reta precisa de coordenadas; o mapa {self.g.nome!r} não as tem")
            return lambda n: self.g.distancia_em_linha_reta(n, destino) / velocidade
        if self.cfg.heuristica == "tempo_relaxado":
            tabela = self._tempos_todos_pares(velocidade)[destino]
            return lambda n: tabela[n]
        # "portas_abertas": lida da tabela de distâncias calculada no início (o Dijkstra do
        # problema relaxado fica pago uma vez por simulação, e não em cada replaneamento)
        return lambda n: self.distancia(n, destino) / velocidade

    def _tempos_todos_pares(self, velocidade):
        """Tempo mínimo em pulsos (todas as portas abertas) entre todos os pares, por velocidade."""
        if velocidade not in self._tempos:
            from algorithms import heuristica_tempo_relaxado
            tabela = {}
            for dest in self.g.nos:
                h = heuristica_tempo_relaxado(self.g, dest, velocidade)
                tabela[dest] = {n: h(n) for n in self.g.nos}
            self._tempos[velocidade] = tabela
        return self._tempos[velocidade]

    def _vigiar(self, d):
        """Vigiar: fica parado; gasta 1% a cada `pulsos_por_porcento_vigiar` pulsos (3, por omissão)."""
        d.pulsos_parado += 1
        if d.pulsos_parado % self.cfg.pulsos_por_porcento_vigiar == 0:
            d.bateria -= 1
            if d.bateria <= 0:
                d.vivo = False
                self.log(f"{d.id} fica sem bateria a vigiar {d.no} e morre", "morte")

    def _precisa_de_recarregar(self, d):
        """Devolve a estação para onde ir, se o drone tiver de recarregar; senão None.

        Regra: B <= 15%, ou a bateria está perto do que é preciso para chegar à estação
        operacional mais próxima. "Perto" tem uma margem que olha UM PASSO À FRENTE:
        o drone só continua se, depois de atravessar qualquer aresta que sai daqui,
        ainda conseguir voltar e chegar à estação. Como o caminho a partir do nó
        seguinte nunca custa mais do que voltar para trás e seguir daqui, basta
            B > gasto(aqui → estação) + 2 × (maior consumo de uma aresta que sai daqui) + reserva
        A reserva (5%, em Config) tem de ser pelo menos 1, porque chegar com 0% é morrer;
        o resto é folga para imprevistos (pairar uns pulsos, um desvio curto).
        Se nenhuma estação for alcançável com o que sabe das portas, usa uma estimativa
        otimista (com as portas que sabe fechadas abertas) e, se for caso disso, entra em
        modo de recarga e pousa até poder seguir.
        """
        if d.a_recarregar:
            estacao, _ = self._estacao_mais_proxima(d)
            if estacao is None and d.no in self.estacoes:
                return d.no                   # já está numa estação: espera aqui pousado que volte
            if estacao is None:               # sem caminho conhecido: mantém o destino (pousa à espera)
                estacao, _ = self._estacao_mais_proxima_de(d, self.estacoes, ignorar_fechados=True)
            return estacao
        estacao, gasto = self._estacao_mais_proxima(d)
        if estacao is None:
            # Nenhuma estação alcançável com o que sabe das portas. Não pode ignorar a bateria
            # (antes ficava a vigiar e a gastar até morrer): usa uma estimativa OTIMISTA, com as
            # portas que sabe fechadas abertas. Se tiver de ir recarregar, entra em modo de recarga;
            # como não tem caminho, pousa sem gastar bateria até uma porta reabrir.
            estacao, gasto = self._estacao_mais_proxima_de(d, self.estacoes, ignorar_fechados=True)
            if estacao is None:
                return None
        margem = 2 * self._maior_consumo_aqui(d) + self.cfg.reserva_bateria
        if d.bateria <= self.cfg.limiar_recarga or d.bateria <= gasto + margem:
            self.log(f"{d.id} vai recarregar a {estacao} (bateria {d.bateria}%)", "recarga")
            return estacao
        return None

    def _maior_consumo_aqui(self, d):
        return max((consumo_bateria(self.g.tempo(d.no, v, d.velocidade), self.cfg.pulsos_por_porcento_mover)
                    for v, _ in self.g.vizinhos(d.no)), default=0)

    def _estacao_mais_proxima(self, d):
        """(estação mais próxima, bateria necessária para lá chegar).

        Prefere as estações que o drone ACHA operacionais (o que viu ou lhe comunicaram).
        Se nenhuma dessas for alcançável, escolhe a mais próxima mesmo que a ache
        indisponível: o drone vai até lá e espera pousado que volte.
        """
        operacionais = self._estacao_mais_proxima_de(d, [e for e in self.estacoes if self._acha_operacional(d, e)])
        if operacionais[0] is not None:
            return operacionais
        return self._estacao_mais_proxima_de(d, self.estacoes)

    def _observar_estacao(self, d):
        """O drone só sabe o estado de uma estação quando está nela (observação local)."""
        if d.no in self.estacoes:
            d.estacoes[d.no] = (self.g.nos[d.no].operacional, self.pulso)

    def _acha_operacional(self, d, estacao):
        """A estação está operacional SEGUNDO O QUE O DRONE SABE (como F̂ para as portas).

        Sem informação, assume que está. Se a viu (ou soube que estava) indisponível, conta
        como indisponível durante `validade_info` pulsos; depois volta a contar como operacional.
        """
        info = d.estacoes.get(estacao)
        if info is None:
            return True
        operacional, visto = info
        return operacional or self.pulso - visto >= self.cfg.validade_info

    def _estacao_mais_proxima_de(self, d, estacoes, ignorar_fechados=False):
        melhor, melhor_gasto = None, INFINITO
        fechados = frozenset() if ignorar_fechados else d.fechados_conhecidos(self.pulso, self.cfg.validade_info)
        for e in estacoes:
            caminho, _, _ = uniform_cost_search(self.g, d.no, e, d.velocidade, fechados=fechados)
            if caminho is None:
                continue
            gasto = sum(consumo_bateria(self.g.tempo(a, b, d.velocidade), self.cfg.pulsos_por_porcento_mover)
                        for a, b in zip(caminho, caminho[1:]))
            if gasto < melhor_gasto:
                melhor, melhor_gasto = e, gasto
        return melhor, melhor_gasto

    # ------------------------------------------------------------------
    # Auxiliares e resultado
    # ------------------------------------------------------------------
    def distancia(self, a, b):
        """Distância (m) do caminho mais curto entre a e b na planta, com as portas abertas.

        É informação da planta (que os drones conhecem), não do estado atual das portas.
        """
        return self._dist[a][b]

    def _agentes_ativos(self):
        return [d for d in self.drones if d.vivo] + [i for i in self.intrusos if i.ativo()]

    def resultado(self):
        return Resultado(
            pulsos=self.pulso,
            capturados=sum(i.estado == "capturado" for i in self.intrusos),
            fugidos=sum(i.estado == "fugiu" for i in self.intrusos),
            ainda_dentro=sum(i.ativo() for i in self.intrusos) + len(self._por_entrar),
            valor_roubado=sum(i.q for i in self.intrusos if i.estado == "fugiu"),
            valor_recuperado=sum(i.q for i in self.intrusos if i.estado == "capturado"),
            drones_mortos=sum(not d.vivo for d in self.drones),
            # Um drone perdido conta como ativo até ao fim (o custo do equipamento não desaparece):
            # assim perder drones nunca faz o custo parecer mais baixo.
            custo_operacional=sum((d.pulsos_ativo if d.vivo else self.pulso) * d.tipo.custo_por_pulso
                                  for d in self.drones),
            replaneamentos=sum(d.replaneamentos for d in self.drones),
            nos_expandidos=sum(d.nos_expandidos for d in self.drones),
            distancia_drones=sum(d.distancia for d in self.drones),
        )


# ======================================================================
# Estratégia de coordenação de REFERÊNCIA (perseguição direta)
# ======================================================================
class EstrategiaPerseguicaoDireta:
    """Estratégia simples, que serve de base de comparação para a estratégia original.

    - Drones que capturam (caçador, misto): vão para a última posição conhecida do
      intruso mais próximo (informação com menos de `validade_info` pulsos).
    - Sem informação: os mistos e vigilantes ficam no posto a vigiar; os caçadores
      patrulham as salas com bens, uma de cada vez.
    """

    nome = "Perseguição direta"

    def __init__(self):
        self._patrulha = {}   # drone -> índice da próxima sala a patrulhar

    def atribuir(self, sim):
        destinos = {}
        for d in sim.drones:
            if not d.vivo:
                continue
            if d.tipo.captura:
                alvo = self._intruso_mais_proximo(sim, d)
                if alvo is not None:
                    destinos[d.id] = alvo
                    continue
            if d.tipo.vigia:
                destinos[d.id] = d.posto
            else:
                destinos[d.id] = self._proxima_patrulha(sim, d)
        return destinos

    def _intruso_mais_proximo(self, sim, d):
        # Só usa o que ESTE drone sabe: avistamentos recentes de intrusos que ele não
        # sabe estarem capturados (não consulta o estado real dos intrusos).
        candidatos = [no for iid, (no, visto) in sorted(d.intrusos_vistos.items())
                      if no is not None and iid not in d.intrusos_capturados
                      and sim.pulso - visto < sim.cfg.validade_info]
        if not candidatos:
            return None
        return min(candidatos, key=lambda no: sim.distancia(d.no, no))

    def _proxima_patrulha(self, sim, d):
        salas = sim.salas_bens or sim.saidas          # lista fixa (não "sabe" que salas foram roubadas)
        k = self._patrulha.get(d.id, 0)
        if d.no == salas[k % len(salas)]:
            k += 1
            self._patrulha[d.id] = k
        return salas[k % len(salas)]

"""Agentes da simulação: drones e intrusos.

Os agentes guardam o seu próprio estado (posição, bateria, o que sabem do mundo)
e a parte do movimento que está a decorrer. As DECISÕES (para onde ir) são tomadas
no simulador e na estratégia de coordenação.

Os valores dos tipos e perfis são parâmetros: podem ser mudados aqui ou variados nas
experiências. As velocidades seguem uma ideia simples: o caçador é o mais rápido mas o
mais caro; o vigilante é lento e barato (passa o tempo parado); o misto fica no meio.
"""

from dataclasses import dataclass, field


# ======================================================================
# Tipos de drone e perfis de intruso
# ======================================================================
@dataclass(frozen=True)
class TipoDrone:
    nome: str
    velocidade: float          # metros por pulso (= m/s, porque 1 pulso = 1 s)
    custo_por_pulso: float     # custo operacional por cada pulso em que está ativo
    vigia: bool                # pode vigiar (ficar num posto e comunicar o que vê)
    captura: bool              # pode capturar intrusos


TIPOS_DRONE = {
    "vigilante": TipoDrone("vigilante", velocidade=1.5, custo_por_pulso=1.0, vigia=True, captura=False),
    "cacador":   TipoDrone("caçador",   velocidade=3.0, custo_por_pulso=3.0, vigia=False, captura=True),
    "misto":     TipoDrone("misto",     velocidade=2.0, custo_por_pulso=2.0, vigia=True, captura=True),
}


@dataclass(frozen=True)
class PerfilIntruso:
    nome: str
    q_min: float | None          # ganancioso: valor (€) que quer roubar antes de fugir; cauteloso: None (basta Q > 0)
    foge_ao_ver_drone: bool      # cauteloso/evasivo: ao ver um drone, desiste e foge
    usa_evasao: bool = False     # evasivo: usa Minimax alfa-beta sobre M̂ para se afastar de drones vistos


# Q_min é um valor absoluto: o intruso não conhece o edifício, por isso não pode
# saber quanto vale tudo o que lá está.
PERFIS_INTRUSO = {
    "ganancioso": PerfilIntruso("ganancioso", q_min=1500.0, foge_ao_ver_drone=False),
    "cauteloso":  PerfilIntruso("cauteloso",  q_min=None,   foge_ao_ver_drone=True),
    "evasivo":    PerfilIntruso("evasivo",    q_min=600.0,  foge_ao_ver_drone=True, usa_evasao=True),
}

VELOCIDADES_INTRUSO = {"lento": 1.5, "normal": 2.0, "rapido": 2.5}


# ======================================================================
# Estado comum: posição e movimento ao longo das arestas
# ======================================================================
@dataclass
class Agente:
    id: str
    no: str                                   # nó onde está (ou de onde partiu, se em trânsito)
    velocidade: float
    transito: tuple | None = None             # (nó destino, pulsos que faltam) enquanto atravessa uma aresta
    pulsos_na_aresta: int = 0                 # pulsos já andados na aresta atual (para o consumo por pulso)
    regresso_de: str | None = None            # se está a voltar para trás: a porta que encontrou fechada
    plano: list = field(default_factory=list) # próximos nós do caminho planeado
    destino: str | None = None                # nó para onde o plano leva
    # F̂: porta/barreira -> (aberta?, pulso da observação). Guarda também as portas vistas ABERTAS:
    # assim, na comunicação, uma observação "fechada" mais antiga não apaga uma "aberta" mais recente.
    portas_vistas: dict = field(default_factory=dict)
    distancia: float = 0.0                    # metros percorridos
    acao: str = ""                            # o que está a fazer neste pulso (para a visualização)

    def em_transito(self):
        return self.transito is not None

    def fechados_conhecidos(self, pulso, validade):
        """F̂ com validade: portas cuja observação MAIS RECENTE foi "fechada", há menos de `validade` pulsos."""
        return {p for p, (aberta, visto) in self.portas_vistas.items()
                if not aberta and pulso - visto < validade}

    def observar_porta(self, porta, aberta, pulso):
        """Regista o que o agente viu numa porta (fica sempre a observação mais recente)."""
        if pulso >= self.portas_vistas.get(porta, (True, -1))[1]:
            self.portas_vistas[porta] = (aberta, pulso)


@dataclass
class Drone(Agente):
    tipo: TipoDrone = None
    bateria: int = 100
    vivo: bool = True
    posto: str | None = None                  # sala atribuída no início (Sv_menor)
    a_recarregar: bool = False
    estacoes: dict = field(default_factory=dict)  # estação -> (operacional?, pulso em que a viu); só o que observou
    # id intruso -> (nó, pulso). nó = None significa "fui ao último sítio onde estava e já lá não está".
    intrusos_vistos: dict = field(default_factory=dict)
    intrusos_capturados: set = field(default_factory=set)  # capturas que este drone conhece (vistas ou comunicadas)
    # Para a coordenação SEM central: o que este drone sabe dos outros drones e das salas.
    drones_conhecidos: dict = field(default_factory=dict)  # id drone -> (nó, pulso, disponível para capturar?)
    salas_vazias: dict = field(default_factory=dict)       # sala com bens que viu já roubada -> pulso
    ocupado: int = 0                          # pulsos que ainda faltam a uma ação em curso (ex.: capturar)
    ultima_captura: int = -1                  # pulso da última captura (no máximo uma captura por pulso)
    pulsos_parado: int = 0                    # para o consumo ao vigiar (1% a cada 3 pulsos, Config)
    pulsos_ativo: int = 0
    replaneamentos: int = 0
    nos_expandidos: int = 0
    falha_plano: tuple | None = None          # (no, destino, frozenset(fechados), bateria) da última falha


@dataclass
class Intruso(Agente):
    perfil: PerfilIntruso = None
    estado: str = "ativo"                     # ativo | capturado | fugiu
    q: float = 0.0                            # valor roubado (Q)
    conhecidos: set = field(default_factory=set)   # M̂: nós que já conhece
    valores_vistos: dict = field(default_factory=dict)  # sala -> valor que viu lá da última vez (não o atual)
    visitados: set = field(default_factory=set)
    a_fugir: bool = False
    pulso_entrada: int = 0
    pulso_saida: int | None = None
    drones_vistos: dict = field(default_factory=dict)  # id drone -> (nó, pulso) para evasão

    def ativo(self):
        return self.estado == "ativo"

    def objetivo_cumprido(self):
        """Estado final do intruso, segundo o perfil (formulação)."""
        if self.perfil.q_min is None:
            return self.q > 0
        return self.q >= self.perfil.q_min


class MapaConhecido:
    """Vista do grafo limitada ao que um intruso conhece (M̂).

    Tem a mesma interface que os algoritmos de procura usam (vizinhos, acessivel,
    tempo, nos), por isso o intruso pode planear com os mesmos algoritmos,
    mas só sobre a parte do mapa que já descobriu.
    """

    def __init__(self, grafo, conhecidos):
        self.grafo = grafo
        self.conhecidos = conhecidos

    @property
    def nos(self):
        return {n: self.grafo.nos[n] for n in sorted(self.conhecidos)}

    def vizinhos(self, no):
        return [(v, d) for v, d in self.grafo.vizinhos(no) if v in self.conhecidos]

    def acessivel(self, no, fechados_conhecidos=frozenset()):
        return self.grafo.acessivel(no, fechados_conhecidos)

    def tempo(self, a, b, velocidade):
        return self.grafo.tempo(a, b, velocidade)

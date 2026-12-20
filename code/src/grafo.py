"""Representação do edifício como grafo.

Segue a formulação do relatório:
- Todos os locais são nós: salas, corredores, portas e barreiras.
- As arestas são ligações entre nós e guardam a distância (em metros).
- A = conjunto das portas e barreiras, os únicos nós que abrem e fecham.
- F (estado real das portas) fica guardado em cada nó, no atributo `aberto`.
- F̂ (o que um agente sabe) NÃO fica no grafo: cada agente guarda o conjunto
  das portas/barreiras que sabe estarem fechadas. O grafo só responde à
  pergunta "este nó é acessível, dado o que este agente sabe?".
- O grafo é NÃO DIRIGIDO: cada aresta pode ser percorrida nos dois sentidos.
"""

import json
import math
import re
from dataclasses import dataclass

# Tipos de nó aceites no ficheiro do mapa
SALA = "sala"                        # S_i: sala sem bens
SALA_BENS = "sala_bens"              # Sv_j: sala com bens valiosos
ENTRADA_SAIDA = "entrada_saida"      # Ses_l: entrada e saída do complexo
ESTACAO_RECARGA = "estacao_recarga"  # R_k
CORREDOR = "corredor"
PORTA = "porta"
BARREIRA = "barreira"

TIPOS_VALIDOS = {SALA, SALA_BENS, ENTRADA_SAIDA, ESTACAO_RECARGA, CORREDOR, PORTA, BARREIRA}
TIPOS_QUE_ABREM_E_FECHAM = {PORTA, BARREIRA}  # o conjunto A da formulação


@dataclass
class No:
    """Um local do edifício."""
    id: str
    tipo: str
    valor: float = 0.0          # valor dos bens (só para salas com bens)
    aberto: bool = True         # F real (só faz sentido para portas e barreiras)
    operacional: bool = True    # só faz sentido para estações de recarga
    x: float | None = None      # coordenadas em metros (opcionais): usadas pela
    y: float | None = None      # heurística em linha reta e pela visualização

    def abre_e_fecha(self):
        """True se o nó pertence ao conjunto A (porta ou barreira)."""
        return self.tipo in TIPOS_QUE_ABREM_E_FECHAM


class Grafo:
    """Grafo não dirigido guardado como lista de adjacência."""

    def __init__(self, nome="mapa"):
        self.nome = nome
        self.nos = {}   # id -> No
        self.adj = {}   # id -> {id_vizinho: distância}

    # ------------------------------------------------------------------
    # Construção
    # ------------------------------------------------------------------
    def adicionar_no(self, no):
        if no.id in self.nos:
            raise ValueError(f"Nó repetido: {no.id}")
        if no.tipo not in TIPOS_VALIDOS:
            raise ValueError(f"Tipo de nó inválido em {no.id}: {no.tipo}")
        self.nos[no.id] = no
        self.adj[no.id] = {}

    def adicionar_aresta(self, origem, destino, distancia):
        for n in (origem, destino):
            if n not in self.nos:
                raise ValueError(f"Aresta {origem}-{destino} usa um nó que não existe: {n}")
        if origem == destino:
            raise ValueError(f"Aresta de um nó para si próprio (lacete): {origem}")
        if destino in self.adj[origem]:
            raise ValueError(f"Aresta repetida: {origem}-{destino}")
        if distancia <= 0:
            raise ValueError(f"Distância inválida na aresta {origem}-{destino}: {distancia}")
        reta = self.distancia_em_linha_reta(origem, destino)
        if reta is not None and distancia < reta - 1e-9:
            # Um corredor nunca pode ser mais curto do que a linha reta entre os seus extremos
            raise ValueError(f"Aresta {origem}-{destino} ({distancia} m) mais curta do que "
                             f"a linha reta entre os nós ({reta:.2f} m)")
        # Não dirigido: guardamos nos dois sentidos
        self.adj[origem][destino] = distancia
        self.adj[destino][origem] = distancia

    @classmethod
    def carregar(cls, caminho_ficheiro):
        """Lê um mapa de um ficheiro JSON (ver mapas/mapa_teste.json)."""
        with open(caminho_ficheiro, encoding="utf-8") as f:
            dados = json.load(f)

        grafo = cls(dados.get("nome", "mapa"))
        for n in dados["nos"]:
            grafo.adicionar_no(No(
                id=n["id"],
                tipo=n["tipo"],
                valor=n.get("valor", 0.0),
                aberto=n.get("aberto", True),
                operacional=n.get("operacional", True),
                x=n.get("x"),
                y=n.get("y"),
            ))
        for a in dados["arestas"]:
            grafo.adicionar_aresta(a["origem"], a["destino"], a["distancia"])
        grafo.validar()
        return grafo

    def validar(self):
        """Verifica que o mapa faz sentido para a simulação.

        - Tem pelo menos uma entrada/saída (os intrusos precisam de entrar e fugir).
        - É conexo com todas as portas abertas: qualquer nó chega a qualquer outro.
          (O enunciado garante sempre uma rota de evacuação; com portas fechadas,
          isso é responsabilidade do simulador, ao decidir que portas fecha.)
        """
        if not self.nos_do_tipo(ENTRADA_SAIDA):
            raise ValueError(f"O mapa {self.nome!r} não tem nenhuma entrada/saída")
        inicio = next(iter(self.nos))
        vistos = {inicio}
        pilha = [inicio]
        while pilha:
            for vizinho in self.adj[pilha.pop()]:
                if vizinho not in vistos:
                    vistos.add(vizinho)
                    pilha.append(vizinho)
        isolados = set(self.nos) - vistos
        if isolados:
            raise ValueError(f"O mapa {self.nome!r} não é conexo; nós inalcançáveis: {sorted(isolados)}")

    # ------------------------------------------------------------------
    # Consultas usadas pelos algoritmos de procura
    # ------------------------------------------------------------------
    def vizinhos(self, no_id):
        """Lista de (vizinho, distância) de um nó: os nós adjacentes."""
        return list(self.adj[no_id].items())

    def distancia(self, a, b):
        return self.adj[a][b]

    def tem_coordenadas(self):
        return all(n.x is not None and n.y is not None for n in self.nos.values())

    def distancia_em_linha_reta(self, a, b):
        """Distância euclidiana entre dois nós (None se algum não tiver coordenadas)."""
        na, nb = self.nos[a], self.nos[b]
        if None in (na.x, na.y, nb.x, nb.y):
            return None
        return math.hypot(na.x - nb.x, na.y - nb.y)

    def tempo(self, a, b, velocidade):
        """tempo(N_i, N_f) = ⌈distância / velocidade⌉, em pulsos inteiros.

        O tempo da simulação é discreto: atravessar uma aresta demora um número
        inteiro de pulsos. A procura usa este mesmo valor como custo, por isso o
        caminho "ótimo" da procura é também o mais rápido na simulação.
        (O 1e-9 evita que erros de vírgula flutuante, como 3.0000000001, subam um pulso.)
        """
        return math.ceil(self.adj[a][b] / velocidade - 1e-9)

    def acessivel(self, no_id, fechados_conhecidos=frozenset()):
        """acessível(n) segundo o que o AGENTE sabe (F̂).

        fechados_conhecidos: portas/barreiras que o agente sabe estarem fechadas.
        Um nó fora de A (sala, corredor...) é sempre acessível.
        """
        no = self.nos[no_id]
        if not no.abre_e_fecha():
            return True
        return no_id not in fechados_conhecidos

    def acessivel_real(self, no_id):
        """acessível(n) segundo o estado REAL das portas (F). Usado pelo simulador."""
        no = self.nos[no_id]
        return no.aberto if no.abre_e_fecha() else True

    # ------------------------------------------------------------------
    # Consultas usadas pelo simulador
    # ------------------------------------------------------------------
    def nos_do_tipo(self, tipo):
        """Ids dos nós de um tipo, ordenados pelo índice (Sv1 antes de Sv5)."""
        return sorted((n.id for n in self.nos.values() if n.tipo == tipo), key=_indice)

    def portas_e_barreiras(self):
        """O conjunto A da formulação."""
        return [n.id for n in self.nos.values() if n.abre_e_fecha()]

    def definir_aberto(self, no_id, aberto):
        """Muda o estado REAL de uma porta ou barreira."""
        no = self.nos[no_id]
        if not no.abre_e_fecha():
            raise ValueError(f"{no_id} não é porta nem barreira")
        no.aberto = aberto

    def recolher_bens(self, no_id):
        """Operador Recolher bens: a sala perde os bens e passa a sala sem bens.

        Devolve o valor recolhido (a somar a Q do intruso).
        """
        no = self.nos[no_id]
        if no.tipo != SALA_BENS:
            raise ValueError(f"{no_id} não tem bens")
        valor = no.valor
        no.valor = 0.0
        no.tipo = SALA
        return valor

    def __repr__(self):
        n_arestas = sum(len(v) for v in self.adj.values()) // 2
        return f"Grafo({self.nome!r}, {len(self.nos)} nós, {n_arestas} arestas)"


def _indice(no_id):
    """Extrai o número do fim de um id ('Sv12' -> 12) para ordenar."""
    m = re.search(r"(\d+)$", no_id)
    return (int(m.group(1)) if m else 0, no_id)

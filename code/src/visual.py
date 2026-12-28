"""Visualização da simulação no terminal (só biblioteca standard, com cores ANSI).

Três formas de mostrar uma simulação:
  - frame():   o mapa desenhado a partir das coordenadas dos nós, com os agentes,
               mais o estado dos drones, dos intrusos e os últimos eventos;
  - evento():  uma linha colorida por evento, para o registo;
  - resumo():  o quadro final com as métricas.

As cores desligam-se sozinhas quando a saída não é um terminal (por exemplo,
quando se redireciona para um ficheiro), ou com cores=False.
"""

import re
import shutil
import sys

from grafo import PORTA, BARREIRA, SALA_BENS, ENTRADA_SAIDA, ESTACAO_RECARGA, CORREDOR

# ----------------------------------------------------------------------
# Cores ANSI
# ----------------------------------------------------------------------
_ANSI = {
    "reset": "\033[0m", "negrito": "\033[1m", "tenue": "\033[2m",
    "vermelho": "\033[31m", "verde": "\033[32m", "amarelo": "\033[33m", "azul": "\033[34m",
    "magenta": "\033[35m", "ciano": "\033[36m", "branco": "\033[37m", "cinza": "\033[90m",
    "fundo_azul": "\033[44m", "fundo_vermelho": "\033[41m", "fundo_magenta": "\033[45m",
}

# Nomes a mostrar no ecrã. Os ids continuam os mesmos no código e nos mapas.
# As entradas/saídas do edifício servem para entrar E para sair, por isso têm nomes
# de "portais"; as salas com bens são as "Goodies"; as portas aparecem como "Porta1", ...
NOMES_ENTRADA_SAIDA = ["Neverland", "Matrix", "4th Dimension"]

ESTILO_EVENTO = {
    # tipo: (símbolo, cor). Só símbolos com 1 coluna de largura (o ⚡ ocupa 2 e desalinhava).
    "entrada": ("»", "amarelo"), "roubo": ("€", "amarelo"), "fuga": ("✗", "vermelho"),
    "captura": ("✓", "verde"), "avistamento": ("◉", "ciano"), "recarga": ("↻", "azul"),
    "morte": ("✝", "vermelho"), "estacao": ("!", "cinza"),
    "topologia": ("↕", "ciano"), "info": ("·", "cinza"),
}

EVENTOS_NO_PAINEL = 8   # quantos eventos (os mais recentes) cabem no painel da animação


class Visualizador:
    def __init__(self, sim, cores=None):
        self.sim = sim
        self.cores = sys.stdout.isatty() if cores is None else cores
        self.nomes = self._criar_nomes()
        ids = sorted(self.nomes, key=len, reverse=True)
        self._re_ids = re.compile(r"\b(" + "|".join(map(re.escape, ids)) + r")\b") if ids else None

    def _criar_nomes(self):
        """id do nó -> nome a mostrar (muda as entradas/saídas, as salas com bens e as portas)."""
        g = self.sim.g
        nomes = {}
        for k, no in enumerate(g.nos_do_tipo(ENTRADA_SAIDA)):
            nomes[no] = NOMES_ENTRADA_SAIDA[k] if k < len(NOMES_ENTRADA_SAIDA) else f"Portal {k + 1}"
        for no in g.nos:
            digitos = "".join(ch for ch in no if ch.isdigit())
            if g.nos[no].tipo == SALA_BENS:          # guardado no início: continua "Goodies" depois de roubada
                nomes[no] = "Goodies" + digitos
            elif g.nos[no].tipo == PORTA:
                nomes[no] = "Porta" + digitos
        return nomes

    def nome(self, no):
        return self.nomes.get(no, no)

    def traduzir(self, texto):
        """Troca os ids dos nós pelos nomes a mostrar (eventos, ações)."""
        return self._re_ids.sub(lambda m: self.nomes[m.group(1)], texto) if self._re_ids else texto

    def c(self, texto, *estilos):
        if not self.cores or not estilos:
            return texto
        return "".join(_ANSI[e] for e in estilos) + texto + _ANSI["reset"]

    # ------------------------------------------------------------------
    # Eventos e resumo
    # ------------------------------------------------------------------
    def evento(self, indice, pulso, tipo, texto):
        """Uma linha por evento:   nº   pulso   símbolo   texto

        indice: número de ordem do evento na simulação (1, 2, 3, ...).
        pulso:  instante em que aconteceu.
        Os eventos são guardados pela ordem em que acontecem, por isso o índice
        também respeita a ordem dentro do mesmo pulso.
        """
        simbolo, cor = ESTILO_EVENTO.get(tipo, ESTILO_EVENTO["info"])
        destaque = ("negrito",) if tipo in ("captura", "fuga", "morte") else ()
        return (self.c(f"{indice:>3}", "cinza") + "  " + self.c(f"t={pulso:<4}", "cinza")
                + self.c(simbolo, cor) + " " + self.c(self.traduzir(texto), cor, *destaque))

    def cabecalho_eventos(self):
        return self.c(" nº  pulso", "cinza")

    def lista_eventos(self):
        """Todos os eventos da simulação, numerados e por ordem (para o fim da animação)."""
        linhas = ["", "  " + self.c("REGISTO DE EVENTOS", "negrito")
                  + self.c(f"   {len(self.sim.eventos)} eventos", "cinza"),
                  "  " + self.cabecalho_eventos()]
        for k, e in enumerate(self.sim.eventos, start=1):
            linhas.append("  " + self.evento(k, *e))
        return "\n".join(linhas)

    def resumo(self, r):
        s = self.sim
        cor_taxa = "verde" if r.taxa_captura >= 0.75 else "amarelo" if r.taxa_captura >= 0.5 else "vermelho"
        linhas = [
            ("taxa de captura", self.c(f"{r.taxa_captura:.0%}", cor_taxa, "negrito"),
             f"{r.capturados} capturados · {r.fugidos} fugiram · {r.ainda_dentro} no edifício"),
            ("valor roubado", self.c(f"{r.valor_roubado:g} €", "negrito"),
             f"recuperado {r.valor_recuperado:g} €"),
            ("custo operacional", self.c(f"{r.custo_operacional:g}", "negrito"),
             f"distância percorrida {r.distancia_drones:g} m"),
            ("drones perdidos", self.c(f"{r.drones_mortos}", "negrito"), "sem bateria"),
            ("replaneamentos", self.c(f"{r.replaneamentos}", "negrito"),
             f"{r.nos_expandidos} nós expandidos pelo A*"),
        ]
        out = ["", "  " + self.c("RESULTADO", "negrito")
               + self.c(f"   {s.estrategia.nome} · {s.g.nome} · {r.pulsos} pulsos", "cinza"),
               "  " + self.c("─" * 64, "cinza")]
        for nome, valor, detalhe in linhas:
            out.append("  " + self.c(f"{nome:<20}", "cinza") + valor
                       + " " * max(1, 10 - _visivel(valor)) + self.c(detalhe, "cinza"))
        out.append("")
        return "\n".join(out)

    # ------------------------------------------------------------------
    # Frame completo: mapa à esquerda, painel à direita
    # (empilhados, se o terminal for estreito)
    # ------------------------------------------------------------------
    def frame(self, largura_terminal=None):
        if largura_terminal is None:
            largura_terminal = shutil.get_terminal_size((120, 40)).columns
        topo = self._cabecalho()
        mapa = self._mapa() if self.sim.g.tem_coordenadas() else []
        painel = self._painel()
        largura_mapa = max((_visivel(l) for l in mapa), default=0)

        if mapa and largura_mapa + 5 + 46 <= largura_terminal:
            linhas = []
            sep = self.c("│", "cinza")
            espaco = largura_terminal - largura_mapa - 6     # colunas que sobram para o painel
            for k in range(max(len(mapa), len(painel))):
                esq = mapa[k] if k < len(mapa) else ""
                dir_ = painel[k] if k < len(painel) else ""
                # Corta o que não cabe: uma linha que dá a volta ao ecrã desalinha o frame todo
                linhas.append(esq + " " * (largura_mapa - _visivel(esq)) + "  " + sep + "  "
                              + _cortar(dir_, espaco))
            corpo = linhas
        else:
            corpo = mapa + [""] + [_cortar(l, largura_terminal - 1) for l in painel]
        return "\n".join(topo + [""] + corpo + ["", self._legenda()])

    def _cabecalho(self):
        s = self.sim
        progresso = self._barra(s.pulso, s.cfg.max_pulsos, 24, "ciano")
        titulo = self.c("OMNIGUARD", "negrito") + self.c("  ·  simulação de interceção", "cinza")
        tempo = self.c("pulso ", "cinza") + self.c(f"{s.pulso:>3}", "negrito") + self.c(f" / {s.cfg.max_pulsos}", "cinza")
        contexto = self.c(f"  {s.g.nome} · {s.estrategia.nome} · seed {s.seed}", "cinza")
        return ["", "  " + titulo + "      " + tempo + "  " + progresso, contexto]

    # ---------------- mapa ----------------
    def _mapa(self):
        """Desenha o edifício a partir das coordenadas dos nós.

        Cada nó aparece com o seu nome (as salas entre parêntesis retos) e, na linha
        logo acima, uma etiqueta com os agentes que lá estão: D1 (drone, fundo azul)
        ou I1 (intruso, fundo vermelho). Quem vai a meio de um corredor aparece com a
        mesma etiqueta a meio da aresta.
        """
        g = self.sim.g
        xs = [n.x for n in g.nos.values()]
        ys = [n.y for n in g.nos.values()]
        xmin, ymax = min(xs), max(ys)
        escala_x, escala_y = 1.0, 0.5                # 1 coluna por metro, 1 linha a cada 2 metros
        margem = 9                                   # espaço para os nomes das entradas/saídas
        largura = int((max(xs) - xmin) * escala_x) + 2 * margem
        altura = int(round((ymax - min(ys)) * escala_y)) + 4

        def pos(no):
            n = g.nos[no]
            return int(round((ymax - n.y) * escala_y)) + 1, int(round((n.x - xmin) * escala_x)) + margem

        tela = [[(" ", ()) for _ in range(largura)] for _ in range(altura)]

        def escrever(l, col, texto, estilo, centrar=True):
            ini = col - len(texto) // 2 if centrar else col
            ini = max(0, min(largura - len(texto), ini))
            if 0 <= l < altura:
                for k, ch in enumerate(texto):
                    tela[l][ini + k] = (ch, estilo)

        # 1. Arestas: retas com traço fino, diagonais com pontos discretos
        for a in g.nos:
            for b, _ in g.vizinhos(a):
                if a >= b:
                    continue
                (la, ca), (lb, cb) = pos(a), pos(b)
                ch = "─" if la == lb else "│" if ca == cb else "·"
                for (l, col) in _linha((la, ca), (lb, cb)):
                    if 0 <= l < altura and 0 <= col < largura:
                        tela[l][col] = (ch, ("cinza",))

        # 2. Nós. As entradas/saídas aparecem como ◉, com o nome por baixo.
        for no in g.nos:
            l, col = pos(no)
            if g.nos[no].tipo == ENTRADA_SAIDA:
                escrever(l, col, "◉", ("magenta", "negrito"))
                escrever(l + 1, col, self.nome(no), ("magenta", "negrito"))
            else:
                escrever(l, col, self._rotulo_no(no), self._estilo_no(no))

        # 3. Agentes parados num nó: etiqueta na linha logo acima do nó
        etiquetas = {}
        for d in self.sim.drones:
            if d.vivo and not d.em_transito():
                etiquetas.setdefault(d.no, []).append((d.id, ("fundo_azul", "branco", "negrito")))
        for i in self.sim.intrusos:
            if i.ativo() and not i.em_transito():
                etiquetas.setdefault(i.no, []).append((i.id, ("fundo_vermelho", "branco", "negrito")))
        for no, agentes in etiquetas.items():
            l, col = pos(no)
            self._escrever_etiquetas(escrever, l - 1, col, agentes)

        # 4. Agentes a meio de um corredor: etiqueta a meio da aresta
        for agente, estilo in self._agentes_em_transito():
            (la, ca), (lb, cb) = pos(agente.no), pos(_outra_ponta(agente))
            l, col = (la + lb) // 2, (ca + cb) // 2
            if la == lb:
                l -= 1                               # aresta horizontal: por cima da linha
            self._escrever_etiquetas(escrever, l, col, [(agente.id, estilo)])

        return ["  " + "".join(self.c(ch, *est) if est else ch for ch, est in linha).rstrip()
                for linha in tela]

    def _escrever_etiquetas(self, escrever, l, col, agentes):
        textos = [f" {aid} " for aid, _ in agentes]
        total = sum(len(t) for t in textos) + len(textos) - 1
        x = col - total // 2
        for (aid, estilo), t in zip(agentes, textos):
            escrever(l, x, t, estilo, centrar=False)
            x += len(t) + 1

    def _rotulo_no(self, no_id):
        tipo = self.sim.g.nos[no_id].tipo
        if tipo == PORTA:
            return self.nome(no_id)
        if tipo in (BARREIRA, CORREDOR):
            return no_id
        return f"[{self.nome(no_id)}]"            # salas, goodies e estações de recarga

    def _estilo_no(self, no_id):
        n = self.sim.g.nos[no_id]
        if n.tipo in (PORTA, BARREIRA):
            return ("verde", "negrito") if n.aberto else ("vermelho", "negrito")
        if n.tipo == SALA_BENS and n.valor > 0:
            return ("amarelo", "negrito")
        if n.tipo == ESTACAO_RECARGA:
            return ("ciano", "negrito") if n.operacional else ("cinza",)
        if n.tipo == ENTRADA_SAIDA:
            return ("magenta", "negrito")
        return ("branco",)

    def _agentes_em_transito(self):
        for d in self.sim.drones:
            if d.vivo and d.em_transito():
                yield d, ("fundo_azul", "branco", "negrito")
        for i in self.sim.intrusos:
            if i.ativo() and i.em_transito():
                yield i, ("fundo_vermelho", "branco", "negrito")

    def _legenda(self):
        c = self.c
        return ("  " + c(" D1 ", "fundo_azul", "branco", "negrito") + c(" drone   ", "cinza")
                + c(" I1 ", "fundo_vermelho", "branco", "negrito") + c(" intruso   ", "cinza")
                + c("[Goodies]", "amarelo", "negrito") + c(" sala com bens   ", "cinza")
                + c("Porta", "verde", "negrito") + c(" aberta   ", "cinza")
                + c("Porta", "vermelho", "negrito") + c(" fechada   ", "cinza")
                + c("[R]", "ciano", "negrito") + c(" recarga   ", "cinza")
                + c("◉", "magenta", "negrito") + c(" entrada e saída", "cinza"))

    # ---------------- painel lateral ----------------
    def _painel(self):
        s = self.sim
        linhas = []

        # Resumo rápido
        ativos = sum(i.ativo() for i in s.intrusos)
        capt = sum(i.estado == "capturado" for i in s.intrusos)
        fug = sum(i.estado == "fugiu" for i in s.intrusos)
        linhas.append(self.c(f"{capt}", "verde", "negrito") + self.c(" capturados   ", "cinza")
                      + self.c(f"{fug}", "vermelho", "negrito") + self.c(" fugiram   ", "cinza")
                      + self.c(f"{ativos}", "amarelo", "negrito") + self.c(" no edifício", "cinza"))
        linhas.append("")

        # Drones
        linhas.append(self.c("DRONES", "negrito"))
        for d in s.drones:
            if not d.vivo:
                linhas.append(self.c(f"{d.id:<4}{d.tipo.nome:<10}✝ sem bateria", "cinza"))
                continue
            onde = self._onde(d)
            cor_bat = "verde" if d.bateria > 50 else "amarelo" if d.bateria > 15 else "vermelho"
            bateria = self._barra(d.bateria, 100, 8, cor_bat) + self.c(f" {d.bateria:>3}%", cor_bat)
            linhas.append(self.c(f"{d.id:<4}", "azul", "negrito") + self.c(f"{d.tipo.nome:<10}", "cinza")
                          + f"{onde:<17}" + bateria + "  " + self.c(self.traduzir(d.acao), "branco"))
        linhas.append("")

        # Intrusos
        linhas.append(self.c("INTRUSOS", "negrito"))
        if not s.intrusos:
            linhas.append(self.c("ainda nenhum", "cinza"))
        for i in s.intrusos:
            onde = self._onde(i)
            base = self.c(f"{i.id:<4}", "vermelho", "negrito") + self.c(f"{i.perfil.nome:<12}", "cinza")
            if i.estado == "capturado":
                linhas.append(base + self.c(f"✓ capturado em {self.nome(i.no)}", "verde"))
            elif i.estado == "fugiu":
                linhas.append(base + self.c(f"✗ fugiu pela {self.nome(i.no)} com {i.q:g} €", "vermelho"))
            else:
                q = self.c(f"{i.q:>5g} €", "amarelo" if i.q else "cinza")
                linhas.append(base + f"{onde:<17}" + q + "  "
                              + self.c(self.traduzir(i.acao or "entra"), "branco"))
        linhas.append("")

        # Portas fechadas
        fechadas = [self.nome(p) for p in sorted(p for p in s.portas if not s.g.nos[p].aberto)]
        linhas.append(self.c("FECHADAS  ", "negrito")
                      + (self.c("  ".join(fechadas), "vermelho") if fechadas else self.c("nenhuma", "cinza")))
        linhas.append("")

        # Eventos: os mais recentes, por ordem (o mais antigo em cima, o mais novo em baixo).
        # Ocupam sempre EVENTOS_NO_PAINEL linhas, para o painel não saltar de altura.
        total = len(s.eventos)
        inicio = max(0, total - EVENTOS_NO_PAINEL)
        info = f"  últimos {total - inicio} de {total}" if total > EVENTOS_NO_PAINEL else ""
        linhas.append(self.c("EVENTOS", "negrito") + self.c(info, "cinza"))
        linhas.append(self.cabecalho_eventos())
        if not total:
            linhas.append(self.c("      nada ainda", "cinza"))
        for k in range(inicio, total):
            linhas.append(self.evento(k + 1, *s.eventos[k]))
        linhas += [""] * (EVENTOS_NO_PAINEL - max(1, total - inicio))
        return linhas

    def _onde(self, agente):
        if agente.em_transito():
            if agente.regresso_de is not None:             # a voltar de uma porta fechada
                return f"{self.nome(agente.regresso_de)}›{self.nome(agente.no)}"
            return f"{self.nome(agente.no)}›{self.nome(agente.transito[0])}"
        return self.nome(agente.no)

    def _barra(self, valor, maximo, largura, cor):
        cheio = int(round(largura * max(0, min(valor, maximo)) / maximo))
        return self.c("━" * cheio, cor) + self.c("─" * (largura - cheio), "cinza")


def _outra_ponta(agente):
    """A outra ponta da aresta em que o agente está (a porta de onde volta, se estiver a voltar)."""
    return agente.regresso_de if agente.regresso_de is not None else agente.transito[0]


_RE_ANSI = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def _visivel(texto):
    """Largura do texto no ecrã, sem contar os códigos de cor."""
    return len(_RE_ANSI.sub("", texto))


def _cortar(texto, largura):
    """Corta o texto para caber em `largura` colunas, sem partir os códigos de cor."""
    if largura <= 0:
        return ""
    if _visivel(texto) <= largura:
        return texto
    out, vis, k = [], 0, 0
    while k < len(texto):
        m = _RE_ANSI.match(texto, k)
        if m:
            out.append(m.group())
            k = m.end()
            continue
        if vis >= largura - 1:
            break
        out.append(texto[k])
        vis += 1
        k += 1
    return "".join(out) + "…" + (_ANSI["reset"] if "\033" in texto else "")


def _linha(p0, p1):
    """Pontos de uma linha entre duas posições (l, c) da grelha, sem os extremos (Bresenham)."""
    (l0, c0), (l1, c1) = p0, p1
    pontos = []
    dl, dc = abs(l1 - l0), abs(c1 - c0)
    sl, sc = (1 if l1 > l0 else -1), (1 if c1 > c0 else -1)
    err = dc - dl
    l, c = l0, c0
    while (l, c) != (l1, c1):
        e2 = 2 * err
        if e2 > -dl:
            err -= dl
            c += sc
        if e2 < dc:
            err += dc
            l += sl
        if (l, c) != (l1, c1):
            pontos.append((l, c))
    return pontos

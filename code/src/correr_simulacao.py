"""Corre o simulador a partir da linha de comandos.

Exemplos (a partir da pasta code/):
    python3 src/correr_simulacao.py --animar             # animação no terminal, pulso a pulso
    python3 src/correr_simulacao.py --animar --pausa 1   # animação mais lenta (1 s por pulso)
    python3 src/correr_simulacao.py                      # registo de eventos + resultado
    python3 src/correr_simulacao.py --seed 7             # outra semente aleatória
    python3 src/correr_simulacao.py --corridas 100       # 100 simulações: média e desvio-padrão
    python3 src/correr_simulacao.py --mapa mapas/mapa_teste.json
    python3 src/correr_simulacao.py --estrategia referencia --corridas 100   # estratégia de referência
"""
import argparse
import os
import statistics
import sys
import time

from grafo import Grafo
from simulador import Simulacao, Config
from estrategias import ESTRATEGIAS
from visual import Visualizador

AQUI = os.path.dirname(os.path.abspath(__file__))
MAPA_POR_OMISSAO = os.path.join(AQUI, "..", "mapas", "mapa_edificio.json")

METRICAS = [
    ("taxa_captura", "Taxa de captura", "{:.0%}"),
    ("capturados", "Intrusos capturados", "{:.2f}"),
    ("fugidos", "Intrusos que fugiram", "{:.2f}"),
    ("valor_roubado", "Valor roubado (€)", "{:.0f}"),
    ("pulsos", "Duração (pulsos)", "{:.1f}"),
    ("custo_operacional", "Custo operacional", "{:.0f}"),
    ("drones_mortos", "Drones mortos", "{:.2f}"),
    ("replaneamentos", "Replaneamentos", "{:.1f}"),
    ("nos_expandidos", "Nós expandidos (A*)", "{:.0f}"),
    ("distancia_drones", "Distância dos drones (m)", "{:.0f}"),
]


def nova_simulacao(mapa, seed, estrategia="intercecao"):
    return Simulacao(Grafo.carregar(mapa), Config(), ESTRATEGIAS[estrategia](), seed=seed)


def animar(sim, vis, pausa):
    """Redesenha o ecrã no mesmo sítio em cada pulso.

    Usa o "ecrã alternativo" do terminal (como o `less` ou o `top`): a animação não
    se acumula no histórico, e no fim o terminal volta ao que estava.
    """
    ENTRAR, SAIR = "\033[?1049h\033[?25l", "\033[?25h\033[?1049l"   # ecrã alternativo + cursor
    INICIO, LIMPAR_RESTO = "\033[H", "\033[J"
    FIM_DA_LINHA = "\033[K"   # apaga o resto da linha: sem isto, uma linha mais curta do que
                              # a do frame anterior deixava restos do texto antigo no ecrã

    def desenhar():
        texto = vis.frame().replace("\n", FIM_DA_LINHA + "\n")
        print(INICIO + texto + FIM_DA_LINHA + LIMPAR_RESTO, end="", flush=True)

    print(ENTRAR, end="", flush=True)
    try:
        desenhar()
        time.sleep(pausa)
        while not sim.terminou():
            sim.passo()
            desenhar()
            time.sleep(pausa)
        time.sleep(max(pausa, 1.0))           # deixa ver o último pulso
    except KeyboardInterrupt:
        pass                                  # Ctrl+C termina a animação e mostra o resultado
    finally:
        print(SAIR, end="", flush=True)
    print(vis.frame())                        # o último ecrã fica no histórico do terminal
    print(vis.lista_eventos())                # e, por baixo, todos os eventos numerados
    return sim.resultado()


def registo(sim, vis):
    """Escreve os eventos à medida que acontecem, numerados e com o pulso."""
    print(vis.cabecalho_eventos())
    vistos = 0
    while not sim.terminou():
        sim.passo()
        for k in range(vistos, len(sim.eventos)):
            print(vis.evento(k + 1, *sim.eventos[k]))
        vistos = len(sim.eventos)
    return sim.resultado()


def main():
    p = argparse.ArgumentParser(description="Simulador de drones contra intrusos")
    p.add_argument("--mapa", default=MAPA_POR_OMISSAO)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--corridas", type=int, default=1)
    p.add_argument("--animar", action="store_true", help="mostra o mapa a mudar, pulso a pulso")
    p.add_argument("--pausa", type=float, default=0.5, help="segundos entre pulsos na animação (por omissão 0.5)")
    p.add_argument("--estrategia", default="intercecao", choices=sorted(ESTRATEGIAS),
                   help="estratégia de coordenação (por omissão: intercecao, a original)")
    p.add_argument("--sem-cor", action="store_true")
    args = p.parse_args()
    if args.corridas < 1:
        p.error("--corridas tem de ser pelo menos 1")
    if args.pausa < 0:
        p.error("--pausa não pode ser negativa")
    cores = False if args.sem_cor else None

    if args.corridas == 1:
        sim = nova_simulacao(args.mapa, args.seed, args.estrategia)
        vis = Visualizador(sim, cores=cores)
        r = animar(sim, vis, args.pausa) if args.animar else registo(sim, vis)
        print()
        print(vis.resumo(r))
        return

    sim0 = nova_simulacao(args.mapa, args.seed, args.estrategia)
    vis = Visualizador(sim0, cores=cores)
    resultados = []
    for s in range(args.seed, args.seed + args.corridas):
        resultados.append(nova_simulacao(args.mapa, s, args.estrategia).correr())
        if sys.stdout.isatty():
            print(f"\r  a simular... {len(resultados)}/{args.corridas}", end="", flush=True)
    if sys.stdout.isatty():
        print("\r" + " " * 40 + "\r", end="")
    print(vis.c(f"  {args.corridas} simulações", "negrito")
          + vis.c(f"  (seeds {args.seed}–{args.seed + args.corridas - 1}, estratégia: "
                  f"{sim0.estrategia.nome})", "cinza"))
    print(vis.c(f"  {'Métrica':<28}{'Média':>10}{'Desvio-padrão':>16}", "cinza"))
    for chave, nome, fmt in METRICAS:
        valores = [getattr(r, chave) for r in resultados]
        media = statistics.mean(valores)
        dp = statistics.stdev(valores) if len(valores) > 1 else 0.0
        print(f"  {nome:<28}{vis.c(fmt.format(media).rjust(10), 'negrito')}{fmt.format(dp):>16}")


if __name__ == "__main__":
    main()

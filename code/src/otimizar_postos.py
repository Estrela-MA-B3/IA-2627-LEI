"""Encontra os melhores postos para uma frota num mapa (procura local sobre o simulador).

Exemplos (a partir da pasta code/):
    python3 src/otimizar_postos.py                                    # frota por omissão
    python3 src/otimizar_postos.py --drones misto misto               # outra frota
    python3 src/otimizar_postos.py --mapa mapas/mapa_teste.json

Os postos ficam em resultados/postos_otimizados.json e a estratégia "Postos otimizados +
interceção" passa a usá-los automaticamente para esse mapa e essa frota.
"""
import argparse
import os
import time

from otimizacao import otimizar, avaliar, guardar_postos, guardar_historico, SEEDS_TREINO, SEEDS_TESTE
from simulador import Config

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    p = argparse.ArgumentParser(description="Otimização dos postos dos drones por hill climbing")
    p.add_argument("--mapa", default=os.path.join(AQUI, "..", "mapas", "mapa_edificio.json"))
    p.add_argument("--drones", nargs="+", default=Config().drones)
    args = p.parse_args()

    inicio = time.time()
    print(f"Frota {args.drones} no mapa {os.path.basename(args.mapa)}")
    print(f"Treino: seeds {SEEDS_TREINO.start}–{SEEDS_TREINO.stop - 1}; teste: seeds {SEEDS_TESTE.start}–{SEEDS_TESTE.stop - 1}")
    historico = []
    postos, f_treino = otimizar(args.mapa, args.drones, historico=historico)
    guardar_historico(args.mapa, args.drones, "Hill climbing (2 reinícios)", historico)
    f_teste = avaliar(args.mapa, args.drones, postos, SEEDS_TESTE)
    guardar_postos(args.mapa, args.drones, postos, f_treino, f_teste)
    print(f"\nMelhores postos: {postos}")
    print(f"f(treino) = {f_treino:.3f}   f(teste) = {f_teste:.3f}   ({time.time() - inicio:.0f} s)")


if __name__ == "__main__":
    main()

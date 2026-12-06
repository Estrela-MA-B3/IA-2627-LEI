r"""Gera mapas/mapa_edificio.json: um edifício com 30 nós e coordenadas.

As distâncias das arestas são a distância em linha reta arredondada para cima,
por isso nunca são mais curtas do que a linha reta (a heurística euclidiana
continua admissível).

Planta (y cresce para cima; distâncias em metros):

          N1 ------------- N2 ------------- N3            corredor norte
          |  \              |              /  |
         Sv1   S1          S2           Sv2   R1          salas norte
          |    |            |             |   |
         P1    |           P6            P2   |           portas norte
          |    |            |             |   |
 Ses1 -- C1 -- C2 -- C3 -- C4 -- B1 -- C5 -- C6 -- C7 -- Ses2   corredor principal
          |          |            |          |
         R2         P3           P4         B2            portas/barreira sul
           \         |            |          |
             ------ Sv3          S3 ------ Sv4            salas sul
                      \          /
                       -- C8 --
                           |
                          Ses3
"""
import json
import math
import os

NOS = {
    # id: (tipo, x, y, valor)
    "Ses1": ("entrada_saida", -8, 20, 0), "Ses2": ("entrada_saida", 68, 20, 0),
    "Ses3": ("entrada_saida", 30, -6, 0),
    "C1": ("corredor", 0, 20, 0), "C2": ("corredor", 10, 20, 0), "C3": ("corredor", 20, 20, 0),
    "C4": ("corredor", 30, 20, 0), "B1": ("barreira", 35, 20, 0), "C5": ("corredor", 40, 20, 0),
    "C6": ("corredor", 50, 20, 0), "C7": ("corredor", 60, 20, 0), "C8": ("corredor", 30, 2, 0),
    "N1": ("corredor", 10, 40, 0), "N2": ("corredor", 30, 40, 0), "N3": ("corredor", 50, 40, 0),
    "P1": ("porta", 10, 26, 0), "P6": ("porta", 30, 26, 0), "P2": ("porta", 40, 26, 0),
    "P3": ("porta", 20, 14, 0), "P4": ("porta", 40, 14, 0), "B2": ("barreira", 60, 14, 0),
    "Sv1": ("sala_bens", 10, 32, 400), "S1": ("sala", 20, 32, 0), "S2": ("sala", 30, 32, 0),
    "Sv2": ("sala_bens", 40, 32, 900), "R1": ("estacao_recarga", 50, 32, 0),
    "R2": ("estacao_recarga", 0, 8, 0), "Sv3": ("sala_bens", 20, 8, 600),
    "S3": ("sala", 40, 8, 0), "Sv4": ("sala_bens", 60, 8, 1500),
}

ARESTAS = [
    # corredor principal (a barreira B1 divide o edifício em dois)
    ("Ses1", "C1"), ("C1", "C2"), ("C2", "C3"), ("C3", "C4"), ("C4", "B1"), ("B1", "C5"),
    ("C5", "C6"), ("C6", "C7"), ("C7", "Ses2"),
    # lado norte
    ("C2", "P1"), ("P1", "Sv1"), ("C3", "S1"), ("C4", "P6"), ("P6", "S2"),
    ("C5", "P2"), ("P2", "Sv2"), ("C6", "R1"),
    ("Sv1", "N1"), ("S1", "N1"), ("N1", "N2"), ("S2", "N2"), ("N2", "N3"), ("Sv2", "N3"), ("R1", "N3"),
    # lado sul
    ("C1", "R2"), ("R2", "Sv3"), ("C3", "P3"), ("P3", "Sv3"), ("C5", "P4"), ("P4", "S3"),
    ("C7", "B2"), ("B2", "Sv4"), ("S3", "Sv4"), ("Sv3", "C8"), ("S3", "C8"), ("C8", "Ses3"),
]


def main():
    nos = []
    for nid, (tipo, x, y, valor) in NOS.items():
        n = {"id": nid, "tipo": tipo, "x": x, "y": y}
        if valor:
            n["valor"] = valor
        nos.append(n)
    arestas = []
    for a, b in ARESTAS:
        (_, xa, ya, _), (_, xb, yb, _) = NOS[a], NOS[b]
        arestas.append({"origem": a, "destino": b, "distancia": math.ceil(math.hypot(xa - xb, ya - yb))})
    destino = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "mapas", "mapa_edificio.json")
    with open(destino, "w", encoding="utf-8") as f:
        json.dump({"nome": "mapa_edificio", "nos": nos, "arestas": arestas}, f, indent=2, ensure_ascii=False)
    print(f"Gerado {destino}: {len(nos)} nós, {len(arestas)} arestas")


if __name__ == "__main__":
    main()

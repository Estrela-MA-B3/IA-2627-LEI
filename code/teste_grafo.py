"""Testes do módulo grafo com o mapa de teste. Correr com: python teste_grafo.py

Mapa (distâncias em metros):

    Ses1 --5-- C1 --4-- P1 --3-- Sv1(500€)
               |                  |
               8                  7
               |                  |
    Sv2 --3-- P2 --3-- C2         S1
   (1200€)             |          |
                       6          7
                       |          |
                       B1 --6---- C3 --5-- Ses2
                                  |
                                  4
                                  |
                                  R1
"""
import os

from grafo import Grafo, SALA, SALA_BENS, ENTRADA_SAIDA

AQUI = os.path.dirname(os.path.abspath(__file__))
g = Grafo.carregar(os.path.join(AQUI, "mapas", "mapa_teste.json"))
print(g)

# 1. Carregamento
assert len(g.nos) == 12
assert g.nos_do_tipo(ENTRADA_SAIDA) == ["Ses1", "Ses2"]
assert g.nos_do_tipo(SALA_BENS) == ["Sv1", "Sv2"]          # ordenadas pelo índice
assert sorted(g.portas_e_barreiras()) == ["B1", "P1", "P2"]  # o conjunto A

# 2. Não dirigido: a aresta existe nos dois sentidos
assert ("C1", 5) in g.vizinhos("Ses1")
assert ("Ses1", 5) in g.vizinhos("C1")
assert g.tempo("C1", "C2", velocidade=4) == 2.0

# 3. Acessibilidade segundo o que o agente sabe (F̂)
assert g.acessivel("P1")                               # não sabe nada: assume aberta
assert not g.acessivel("P1", fechados_conhecidos={"P1"})
assert g.acessivel("C1", fechados_conhecidos={"C1"})   # corredores nunca fecham

# 4. Estado real (F), usado pelo simulador
g.definir_aberto("P1", False)
assert not g.acessivel_real("P1")
assert g.acessivel("P1")      # o agente ainda não sabe que fechou!
g.definir_aberto("P1", True)

# 5. Recolher bens
assert g.recolher_bens("Sv1") == 500
assert g.nos["Sv1"].tipo == SALA and g.nos_do_tipo(SALA_BENS) == ["Sv2"]

# 6. Erros no ficheiro do mapa são detetados
from grafo import No
for erro in (lambda: g.adicionar_no(No("C1", "corredor")),
             lambda: g.adicionar_no(No("X1", "cozinha")),
             lambda: g.adicionar_aresta("C1", "NAO_EXISTE", 3),
             lambda: g.adicionar_aresta("C1", "C3", -2)):
    try:
        erro()
        raise AssertionError("devia ter dado erro")
    except ValueError as e:
        print("  erro detetado:", e)

print("Todos os testes passaram.")

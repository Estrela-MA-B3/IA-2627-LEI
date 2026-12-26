"""Procura de postos guiada por um LLM local (Ollama), avaliada pelo simulador.

Ciclo (o LLM é o "operador" que gera candidatos; o simulador é a função de avaliação):
    1. o LLM recebe o mapa, a frota e os postos já avaliados com o respetivo f;
    2. propõe um conjunto de postos novo (JSON);
    3. o simulador avalia-o nas seeds de TREINO (a mesma função f do hill climbing);
    4. repete N vezes; no fim, o melhor é avaliado nas seeds de TESTE.

Exemplos (a partir da pasta code/; precisa do Ollama a correr):
    python3 src/otimizar_postos_llm.py                       # 15 propostas, llama3.2:3b
    python3 src/otimizar_postos_llm.py --iteracoes 25
    python3 src/otimizar_postos_llm.py --analisar            # também pede ao LLM a análise dos resultados

Saídas: resultados/postos_llm.json, resultados/historico_otimizacao.csv (para o gráfico de
convergência) e, com --analisar, resultados/analise_llm.md.
"""
import argparse
import json
import os
import random
import time

from grafo import Grafo
from simulador import Simulacao, Config
from otimizacao import avaliar, vizinhos, guardar_historico, chave, SEEDS_TREINO, SEEDS_TESTE
from llm import ClienteOllama, ErroLLM, prompt_postos, validar_postos, analisar_resultados, MODELO

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(AQUI, "..", "resultados")
FICHEIRO_POSTOS_LLM = os.path.join(RES, "postos_llm.json")


def procura_llm(cliente, mapa, drones_cfg, iteracoes=15, tentativas=2, seeds=SEEDS_TREINO, registo=print):
    """Devolve (melhor_postos, melhor_f, historico, estatisticas)."""
    grafo = Grafo.carregar(mapa)
    sim = Simulacao(Grafo.carregar(mapa), Config(drones=list(drones_cfg)), seed=0)
    ids = [d.id for d in sim.drones]
    inicio = {d.id: d.posto for d in sim.drones}           # ponto de partida: os postos iniciais
    historico = [(inicio, avaliar(mapa, drones_cfg, inicio, seeds))]
    vistos = {json.dumps(inicio, sort_keys=True)}
    stats = {"propostas": 0, "invalidas": 0, "repetidas": 0, "recurso_aleatorio": 0}
    rng = random.Random(0)
    registo(f"  início {inicio}: f = {historico[0][1]:.3f}")

    for it in range(1, iteracoes + 1):
        postos, erro = None, None
        for _ in range(tentativas):
            resposta = cliente.pedir_json(prompt_postos(grafo, sim.drones, historico, erro))
            stats["propostas"] += 1
            postos, erro = validar_postos(resposta, grafo, ids)
            if postos is not None and json.dumps(postos, sort_keys=True) in vistos:
                stats["repetidas"] += 1      # válida, mas já avaliada (conta-se à parte)
                postos, erro = None, "esse conjunto já foi avaliado; propõe um diferente"
                continue
            if postos is not None:
                break
            stats["invalidas"] += 1
        if postos is None:
            # Recurso: um vizinho aleatório (não avaliado) do melhor até agora. Fica contado.
            stats["recurso_aleatorio"] += 1
            melhor = max(historico, key=lambda t: t[1])[0]
            opcoes = [v for v in vizinhos(grafo, melhor) if json.dumps(v, sort_keys=True) not in vistos]
            if not opcoes:
                break
            postos = rng.choice(opcoes)
        vistos.add(json.dumps(postos, sort_keys=True))
        f = avaliar(mapa, drones_cfg, postos, seeds)
        historico.append((postos, f))
        registo(f"  proposta {it}: {postos} -> f = {f:.3f}" + ("  (recurso aleatório)" if erro else ""))

    melhor_postos, melhor_f = max(historico, key=lambda t: t[1])
    return melhor_postos, melhor_f, historico, stats


def main():
    p = argparse.ArgumentParser(description="Procura de postos guiada por LLM (Ollama)")
    p.add_argument("--mapa", default=os.path.join(AQUI, "..", "mapas", "mapa_edificio.json"))
    p.add_argument("--drones", nargs="+", default=Config().drones)
    p.add_argument("--modelo", default=MODELO)
    p.add_argument("--iteracoes", type=int, default=15)
    p.add_argument("--analisar", action="store_true", help="pede também ao LLM a análise do resumo das experiências")
    p.add_argument("--so-analisar", action="store_true", help="gera apenas resultados/analise_llm.md sem voltar a otimizar")
    args = p.parse_args()

    cliente = ClienteOllama(modelo=args.modelo)
    if args.so_analisar:
        resumo = os.path.join(RES, "resumo_experiencias.md")
        if not os.path.exists(resumo):
            print("Para a análise, corre primeiro: python3 src/experiencias.py")
            return
        with open(resumo, encoding="utf-8") as fch:
            texto = analisar_resultados(cliente, fch.read())
        with open(os.path.join(RES, "analise_llm.md"), "w", encoding="utf-8") as fch:
            fch.write(f"# Análise dos resultados escrita pelo LLM ({args.modelo})\n\n"
                      "> Gerada automaticamente. TEM de ser verificada contra resumo_experiencias.md: "
                      "o modelo pode inventar ou interpretar mal números.\n\n" + texto)
        print(f"Análise do LLM em resultados/analise_llm.md ({cliente.segundos:.1f} s)")
        return
    inicio = time.time()
    print(f"Procura de postos com {args.modelo}: frota {args.drones}, {args.iteracoes} propostas")
    try:
        postos, f_treino, historico, stats = procura_llm(cliente, args.mapa, args.drones, args.iteracoes)
    except ErroLLM as e:
        print(f"ERRO: {e}")
        return
    f_teste = avaliar(args.mapa, args.drones, postos, SEEDS_TESTE)
    guardar_historico(args.mapa, args.drones, f"LLM ({args.modelo})", historico)

    dados = {}
    if os.path.exists(FICHEIRO_POSTOS_LLM):
        with open(FICHEIRO_POSTOS_LLM, encoding="utf-8") as fch:
            dados = json.load(fch)
    k = chave(Grafo.carregar(args.mapa).nome, args.drones)
    anterior = dados.get(k, {})
    chamadas = cliente.chamadas or anterior.get("chamadas_ao_modelo", 0)
    segundos = round(cliente.segundos, 1) if cliente.chamadas else anterior.get("segundos_no_modelo", 0.0)
    dados[k] = {
        "modelo": args.modelo, "postos": postos, "f_treino": round(f_treino, 4), "f_teste": round(f_teste, 4),
        "avaliacoes": len(historico), "chamadas_ao_modelo": chamadas,
        "segundos_no_modelo": segundos, **stats}
    os.makedirs(RES, exist_ok=True)
    with open(FICHEIRO_POSTOS_LLM, "w", encoding="utf-8") as fch:
        json.dump(dados, fch, indent=2, ensure_ascii=False, sort_keys=True)

    print(f"\nMelhores postos do LLM: {postos}")
    print(f"f(treino) = {f_treino:.3f}   f(teste) = {f_teste:.3f}")
    print(f"Respostas inválidas: {stats['invalidas']} de {stats['propostas']}; repetidas: {stats['repetidas']}; "
          f"recurso aleatório: {stats['recurso_aleatorio']}")
    print(f"Chamadas ao modelo: {cliente.chamadas} ({cliente.segundos:.0f} s); total {time.time() - inicio:.0f} s")

    if args.analisar:
        resumo = os.path.join(RES, "resumo_experiencias.md")
        if not os.path.exists(resumo):
            print("Para a análise, corre primeiro: python3 src/experiencias.py")
            return
        with open(resumo, encoding="utf-8") as fch:
            texto = analisar_resultados(cliente, fch.read())
        with open(os.path.join(RES, "analise_llm.md"), "w", encoding="utf-8") as fch:
            fch.write(f"# Análise dos resultados escrita pelo LLM ({args.modelo})\n\n"
                      "> Gerada automaticamente. TEM de ser verificada contra resumo_experiencias.md: "
                      "o modelo pode inventar ou interpretar mal números.\n\n" + texto)
        print("Análise do LLM em resultados/analise_llm.md (verificar antes de usar!)")


if __name__ == "__main__":
    main()

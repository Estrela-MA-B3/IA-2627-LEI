"""LLMs no projeto: um LLM local (Ollama) a DESCOBRIR soluções, avaliadas pelo simulador.

Usos:
  1. Procura de postos guiada por LLM (otimizar_postos_llm.py): o LLM propõe conjuntos de
     postos, o simulador avalia-os, e o resultado volta ao LLM na iteração seguinte.
     Compara-se com o hill climbing (mesma função de avaliação, mesmas seeds).
  2. Análise dos resultados (analisar_resultados): o LLM lê o resumo das experiências e
     escreve uma interpretação, que tem de ser verificada por nós (pode errar).

Cuidados, porque um LLM pequeno (llama3.2:3b) falha com facilidade:
  - resposta pedida em JSON (opção "format": "json" do Ollama) e SEMPRE validada;
  - temperatura 0 (a mesma pergunta dá a mesma resposta) e cache em disco: correr outra vez
    reproduz exatamente os mesmos resultados, sem voltar a chamar o modelo;
  - se a resposta for inválida, o erro é-lhe devolvido e tem mais uma tentativa;
  - contam-se as respostas inválidas e o tempo de cada chamada (métricas para o relatório).

Só usa a biblioteca standard (urllib). Precisa do Ollama a correr: `ollama serve`.
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
FICHEIRO_CACHE = os.path.join(AQUI, "..", "resultados", "cache_llm.json")
MODELO = "llama3.2:3b"
URL = "http://localhost:11434"


class ErroLLM(Exception):
    pass


class ClienteOllama:
    """Cliente mínimo da API do Ollama, com JSON forçado, temperatura 0 e cache."""

    def __init__(self, modelo=MODELO, url=URL, temperatura=0.0, cache=FICHEIRO_CACHE, timeout=120):
        self.modelo, self.url, self.temperatura, self.timeout = modelo, url, temperatura, timeout
        self.ficheiro_cache = cache
        self.cache = {}
        if cache and os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                self.cache = json.load(f)
        self.chamadas = 0          # chamadas reais ao modelo (as respostas da cache não contam)
        self.segundos = 0.0

    def _chave(self, prompt, formato_json, num_ctx=None):
        extra = f"|ctx={num_ctx}" if num_ctx else ""
        texto = f"{self.modelo}|{self.temperatura}|{formato_json}{extra}|{prompt}"
        return hashlib.sha256(texto.encode("utf-8")).hexdigest()

    def pedir(self, prompt, formato_json=True, timeout=None, max_tokens=None, num_ctx=None):
        """Envia o prompt e devolve o texto da resposta (da cache, se já foi feita esta pergunta).

        timeout: segundos de espera (respostas longas, num portátil sem GPU, demoram minutos).
        max_tokens: limite do tamanho da resposta (opção num_predict do Ollama).
        num_ctx: janela de contexto do modelo (evita truncagem em prompts longos)."""
        k = self._chave(prompt, formato_json, num_ctx)
        if k in self.cache:
            return self.cache[k]
        corpo = {"model": self.modelo, "prompt": prompt, "stream": False,
                 "options": {"temperature": self.temperatura, "seed": 0}}
        if max_tokens:
            corpo["options"]["num_predict"] = max_tokens
        if num_ctx:
            corpo["options"]["num_ctx"] = num_ctx
        if formato_json:
            corpo["format"] = "json"
        pedido = urllib.request.Request(f"{self.url}/api/generate", data=json.dumps(corpo).encode("utf-8"),
                                        headers={"Content-Type": "application/json"})
        inicio = time.time()
        try:
            with urllib.request.urlopen(pedido, timeout=timeout or self.timeout) as r:
                resposta = json.loads(r.read().decode("utf-8"))["response"]
        except (urllib.error.URLError, OSError) as e:
            raise ErroLLM(f"Não consegui falar com o Ollama em {self.url} ({e}). "
                          f"Está a correr? Experimenta: ollama serve  e  ollama pull {self.modelo}") from e
        self.chamadas += 1
        self.segundos += time.time() - inicio
        self.cache[k] = resposta
        self._guardar_cache()
        return resposta

    def pedir_json(self, prompt):
        """Como pedir(), mas devolve o JSON já interpretado (ou None se não for JSON válido)."""
        try:
            return json.loads(self.pedir(prompt, formato_json=True))
        except json.JSONDecodeError:
            return None

    def _guardar_cache(self):
        if not self.ficheiro_cache:
            return
        os.makedirs(os.path.dirname(self.ficheiro_cache), exist_ok=True)
        with open(self.ficheiro_cache, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=0)


class LLMFalso:
    """Substituto do LLM para os testes (não precisa do Ollama). Responde com uma função."""

    def __init__(self, responder):
        self.responder = responder
        self.chamadas, self.segundos, self.prompts = 0, 0.0, []

    def pedir(self, prompt, formato_json=True, timeout=None, max_tokens=None, num_ctx=None):
        self.chamadas += 1
        self.prompts.append(prompt)
        return self.responder(prompt)

    def pedir_json(self, prompt):
        try:
            return json.loads(self.pedir(prompt))
        except (json.JSONDecodeError, TypeError):
            return None


# ----------------------------------------------------------------------
# Prompts
# ----------------------------------------------------------------------
def descrever_mapa(grafo):
    """Descrição compacta do edifício em texto, para o LLM."""
    from grafo import ENTRADA_SAIDA, SALA_BENS, ESTACAO_RECARGA, PORTA, BARREIRA
    nomes = {ENTRADA_SAIDA: "entrada/saída", SALA_BENS: "sala com bens", ESTACAO_RECARGA: "estação de recarga",
             PORTA: "porta", BARREIRA: "barreira"}
    linhas = []
    for n in sorted(grafo.nos):
        no = grafo.nos[n]
        tipo = nomes.get(no.tipo, no.tipo)
        extra = f" ({no.valor:g} €)" if no.tipo == SALA_BENS else ""
        viz = ", ".join(f"{v} {d:g}m" for v, d in sorted(grafo.vizinhos(n)))
        linhas.append(f"- {n}: {tipo}{extra}; ligado a {viz}")
    return "\n".join(linhas)


def prompt_postos(grafo, drones, historico, erro=None, mostrar=8):
    """Prompt para propor postos. historico: lista de (postos, f) já avaliados."""
    frota = "\n".join(f"- {d.id}: {d.tipo.nome} ({'captura' if d.tipo.captura else 'só vigia, NÃO captura'})"
                      for d in drones)
    melhores = sorted(historico, key=lambda t: -t[1])[:mostrar]
    hist = "\n".join(f"- {json.dumps(p, sort_keys=True)} -> f = {v:.3f}" for p, v in melhores) or "- (nenhum ainda)"
    grafo_texto = descrever_mapa(grafo)
    exemplo = json.dumps({d.id: "NÓ" for d in drones}, ensure_ascii=False)
    texto = f"""És um planeador de segurança. Num edifício, drones ficam parados em POSTOS (nós do grafo) à espera de intrusos.
Um drone só apanha um intruso se ele passar pelo MESMO nó. Os intrusos entram e saem pelas entradas/saídas, não conhecem o edifício e procuram salas com bens.

EDIFÍCIO (nó: tipo; ligações com distância):
{grafo_texto}

FROTA:
{frota}

OBJETIVO: maximizar f = taxa de captura - fração do valor roubado (f entre -1 e 1; maior é melhor).

POSTOS JÁ AVALIADOS PELO SIMULADOR (os melhores primeiro):
{hist}

Propõe UM conjunto de postos NOVO (diferente dos já avaliados) que achas que terá f maior. Usa só nomes de nós que existem. Cada drone num nó diferente.
Responde APENAS com JSON no formato {exemplo}"""
    if erro:
        texto += f"\n\nATENÇÃO: a tua resposta anterior era inválida: {erro}. Corrige."
    return texto


def validar_postos(resposta, grafo, ids):
    """Devolve (postos, None) se a resposta for válida, senão (None, descrição do erro)."""
    if not isinstance(resposta, dict):
        return None, "não é um objeto JSON"
    # Os modelos pequenos às vezes embrulham a resposta: {"postos": {"D1": ...}}. Aceita-se.
    if not any(k in resposta for k in ids):
        interiores = [v for v in resposta.values() if isinstance(v, dict)]
        if len(interiores) == 1:
            resposta = interiores[0]
    postos = {k: v for k, v in resposta.items() if k in ids}
    if set(postos) != set(ids):
        return None, f"faltam drones: {sorted(set(ids) - set(postos))}"
    for d, n in postos.items():
        if not isinstance(n, str) or n not in grafo.nos:
            return None, f"o nó {n!r} de {d} não existe"
    if len(set(postos.values())) != len(postos):
        return None, "há drones no mesmo nó"
    return postos, None


def analisar_resultados(cliente, resumo_md):
    """Pede ao LLM uma interpretação do resumo das experiências (texto livre)."""
    prompt = ("És um analista de dados. Abaixo estão os resultados de experiências com drones de segurança "
              "(médias, intervalos de confiança a 95% e testes de Wilcoxon). Para cada hipótese (H1 a H5), diz "
              "em 2-3 frases em português de Portugal se os dados a confirmam, citando os números. Não inventes "
              "números que não estejam no texto.\n\n" + resumo_md)
    # Resposta em texto livre e longa: num portátil sem GPU pode demorar vários minutos
    return cliente.pedir(prompt, formato_json=False, timeout=900, max_tokens=900, num_ctx=8192)

"""Cliente MCP mínimo, escrito à mão: usa ferramentas de outros programas, por entrada e saída padrão.

Cada mensagem é um JSON por linha. Só fala a versão 2026-07-28 do protocolo, sem sessão: todo pedido leva a versão.
Protocolo: https://modelcontextprotocol.io/specification/2026-07-28
"""
import itertools
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
from contextlib import suppress
from pathlib import Path

import config

# Os únicos servidores que o agente inicia. Um servidor é um programa com acesso à sua máquina, fora dos bloqueios de
# pasta.py: só acrescente os que você confia. O nome aparece nas ferramentas: mcp__exemplo__somar.
SERVIDORES = {
    "exemplo": [sys.executable, str(Path(__file__).parent / "servidores_mcp" / "exemplo.py")],
}

VERSAO = "2026-07-28"
META = {
    "io.modelcontextprotocol/protocolVersion": VERSAO,
    "io.modelcontextprotocol/clientInfo": {"name": "agentes-do-zero", "version": "0.1.0"},
    "io.modelcontextprotocol/clientCapabilities": {},
}
# O servidor recebe só isto do ambiente: nem a LLM_API_KEY nem outros segredos que estejam nele.
AMBIENTE = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TZ", "TMPDIR")


class ErroMCP(RuntimeError):
    pass


class Servidor:
    def __init__(self, nome: str, argumentos: list[str]):
        self.nome, self.argumentos = nome, argumentos
        self.ids = itertools.count(1)
        self.processo: subprocess.Popen | None = None

    def iniciar(self) -> None:
        self.processo = subprocess.Popen(
            self.argumentos, env={k: os.environ[k] for k in AMBIENTE if k in os.environ}, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace",
            start_new_session=True)  # sessão própria: Ctrl+C no agente não derruba o servidor
        self.linhas: queue.SimpleQueue[str | None] = queue.SimpleQueue()
        # Ler numa thread é o que permite desistir de esperar.
        threading.Thread(target=self._ler, args=(self.processo.stdout, self.linhas), daemon=True).start()

    @staticmethod
    def _ler(saida, linhas: queue.SimpleQueue) -> None:
        with saida:
            for linha in saida:
                linhas.put(linha)
        linhas.put(None)  # o servidor encerrou

    def encerrar(self, espera: float = 2) -> None:
        processo, self.processo = self.processo, None
        if processo is None:
            return
        with suppress(OSError):
            processo.stdin.close()  # é assim que o protocolo pede para o servidor terminar
        try:
            processo.wait(timeout=espera)
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(processo.pid, signal.SIGKILL)
            processo.wait()

    def pedir(self, metodo: str, **parametros) -> dict:
        if self.processo is None or self.processo.poll() is not None:  # caiu ou foi encerrado: inicia de novo
            self.encerrar()
            self.iniciar()
        id_pedido = next(self.ids)
        pedido = {"jsonrpc": "2.0", "id": id_pedido, "method": metodo, "params": {**parametros, "_meta": META}}
        fim = time.monotonic() + config.TEMPO_LIMITE_MCP
        try:
            self.processo.stdin.write(json.dumps(pedido) + "\n")
            self.processo.stdin.flush()
            resposta = self._esperar(id_pedido, fim)
        except queue.Empty:
            self.encerrar(espera=0)
            raise ErroMCP(f"o servidor {self.nome} não respondeu em {config.TEMPO_LIMITE_MCP} segundos") from None
        except OSError:
            self.encerrar(espera=0)
            raise ErroMCP(f"o servidor {self.nome} encerrou sem responder") from None
        if "error" in resposta:
            raise ErroMCP(f"o servidor {self.nome} respondeu com erro: {resposta['error'].get('message')}")
        resultado = resposta["result"]
        if resultado.get("resultType", "complete") != "complete":
            raise ErroMCP(f"o servidor {self.nome} pediu informações que este agente não sabe fornecer")
        return resultado

    def _esperar(self, id_pedido: int, fim: float) -> dict:
        while True:
            linha = self.linhas.get(timeout=max(0, fim - time.monotonic()))
            if linha is None:
                raise OSError
            with suppress(ValueError):  # linha que não é JSON: fora do protocolo, ignora
                mensagem = json.loads(linha)
                # Ignora notificações e respostas atrasadas de pedidos interrompidos.
                if isinstance(mensagem, dict) and mensagem.get("id") == id_pedido:
                    return mensagem

    def listar(self) -> list[dict]:
        """Confere a versão e devolve as ferramentas do servidor."""
        try:
            descoberta = self.pedir("server/discover")
        except ErroMCP as erro:
            raise ErroMCP(f"{erro} (ele pode usar uma versão antiga do protocolo; este cliente só fala {VERSAO})") from None
        if VERSAO not in descoberta["supportedVersions"]:
            raise ErroMCP(f"o servidor {self.nome} não fala a versão {VERSAO} do protocolo")
        if "tools" not in descoberta["capabilities"]:
            return []
        pagina = self.pedir("tools/list")
        ferramentas = pagina["tools"]
        while pagina.get("nextCursor") and len(ferramentas) < config.MAX_FERRAMENTAS_MCP:
            pagina = self.pedir("tools/list", cursor=pagina["nextCursor"])
            ferramentas += pagina["tools"]
        return ferramentas[:config.MAX_FERRAMENTAS_MCP]

    def chamar(self, ferramenta: str, argumentos: dict) -> str:
        resultado = self.pedir("tools/call", name=ferramenta, arguments=argumentos)
        partes = [item["text"] if item["type"] == "text" else f"[conteúdo do tipo {item['type']} não suportado]"
                  for item in resultado["content"]]
        texto, limite = "\n".join(partes) or "(sem conteúdo)", config.MAX_CARACTERES_SAIDA
        if len(texto) > limite:
            texto = texto[:limite] + f"\n[... cortado em {limite} caracteres]"
        if resultado.get("isError"):
            raise ErroMCP(texto)
        return texto


def descrever(servidor: str, ferramenta: dict) -> dict:
    """Converte a ferramenta para o formato que o modelo recebe. Dá ValueError se ela não puder ser usada."""
    nome = f"mcp__{servidor}__{ferramenta['name']}"  # o prefixo impede que ela se passe por uma ferramenta nossa
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", nome):
        raise ValueError("nome não aceito pela API do modelo")
    descrita = {"type": "function", "function": {
        "name": nome, "description": f"[servidor MCP {servidor}] {ferramenta.get('description', '')}",
        "parameters": ferramenta["inputSchema"]}}
    if len(json.dumps(descrita)) > config.MAX_CARACTERES_FERRAMENTA_MCP:
        raise ValueError("descrição grande demais, e ela seria cobrada em toda chamada")
    return descrita

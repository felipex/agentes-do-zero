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
from typing import NamedTuple

import config

RAIZ = Path(__file__).parent


class Permitido(NamedTuple):
    comando: list[str]
    ferramentas: tuple[str, ...] | None  # as aceitas; o modelo não vê as outras. None = todas: só para servidores nossos
    fixos: dict = {}  # argumentos que o harness preenche e o modelo não vê nem muda
    limite: int | None = None  # caracteres de cada resultado. None = config.MAX_CARACTERES_SAIDA


# Os únicos servidores que o agente inicia. Um servidor é um programa com acesso à sua máquina, fora dos bloqueios de
# pasta.py: só acrescente os que você confia, com a versão fixa. O nome aparece nas ferramentas: mcp__exemplo__somar.
SERVIDORES = {
    "exemplo": Permitido([sys.executable, str(RAIZ / "servidores_mcp" / "exemplo.py")], None),
    "siorg_mcp": Permitido([sys.executable, str(RAIZ / "servidores_mcp" / "siorg_mcp.py")], None,
                           limite=100_000),  # cabe a AGU, com 1.222 unidades
    # Só leitura, e só neste repositório. O servidor também oferece commit, reset, merge e outras que alteram.
    "git": Permitido(["uvx", "mcp-server-git@2026.12.25", "--repository", str(RAIZ)],
                     ("git_log", "git_show", "git_diff", "git_diff_summary", "git_diff_unstaged",
                      "git_diff_staged"),
                     {"repo_path": str(RAIZ)}),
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
    def __init__(self, nome: str, permitido: Permitido):
        self.nome, self.permitido = nome, permitido
        self.ids = itertools.count(1)
        self.processo: subprocess.Popen | None = None

    def iniciar(self) -> None:
        self.processo = subprocess.Popen(
            self.permitido.comando, env={k: os.environ[k] for k in AMBIENTE if k in os.environ}, stdin=subprocess.PIPE,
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

    def completar(self, argumentos: dict) -> dict:
        return {**argumentos, **self.permitido.fixos}  # os fixos vêm depois: valem mesmo que o modelo envie outro valor

    def chamar(self, ferramenta: str, argumentos: dict) -> str:
        resultado = self.pedir("tools/call", name=ferramenta, arguments=self.completar(argumentos))
        partes = [item["text"] if item["type"] == "text" else f"[conteúdo do tipo {item['type']} não suportado]"
                  for item in resultado["content"]]
        texto, limite = "\n".join(partes) or "(sem conteúdo)", self.permitido.limite or config.MAX_CARACTERES_SAIDA
        if len(texto) > limite:
            texto = texto[:limite] + f"\n[... cortado em {limite} caracteres]"
        if resultado.get("isError"):
            raise ErroMCP(texto)
        return texto


def descrever(servidor: Servidor, ferramenta: dict) -> dict:
    """Converte a ferramenta para o formato que o modelo recebe. Dá ValueError se ela não puder ser usada."""
    nome = f"mcp__{servidor.nome}__{ferramenta['name']}"  # o prefixo impede que ela se passe por uma ferramenta nossa
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", nome):
        raise ValueError("nome não aceito pela API do modelo")
    fixos, esquema = servidor.permitido.fixos, dict(ferramenta["inputSchema"])
    if fixos:
        esquema["properties"] = {n: p for n, p in esquema.get("properties", {}).items() if n not in fixos}
        esquema["required"] = [n for n in esquema.get("required", []) if n not in fixos]
    descrita = {"type": "function", "function": {
        "name": nome, "description": f"[servidor MCP {servidor.nome}] {ferramenta.get('description', '')}",
        "parameters": esquema}}
    if len(json.dumps(descrita)) > config.MAX_CARACTERES_FERRAMENTA_MCP:
        raise ValueError("descrição grande demais, e ela seria cobrada em toda chamada")
    return descrita

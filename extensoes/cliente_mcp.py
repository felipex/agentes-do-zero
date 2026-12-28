"""Cliente MCP mínimo, escrito à mão: usa ferramentas de outros programas, locais ou na web.

Com um servidor local, cada mensagem é um JSON por linha, pela entrada e saída padrão (`Servidor`). Com um na web, cada
pedido é um POST (`ServidorWeb`), com uma chave se ele exigir; respostas aos poucos (SSE), login por OAuth e
x-mcp-header não são suportados. Só fala a versão 2026-07-28 do protocolo, sem sessão: todo pedido leva a versão.
Protocolo: https://modelcontextprotocol.io/specification/2026-07-28
Veja docs/10-cliente-mcp.md e, para a parte web, docs/11-servidor-mcp.md.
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
from http.client import HTTPException
from pathlib import Path
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import config

RAIZ = Path(__file__).parent.parent


class Permitido(NamedTuple):
    acesso: list[str] | str  # o comando que inicia um servidor local, ou o endereço de um que já está no ar
    ferramentas: tuple[str, ...] | None  # as aceitas; o modelo não vê as outras. None = todas: só para servidores nossos
    fixos: dict = {}  # argumentos que o harness preenche e o modelo não vê nem muda
    limite: int | None = None  # caracteres de cada resultado. None = config.MAX_CARACTERES_SAIDA
    confiavel: bool = False  # True: todas as ferramentas dele executam sem perguntar. Só para servidores feitos por você
    chave: str | None = None  # nome da variável de ambiente com a chave de um servidor web; nunca a chave em si


# Os únicos servidores que o agente usa. Um servidor local é um programa com acesso à sua máquina, fora dos bloqueios de
# seguranca/pasta.py; um na web recebe os argumentos que o modelo escrever. Só acrescente aqueles em que você confia, com
# a versão fixa, para que uma atualização não troque o programa sem você saber. O nome aparece nas ferramentas:
# mcp__exemplo__somar.
SERVIDORES = {
    "exemplo": Permitido([sys.executable, str(RAIZ / "servidores_mcp" / "exemplo.py")], None, confiavel=True),
    "siorg_mcp": Permitido("http://127.0.0.1:8765/mcp", None,  # abra antes: servidores_mcp/siorg_web.py
                           limite=100_000,  # cabe a AGU, com 1.222 unidades
                           confiavel=True, chave="SIORG_MCP_CHAVE"),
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
# Um servidor local recebe só isto do ambiente: nem a LLM_API_KEY nem outros segredos. Vale também para scripts de skills.
AMBIENTE = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TZ", "TMPDIR")


MAX_BYTES_WEB = 5_000_000  # de uma resposta; sem limite, um servidor poderia encher a memória


class ErroMCP(RuntimeError):
    pass


class SemAcesso(ErroMCP):
    """Fora do ar, chave recusada ou pedidos demais. Separado para `listar` não culpar a versão do protocolo."""


class Servidor:
    """Um servidor local: um programa que o agente inicia e encerra."""
    origem = "programa externo"

    def __init__(self, nome: str, permitido: Permitido):
        self.nome, self.permitido = nome, permitido
        self.ids = itertools.count(1)
        self.processo: subprocess.Popen | None = None

    def iniciar(self) -> None:
        self.processo = subprocess.Popen(
            self.permitido.acesso, env={k: os.environ[k] for k in AMBIENTE if k in os.environ}, stdin=subprocess.PIPE,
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

    def trocar(self, pedido: dict, fim: float) -> dict:
        """Envia o pedido e devolve a resposta. É a única parte que depende de como se fala com o servidor."""
        if self.processo is None or self.processo.poll() is not None:  # caiu ou foi encerrado: inicia de novo
            self.encerrar()
            self.iniciar()
        try:
            self.processo.stdin.write(json.dumps(pedido) + "\n")
            self.processo.stdin.flush()
            return self._esperar(pedido["id"], fim)
        except queue.Empty:
            self.encerrar(espera=0)
            raise ErroMCP(f"o servidor {self.nome} não respondeu em {config.TEMPO_LIMITE_MCP} segundos") from None
        except OSError:
            self.encerrar(espera=0)
            raise ErroMCP(f"o servidor {self.nome} encerrou sem responder") from None

    def pedir(self, metodo: str, **parametros) -> dict:
        pedido = {"jsonrpc": "2.0", "id": next(self.ids), "method": metodo, "params": {**parametros, "_meta": META}}
        resposta = self.trocar(pedido, time.monotonic() + config.TEMPO_LIMITE_MCP)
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
        except SemAcesso:
            raise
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


class SemRedirecionar(HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None  # vira erro: o pedido só vai para o endereço que está na lista


class ServidorWeb(Servidor):
    """Um servidor que já está no ar: o agente não o inicia nem encerra, só envia pedidos."""

    def __init__(self, nome: str, permitido: Permitido):
        super().__init__(nome, permitido)
        self.origem = f"na web: {permitido.acesso}"

    def trocar(self, pedido: dict, fim: float) -> dict:
        cabecalhos = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                      "MCP-Protocol-Version": VERSAO, "Mcp-Method": pedido["method"]}
        if pedido["method"] == "tools/call":
            cabecalhos["Mcp-Name"] = pedido["params"]["name"]  # `descrever` só aceita nomes que cabem num cabeçalho
        if self.permitido.chave:
            cabecalhos["Authorization"] = f"Bearer {self._ler_chave()}"
        envio = Request(self.permitido.acesso, json.dumps(pedido).encode(), cabecalhos)
        dados = b""
        try:
            try:
                resposta = build_opener(SemRedirecionar).open(envio, timeout=config.TEMPO_LIMITE_MCP)
            except HTTPError as erro:  # o corpo pode trazer um erro do protocolo, que explica melhor
                resposta = erro
            with resposta:
                while parte := resposta.read1(65_536):
                    dados += parte
                    if time.monotonic() > fim:  # o timeout acima vale para cada leitura, não para o total
                        raise TimeoutError
                    if len(dados) > MAX_BYTES_WEB:
                        raise ErroMCP(f"a resposta do servidor {self.nome} é grande demais")
        except (OSError, HTTPException) as erro:
            if isinstance(erro, TimeoutError) or isinstance(getattr(erro, "reason", None), TimeoutError):
                raise ErroMCP(f"o servidor {self.nome} não respondeu em {config.TEMPO_LIMITE_MCP} segundos") from None
            raise SemAcesso(f"o servidor {self.nome} não está no ar em {self.permitido.acesso}") from None
        if resposta.status in (401, 403):
            raise SemAcesso(f"o servidor {self.nome} recusou o acesso (HTTP {resposta.status}); confira a chave")
        if resposta.status == 429:
            espera = resposta.headers.get("Retry-After", "")
            quando = f"em {espera} segundos" if re.fullmatch(r"[0-9]{1,5}", espera) else "mais tarde"
            raise SemAcesso(f"o servidor {self.nome} recebeu pedidos demais; tente de novo {quando}")
        with suppress(ValueError, RecursionError):
            mensagem = json.loads(dados)
            if isinstance(mensagem, dict) and ("error" in mensagem or mensagem.get("id") == pedido["id"]):
                return mensagem
        raise ErroMCP(f"o servidor {self.nome} respondeu HTTP {resposta.status} num formato que este cliente não lê")

    def _ler_chave(self) -> str:
        chave = os.environ.get(self.permitido.chave, "")
        if not chave:
            raise SemAcesso(f"defina {self.permitido.chave} no ambiente (veja o README)")
        endereco = urlsplit(self.permitido.acesso)
        if endereco.scheme != "https" and endereco.hostname not in ("127.0.0.1", "localhost"):
            raise SemAcesso("a chave só pode ser enviada por https: sem ele, outros na rede poderiam lê-la")
        return chave


def abrir(nome: str, permitido: Permitido) -> Servidor:
    return (ServidorWeb if isinstance(permitido.acesso, str) else Servidor)(nome, permitido)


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

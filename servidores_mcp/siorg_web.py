"""Entrada web do siorg_mcp: fica sempre no ar e atende vários clientes por HTTP.

O protocolo e as ferramentas são os mesmos da entrada local: só muda como o pedido chega. Cada pedido é um POST em /mcp.
Só atende quem envia a chave: "Authorization: Bearer <chave>". Ela vem de SIORG_MCP_CHAVE, no ambiente.
Atende apenas este computador (127.0.0.1). Para publicar, falta HTTPS.
    uv run --env-file .env.siorg servidores_mcp/siorg_web.py          # Ctrl+C encerra
Protocolo: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http
Veja docs/11-servidor-mcp.md.
"""
import base64
import hmac
import json
import math
import os
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from siorg_mcp import responder

PORTA = 8765
CAMINHO = "/mcp"
MIN_CHAVE = 32  # caracteres; uma chave curta poderia ser descoberta por tentativas
MAX_POR_MINUTO = 60  # pedidos; o agente faz 2 ao abrir e 1 a cada consulta
MAX_BYTES = 100_000  # um pedido normal tem cerca de 300
# Código de erro do protocolo: status HTTP. Os outros erros respondem 200, com o erro no JSON.
STATUS = {-32700: 400, -32600: 400, -32020: 400, -32022: 400, -32601: 404}


def erro(codigo: int, mensagem: str, id_pedido=None) -> str:
    return json.dumps({"jsonrpc": "2.0", "id": id_pedido, "error": {"code": codigo, "message": mensagem}})


def decodificar(valor: str) -> str | None:
    """Nomes com acento chegam em base64, porque cabeçalhos HTTP só aceitam ASCII."""
    if valor.startswith("=?base64?") and valor.endswith("?="):
        try:
            return base64.b64decode(valor[9:-2], validate=True).decode()
        except ValueError:
            return None
    return valor


def conferir_cabecalhos(cabecalhos, corpo: str) -> str | None:
    """O protocolo repete dados do pedido em cabeçalhos e exige que sejam iguais aos do corpo. Devolve o erro, se houver."""
    try:
        pedido = json.loads(corpo)
        if "id" not in pedido:
            return None
        parametros = pedido.get("params", {})
        esperados = {"MCP-Protocol-Version": parametros.get("_meta", {}).get("io.modelcontextprotocol/protocolVersion"),
                     "Mcp-Method": pedido.get("method")}
        if pedido.get("method") == "tools/call":
            esperados["Mcp-Name"] = parametros.get("name")
    except (ValueError, RecursionError, TypeError, AttributeError):
        return None  # pedido malformado: `responder` explica o que há de errado
    for nome, esperado in esperados.items():
        recebido = cabecalhos.get(nome)
        if recebido is None or (decodificar(recebido) if nome == "Mcp-Name" else recebido) != esperado:
            return erro(-32020, f"O cabeçalho {nome} falta ou não corresponde ao pedido", pedido["id"])
    return None


class Limite:
    """No máximo `maximo` pedidos em qualquer intervalo de `janela` segundos."""

    def __init__(self, maximo: int, janela: float = 60):
        self.maximo, self.janela = maximo, janela
        self.aceitos: deque[float] = deque()  # quando cada um chegou
        self.trava = threading.Lock()  # cada pedido é atendido em uma thread

    def pedir(self) -> int:
        """0 se o pedido foi aceito; senão, quantos segundos esperar. Os recusados não contam."""
        with self.trava:
            agora = time.monotonic()
            while self.aceitos and self.aceitos[0] <= agora - self.janela:
                self.aceitos.popleft()
            if len(self.aceitos) >= self.maximo:
                return max(1, math.ceil(self.aceitos[0] + self.janela - agora))
            self.aceitos.append(agora)
            return 0


def descrever_chamada(corpo: str, resposta: str) -> str:
    """O que mostrar na tela: quem chamou, o que pediu e o que recebeu."""
    try:
        pedido = json.loads(corpo)
        parametros = pedido.get("params", {})
        cliente = parametros.get("_meta", {}).get("io.modelcontextprotocol/clientInfo", {}).get("name", "?")
        partes = [f"cliente={cliente!r}", repr(pedido.get("method"))]
        if pedido.get("method") == "tools/call":
            partes += [repr(parametros.get("name")), repr(parametros.get("arguments"))]
    except (ValueError, RecursionError, TypeError, AttributeError):
        partes = ["pedido malformado"]
    resposta = json.loads(resposta)
    if "error" in resposta:
        fim = f"erro: {resposta['error']['message']}"
    elif "content" in resposta["result"]:
        texto = resposta["result"]["content"][0]["text"]
        fim = f"{'erro' if resposta['result']['isError'] else 'ok'}: {texto.splitlines()[0]!r}"
    else:
        fim = "ok"
    # repr impede que quebras de linha e outros caracteres de controle do pedido criem linhas falsas na tela.
    return " ".join(parte[:200] for parte in partes) + f" -> {fim[:200]}"


class Entrada(BaseHTTPRequestHandler):
    timeout = 10  # segundos sem receber nada; sem isso, um cliente parado prenderia a conexão para sempre
    server_version, sys_version = "siorg_mcp", ""  # não informa a versão do Python

    def do_POST(self) -> None:
        inicio = time.monotonic()
        # Navegadores enviam Origin. Recusar todos impede que uma página aberta neste computador use o servidor.
        if self.headers.get("Origin") is not None:
            return self.enviar(403, erro(-32600, "Pedidos de páginas web não são aceitos"))
        if self.path != CAMINHO:
            return self.enviar(404)
        if not self.tem_acesso():  # antes de ler o corpo: de quem não tem a chave, não aproveita nada
            return self.enviar(401, erro(-32600, "Chave ausente ou inválida"))
        # Depois da chave: assim, quem não a tem não consegue gastar o limite de quem tem.
        if espera := self.server.limite.pedir():
            aviso = f"Limite de {self.server.limite.maximo} pedidos por minuto; tente de novo em {espera} segundos"
            return self.enviar(429, erro(-32000, aviso), {"Retry-After": str(espera)})
        if self.headers.get_content_type() != "application/json":
            return self.enviar(415, erro(-32600, "Use Content-Type: application/json"))
        tamanho = self.headers.get("Content-Length", "")
        if not (tamanho.isascii() and tamanho.isdigit()):
            return self.enviar(411, erro(-32600, "Falta o Content-Length"))
        if len(tamanho) > 9 or int(tamanho) > MAX_BYTES:
            return self.enviar(413, erro(-32600, "Pedido grande demais"))
        corpo = self.rfile.read(int(tamanho)).decode("utf-8", errors="replace")
        resposta = conferir_cabecalhos(self.headers, corpo) or responder(corpo)
        if resposta is None:  # notificação
            return self.enviar(202)
        self.detalhe = f"{descrever_chamada(corpo, resposta)} ({time.monotonic() - inicio:.1f} s)"
        self.enviar(STATUS.get(json.loads(resposta).get("error", {}).get("code"), 200), resposta)

    def do_GET(self) -> None:
        self.enviar(405)

    do_DELETE = do_GET

    def tem_acesso(self) -> bool:
        esquema, _, chave = self.headers.get("Authorization", "").partition(" ")
        # compare_digest leva o mesmo tempo com qualquer chave; == pararia na primeira letra errada e daria pistas.
        return esquema.lower() == "bearer" and hmac.compare_digest(chave.encode(), self.server.chave.encode())

    detalhe = ""

    def log_request(self, code="-", size="-") -> None:
        """Uma linha na tela por pedido atendido; quem chama é o próprio http.server."""
        print(f"{time.strftime('%H:%M:%S')} HTTP {int(code)} {self.detalhe or ascii(self.requestline)[:200]}", flush=True)

    def enviar(self, status: int, corpo: str = "", cabecalhos: dict[str, str] = {}) -> None:
        dados = corpo.encode()
        self.send_response(status)
        if dados:
            self.send_header("Content-Type", "application/json")
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        if status == 405:
            self.send_header("Allow", "POST")
        for nome, valor in cabecalhos.items():
            self.send_header(nome, valor)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)


def criar_servidor(chave: str, porta: int = PORTA) -> ThreadingHTTPServer:
    if len(chave) < MIN_CHAVE:  # sem chave, não abre: é melhor do que abrir para todos por engano
        raise ValueError(f"defina SIORG_MCP_CHAVE com pelo menos {MIN_CHAVE} caracteres (veja o README)")
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Entrada)  # atende cada pedido em uma thread
    servidor.chave, servidor.limite = chave, Limite(MAX_POR_MINUTO)
    return servidor


if __name__ == "__main__":
    try:
        servidor = criar_servidor(os.environ.get("SIORG_MCP_CHAVE", ""))
    except ValueError as falha:
        raise SystemExit(str(falha)) from None
    except OSError as falha:
        raise SystemExit(f"Não foi possível usar a porta {PORTA}: {falha.strerror}. O servidor já está aberto?") from None
    with servidor:
        print(f"siorg_mcp no ar em http://127.0.0.1:{PORTA}{CAMINHO} (Ctrl+C encerra)", flush=True)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nEncerrado.")

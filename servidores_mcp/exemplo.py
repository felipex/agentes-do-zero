"""Um servidor MCP mínimo, para ver o outro lado do protocolo. Não depende do resto do projeto.

Lê um pedido JSON por linha na entrada padrão e escreve uma resposta por linha na saída padrão. Nada mais pode ir para
a saída padrão; mensagens de depuração vão para sys.stderr.
Protocolo: https://modelcontextprotocol.io/specification/2026-07-28
Veja docs/10-cliente-mcp.md.
"""
import json
import sys
from datetime import datetime

VERSAO = "2026-07-28"
DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")


class ErroDoProtocolo(Exception):
    def __init__(self, codigo: int, mensagem: str, dados: dict | None = None):
        super().__init__(mensagem)
        self.resposta = {"code": codigo, "message": mensagem} | ({"data": dados} if dados else {})


def somar(argumentos: dict) -> str:
    a, b = argumentos.get("a"), argumentos.get("b")
    if type(a) not in (int, float) or type(b) not in (int, float):
        raise ValueError("a e b precisam ser números")
    return str(a + b)


def data_de_hoje(argumentos: dict) -> str:
    agora = datetime.now()
    return f"{agora:%d/%m/%Y}, {DIAS[agora.weekday()]}"


FERRAMENTAS = {
    "somar": (somar, "Soma dois números", {
        "type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}),
    "data_de_hoje": (data_de_hoje, "Devolve a data de hoje e o dia da semana", {
        "type": "object", "additionalProperties": False}),
}


def responder(metodo: str, parametros: dict) -> dict:
    pedida = parametros.get("_meta", {}).get("io.modelcontextprotocol/protocolVersion")
    if pedida != VERSAO:  # também é o caso dos clientes antigos, que começam com "initialize" e não enviam a versão aqui
        raise ErroDoProtocolo(-32022, f"Versão não suportada. Use {VERSAO}",
                              {"supported": [VERSAO], "requested": str(pedida)})
    if metodo == "server/discover":
        return {"supportedVersions": [VERSAO], "capabilities": {"tools": {}}, "ttlMs": 0, "cacheScope": "private"}
    if metodo == "tools/list":
        lista = [{"name": nome, "description": descricao, "inputSchema": esquema}
                 for nome, (_, descricao, esquema) in FERRAMENTAS.items()]
        return {"tools": lista, "ttlMs": 0, "cacheScope": "private"}
    if metodo == "tools/call":
        if parametros.get("name") not in FERRAMENTAS:
            raise ErroDoProtocolo(-32602, "Ferramenta desconhecida")
        funcao = FERRAMENTAS[parametros["name"]][0]
        try:
            texto, falhou = funcao(parametros.get("arguments", {})), False
        except ValueError as erro:  # erro da ferramenta, não do protocolo: o modelo lê e pode corrigir o pedido
            texto, falhou = str(erro), True
        return {"content": [{"type": "text", "text": texto}], "isError": falhou}
    raise ErroDoProtocolo(-32601, f"Método desconhecido: {metodo}")


def main() -> None:
    for linha in sys.stdin:  # termina quando o cliente fecha a entrada
        pedido = json.loads(linha)
        if "id" not in pedido:  # notificação: não tem resposta
            continue
        resposta = {"jsonrpc": "2.0", "id": pedido["id"]}
        try:
            resultado = responder(pedido["method"], pedido.get("params", {}))
            identidade = {"io.modelcontextprotocol/serverInfo": {"name": "exemplo", "version": "1.0.0"}}
            resposta["result"] = {"resultType": "complete", "_meta": identidade} | resultado
        except ErroDoProtocolo as erro:
            resposta["error"] = erro.resposta
        print(json.dumps(resposta), flush=True)


if __name__ == "__main__":
    main()

"""Servidor MCP siorg_mcp: oferece a lógica de siorg.py como ferramenta.

`responder` trata um pedido e não sabe como ele chegou. `main` é a entrada local: um JSON por linha na entrada padrão,
uma resposta por linha na saída padrão. A entrada web fica em siorg_web.py e usa o mesmo `responder`.
Protocolo: https://modelcontextprotocol.io/specification/2026-07-28
Veja docs/11-servidor-mcp.md.
"""
import json
import sys

from siorg import consultar_unidade, listar_unidades

VERSAO = "2026-07-28"
IDENTIDADE = {"io.modelcontextprotocol/serverInfo": {"name": "siorg_mcp", "version": "0.1.0"}}

ESQUEMA = {
    "type": "object",
    "properties": {"codigo": {"type": "string", "description": "Só algarismos, por exemplo: 122391"}},
    "required": ["codigo"],
    "additionalProperties": False,
}
# Nome: (função, descrição). A descrição é o que o modelo lê para decidir quando usar cada uma.
FERRAMENTAS = {
    "consultar_unidade": (
        consultar_unidade,
        "Devolve a sigla e o nome de uma unidade do governo federal, a partir do código dela no SIORG"),
    "listar_unidades": (
        listar_unidades,
        "Devolve todas as unidades de um órgão ou entidade do governo federal, a partir do código do órgão no SIORG: "
        "código, código da unidade superior (que mostra a hierarquia), sigla e nome. A lista pode ser longa: para saber só o nome do órgão, use consultar_unidade"),
}


class ErroDoProtocolo(Exception):
    def __init__(self, codigo: int, mensagem: str, dados: dict | None = None):
        super().__init__(mensagem)
        self.erro = {"code": codigo, "message": mensagem} | ({"data": dados} if dados else {})


def objeto(valor) -> dict:
    if not isinstance(valor, dict):
        raise ErroDoProtocolo(-32602, "Parâmetros inválidos")
    return valor


def executar(metodo: str, parametros: dict) -> dict:
    # 1. Os dois lados precisam falar a mesma versão do protocolo.
    pedida = objeto(parametros.get("_meta", {})).get("io.modelcontextprotocol/protocolVersion")
    if pedida != VERSAO:
        raise ErroDoProtocolo(-32022, f"Versão não suportada. Use {VERSAO}",
                              {"supported": [VERSAO], "requested": str(pedida)})
    # 2. "O que você sabe fazer?"
    if metodo == "server/discover":
        return {"supportedVersions": [VERSAO], "capabilities": {"tools": {}}, "ttlMs": 0, "cacheScope": "private"}
    # 3. "Quais são as ferramentas?"
    if metodo == "tools/list":
        lista = [{"name": nome, "description": descricao, "inputSchema": ESQUEMA}
                 for nome, (_, descricao) in FERRAMENTAS.items()]
        return {"tools": lista, "ttlMs": 0, "cacheScope": "private"}
    # 4. "Use esta ferramenta."
    if metodo == "tools/call":
        nome = parametros.get("name")
        if not isinstance(nome, str) or nome not in FERRAMENTAS:
            raise ErroDoProtocolo(-32602, "Ferramenta desconhecida")
        funcao = FERRAMENTAS[nome][0]
        try:
            texto, falhou = funcao(objeto(parametros.get("arguments", {})).get("codigo")), False
        except (ValueError, RuntimeError) as erro:  # erro da ferramenta, não do protocolo: o modelo lê e pode corrigir
            texto, falhou = str(erro), True
        return {"content": [{"type": "text", "text": texto}], "isError": falhou}
    raise ErroDoProtocolo(-32601, "Método desconhecido")


def responder(mensagem: str) -> str | None:
    """Recebe o JSON de um pedido e devolve o da resposta, ou None se ele não pede resposta."""
    id_pedido = None
    try:
        try:
            pedido = json.loads(mensagem)
        except (ValueError, RecursionError):
            raise ErroDoProtocolo(-32700, "O pedido não é um JSON válido") from None
        if not isinstance(pedido, dict) or not isinstance(pedido.get("method"), str):
            raise ErroDoProtocolo(-32600, "Pedido inválido")
        if "id" not in pedido:  # notificação
            return None
        if type(pedido["id"]) not in (str, int):
            raise ErroDoProtocolo(-32600, "Pedido inválido")
        id_pedido = pedido["id"]
        resultado = executar(pedido["method"], objeto(pedido.get("params", {})))
        resposta = {"result": {"resultType": "complete", "_meta": IDENTIDADE} | resultado}
    except ErroDoProtocolo as erro:
        resposta = {"error": erro.erro}
    return json.dumps({"jsonrpc": "2.0", "id": id_pedido} | resposta)


def main() -> None:
    for linha in sys.stdin:  # termina quando o cliente fecha a entrada
        resposta = responder(linha)
        if resposta is not None:
            print(resposta, flush=True)


if __name__ == "__main__":
    main()

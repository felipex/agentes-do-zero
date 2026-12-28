import json
import subprocess
import sys

import pytest

import cliente_mcp
import ferramentas

SIORG = cliente_mcp.SERVIDORES["siorg_mcp"]
CONSULTAR = "mcp__siorg_mcp__consultar_codigo"
META = {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}


def enviar(*linhas):
    """Fala direto com o servidor, sem o nosso cliente."""
    entrada = "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in linhas)
    r = subprocess.run(SIORG.comando, input=entrada, capture_output=True, text=True, timeout=15)
    assert r.returncode == 0, r.stderr
    return [json.loads(linha) for linha in r.stdout.splitlines()]


def pedido(metodo, **parametros):
    return {"jsonrpc": "2.0", "id": 7, "method": metodo, "params": parametros | META}


@pytest.fixture
def siorg(monkeypatch, pasta, responder):
    monkeypatch.setattr(cliente_mcp, "SERVIDORES", {"siorg_mcp": SIORG})
    ferramentas.conectar_mcp()
    responder("s")
    yield
    ferramentas.desconectar_mcp()


def test_o_agente_consulta_um_codigo(siorg, chamar):
    assert chamar(CONSULTAR, {"codigo": "123"}) == "Resposta provisória para o código 123"


@pytest.mark.parametrize("argumentos", [
    {}, {"codigo": ""}, {"codigo": 123}, {"codigo": None}, {"codigo": "12a"}, {"codigo": "../x"}, {"codigo": "1\n"},
    {"codigo": "1" * 11}, {"codigo": "٣"},
])
def test_codigo_invalido(siorg, chamar, argumentos):
    assert chamar(CONSULTAR, argumentos) == "Erro: o código precisa ter de 1 a 10 algarismos"


def test_pedido_ruim_recebe_erro_e_nao_derruba_o_servidor():
    ruins = [
        ("não é json", -32700), ("[" * 200_000, -32700), ("[1]", -32600), ({"id": 1}, -32600),
        ({"id": [1], "method": "tools/list"}, -32600), ({"id": 1, "method": "tools/list", "params": []}, -32602),
        ({"id": 1, "method": "tools/list", "params": {"_meta": 1}}, -32602),
        ({"id": 1, "method": "initialize"}, -32022), (pedido("outro"), -32601),
        (pedido("tools/call", name="outra"), -32602),
        (pedido("tools/call", name="consultar_codigo", arguments=[]), -32602),
    ]
    *erros, ultima = enviar(*(p for p, _ in ruins), pedido("tools/list"))
    assert [r["error"]["code"] for r in erros] == [codigo for _, codigo in ruins]
    assert ultima["id"] == 7 and ultima["result"]["tools"][0]["name"] == "consultar_codigo"


def test_notificacao_nao_tem_resposta():
    assert enviar({"jsonrpc": "2.0", "method": "notifications/cancelled"}) == []

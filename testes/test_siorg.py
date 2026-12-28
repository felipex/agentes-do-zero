import io
import json
import subprocess
import sys

import pytest

from extensoes import cliente_mcp
from ferramentas import registro
import siorg as logica
import siorg_mcp

# A entrada local; a web, que o agente usa, está em test_siorg_web.py.
SIORG = cliente_mcp.Permitido([sys.executable, str(cliente_mcp.RAIZ / "servidores_mcp" / "siorg_mcp.py")], None)
CONSULTAR = "mcp__siorg_mcp__consultar_unidade"

# O bloqueio de internet do conftest não vale para o servidor iniciado como programa: nele, só use códigos inválidos.
META = {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}


def enviar(*linhas):
    """Fala direto com o servidor, sem o nosso cliente."""
    entrada = "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in linhas)
    r = subprocess.run(SIORG.acesso, input=entrada, capture_output=True, text=True, timeout=15)
    assert r.returncode == 0, r.stderr
    return [json.loads(linha) for linha in r.stdout.splitlines()]


def pedido(metodo, **parametros):
    return {"jsonrpc": "2.0", "id": 7, "method": metodo, "params": parametros | META}


@pytest.fixture
def siorg(monkeypatch, pasta, responder):
    monkeypatch.setattr(cliente_mcp, "SERVIDORES", {"siorg_mcp": SIORG})
    registro.conectar_mcp()
    responder("s")
    yield
    registro.desconectar_mcp()


@pytest.fixture
def api(monkeypatch):
    """Troca a API do SIORG por uma resposta pronta e devolve os endereços consultados."""
    def _api(resposta):
        def abrir(url, timeout):
            enderecos.append(url)
            if isinstance(resposta, Exception):
                raise resposta
            return io.BytesIO(resposta if isinstance(resposta, bytes) else json.dumps(resposta).encode())
        enderecos = []
        monkeypatch.setattr(logica, "urlopen", abrir)
        return enderecos
    return _api


def unidade(sigla, nome):
    return {"servico": {"codigoErro": 0, "mensagem": "ok"}, "unidade": {"sigla": sigla, "nome": nome}}


@pytest.mark.parametrize("sigla, nome, esperado", [
    ("UFCA", "Universidade Federal do Cariri", "UFCA - Universidade Federal do Cariri"),
    ("Ba Ap", "Base de Apoio ", "Ba Ap - Base de Apoio"),
    (None, "Sem Sigla", "Sem Sigla"),
])
def test_devolve_sigla_e_nome(api, sigla, nome, esperado):
    enderecos = api(unidade(sigla, nome))
    resposta = json.loads(siorg_mcp.responder(json.dumps(
        pedido("tools/call", name="consultar_unidade", arguments={"codigo": "122391"}))))
    assert resposta["result"]["content"][0]["text"] == esperado and not resposta["result"]["isError"]
    assert enderecos == ["https://estruturaorganizacional.dados.gov.br/doc/unidade-organizacional/122391"]


ID = "https://estruturaorganizacional.dados.gov.br/id/unidade-organizacional/"


def test_lista_as_unidades_do_orgao(api):
    enderecos = api({"servico": {"codigoErro": 0}, "unidades": [
        {"codigoUnidade": f"{ID}122391", "codigoUnidadePai": f"{ID}244", "sigla": "UFCA", "nome": "Universidade "},
        {"codigoUnidade": f"{ID}7", "codigoUnidadePai": f"{ID}9", "sigla": "B", "nome": "Segunda"},
        {"codigoUnidade": f"{ID}9", "codigoUnidadePai": f"{ID}122391", "sigla": "D", "nome": "Diretoria"},
        {"codigoUnidade": f"{ID}8", "codigoUnidadePai": f"{ID}9", "sigla": "A", "nome": "Primeira"},
        {"codigoUnidade": f"{ID}5", "codigoUnidadePai": None, "sigla": None, "nome": "Sem Sigla"}]})
    resposta = json.loads(siorg_mcp.responder(json.dumps(
        pedido("tools/call", name="listar_unidades", arguments={"codigo": "122391"}))))
    assert resposta["result"]["content"][0]["text"] == (
        "5 unidade(s)\ncódigo | código da unidade superior | sigla - nome\n5 | - | Sem Sigla\n9 | 122391 | D - Diretoria\n"
        "122391 | 244 | UFCA - Universidade\n8 | 9 | A - Primeira\n7 | 9 | B - Segunda")
    assert enderecos == ["https://estruturaorganizacional.dados.gov.br/doc/estrutura-organizacional/resumida?codigoPoder=1"
                         "&codigoEsfera=1&retornarOrgaoEntidadeVinculados=NAO&codigoUnidade=122391"]


def test_listar_repassa_o_motivo_da_recusa(api):
    api({"servico": {"codigoErro": 119, "mensagem": "Este IP tem uma requisição em andamento"}, "unidades": None})
    with pytest.raises(ValueError, match="requisição em andamento"):
        logica.listar_unidades("122391")


def test_unidade_que_nao_existe(api):
    api({"servico": {"codigoErro": 102, "mensagem": "Unidade não encontrada."}, "unidade": None})
    with pytest.raises(ValueError, match="99: Unidade não encontrada"):
        logica.consultar_unidade("99")


@pytest.mark.parametrize("ruim", [
    TimeoutError("detalhe interno"), b"<html>", b"[]", {}, {"servico": {"codigoErro": 0}, "unidade": None},
])
def test_falha_da_api_vira_erro_sem_detalhes(api, ruim):
    api(ruim)
    resposta = json.loads(siorg_mcp.responder(json.dumps(
        pedido("tools/call", name="consultar_unidade", arguments={"codigo": "122391"}))))
    assert resposta["result"]["isError"]
    assert resposta["result"]["content"][0]["text"] == "a API do SIORG não respondeu como esperado"


def test_codigo_invalido_nao_chega_a_api(api):
    enderecos = api(unidade("X", "Y"))
    with pytest.raises(ValueError):
        logica.consultar_unidade("../outra")
    assert enderecos == []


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
        (pedido("tools/call", name="outra"), -32602), (pedido("tools/call", name=[]), -32602),
        (pedido("tools/call", name="consultar_unidade", arguments=[]), -32602),
    ]
    *erros, ultima = enviar(*(p for p, _ in ruins), pedido("tools/list"))
    assert [r["error"]["code"] for r in erros] == [codigo for _, codigo in ruins]
    assert ultima["id"] == 7 and ultima["result"]["tools"][0]["name"] == "consultar_unidade"


def test_notificacao_nao_tem_resposta():
    assert enviar({"jsonrpc": "2.0", "method": "notifications/cancelled"}) == []


def test_consulta_repetida_usa_a_resposta_guardada(api, monkeypatch):
    enderecos = api(unidade("UFCA", "Universidade"))
    assert logica.consultar_unidade("1") == logica.consultar_unidade("1") == "UFCA - Universidade"
    assert len(enderecos) == 1
    logica.consultar_unidade("2")
    assert len(enderecos) == 2
    monkeypatch.setattr(logica, "GUARDADAS", {e: (0, r) for e, (_, r) in logica.GUARDADAS.items()})  # venceram
    logica.consultar_unidade("1")
    assert len(enderecos) == 3


def test_erro_nao_e_guardado(api):
    api(TimeoutError())
    with pytest.raises(RuntimeError):
        logica.consultar_unidade("1")
    api({"servico": {"codigoErro": 119, "mensagem": "ocupada"}, "unidade": None})
    with pytest.raises(ValueError):
        logica.consultar_unidade("1")
    api(unidade("UFCA", "Universidade"))
    assert logica.consultar_unidade("1") == "UFCA - Universidade"


def test_guarda_um_numero_limitado_de_respostas(api, monkeypatch):
    monkeypatch.setattr(logica, "MAX_GUARDADAS", 2)
    enderecos = api(unidade("X", "Y"))
    for codigo in ("1", "2", "3"):
        logica.consultar_unidade(codigo)
    assert len(logica.GUARDADAS) == 2
    logica.consultar_unidade("3")
    assert len(enderecos) == 3
    logica.consultar_unidade("1")  # a mais antiga saiu
    assert len(enderecos) == 4

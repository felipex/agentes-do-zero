import http.client
import io
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

import siorg
import siorg_web

VERSAO = "2026-07-28"
CHAVE = "uma-chave-de-teste-com-mais-de-32-caracteres"
UFCA = {"servico": {"codigoErro": 0}, "unidade": {"sigla": "UFCA", "nome": "Universidade Federal do Cariri"}}


@pytest.fixture
def porta(monkeypatch):
    monkeypatch.setattr(siorg, "urlopen", lambda *_, **__: io.BytesIO(json.dumps(UFCA).encode()))
    with siorg_web.criar_servidor(CHAVE, 0) as servidor:  # 0: o sistema escolhe uma porta livre
        threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True).start()
        yield servidor.server_address[1]
        servidor.shutdown()


def enviar(porta, corpo, metodo="POST", caminho="/mcp", **cabecalhos):
    """Um cabeçalho com valor None não é enviado."""
    if not isinstance(corpo, (str, bytes)):
        parametros = corpo.get("params", {})
        cabecalhos = {"MCP-Protocol-Version": VERSAO, "Mcp-Method": corpo.get("method"),
                      "Mcp-Name": parametros.get("name")} | cabecalhos
        corpo = json.dumps(corpo)
    cabecalhos = {"Content-Type": "application/json", "Authorization": f"Bearer {CHAVE}"} | cabecalhos
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    conexao.request(metodo, caminho, corpo, {n: v for n, v in cabecalhos.items() if v is not None})
    resposta = conexao.getresponse()
    texto = resposta.read()
    conexao.close()
    return resposta.status, json.loads(texto) if texto else None


def pedido(metodo="tools/call", versao=VERSAO, **parametros):
    if metodo == "tools/call":
        parametros = {"name": "consultar_unidade", "arguments": {"codigo": "122391"}} | parametros
    return {"jsonrpc": "2.0", "id": 7, "method": metodo,
            "params": parametros | {"_meta": {"io.modelcontextprotocol/protocolVersion": versao}}}


def test_lista_e_usa_as_ferramentas(porta):
    status, resposta = enviar(porta, pedido("tools/list"))
    assert status == 200
    assert [f["name"] for f in resposta["result"]["tools"]] == ["consultar_unidade", "listar_unidades"]
    status, resposta = enviar(porta, pedido())
    assert status == 200 and resposta["id"] == 7
    assert resposta["result"]["content"][0]["text"] == "UFCA - Universidade Federal do Cariri"


def test_mostra_cada_chamada_na_tela(porta, capsys):
    p = pedido()
    p["params"]["_meta"]["io.modelcontextprotocol/clientInfo"] = {"name": "agente\n12:00:00 HTTP 200 falso"}
    enviar(porta, p)
    enviar(porta, pedido(arguments={"codigo": "abc"}))
    enviar(porta, pedido("tools/list"))
    enviar(porta, "não é json")
    enviar(porta, pedido(), Origin="https://site.exemplo")
    certa, errada, lista, malformada, recusada = capsys.readouterr().out.splitlines()
    assert "HTTP 200 cliente='agente\\n12:00:00 HTTP 200 falso' 'tools/call' 'consultar_unidade' {'codigo': '122391'}" in certa
    assert "-> ok: 'UFCA - Universidade Federal do Cariri' (" in certa
    assert "-> erro: 'o código precisa ter de 1 a 10 algarismos'" in errada
    assert "cliente='?' 'tools/list' -> ok" in lista
    assert "HTTP 400 pedido malformado -> erro:" in malformada
    assert "HTTP 403 'POST /mcp HTTP/1.1'" in recusada


def test_so_atende_este_computador():
    with siorg_web.criar_servidor(CHAVE, 0) as servidor:
        assert servidor.server_address[0] == "127.0.0.1"


@pytest.mark.parametrize("cabecalhos", [
    {"MCP-Protocol-Version": None}, {"MCP-Protocol-Version": "2025-11-25"}, {"Mcp-Method": None},
    {"Mcp-Method": "tools/list"}, {"Mcp-Name": None}, {"Mcp-Name": "listar_unidades"}, {"Mcp-Name": "=?base64?!!?="},
])
def test_cabecalho_diferente_do_corpo(porta, cabecalhos):
    status, resposta = enviar(porta, pedido(), **cabecalhos)
    assert (status, resposta["error"]["code"], resposta["id"]) == (400, -32020, 7)


@pytest.mark.parametrize("valor", [
    None, "", "Bearer", "Bearer ", "Bearer errada", CHAVE, f"Basic {CHAVE}", f"Bearer {CHAVE}x", f"Bearer {CHAVE[:-1]}",
    f"Bearer  {CHAVE}", "Bearer \xe9",
])
def test_sem_a_chave_certa_nada_e_atendido(porta, valor, capsys, monkeypatch):
    monkeypatch.setattr(siorg_web, "responder", lambda _: pytest.fail("atendeu sem a chave"))
    status, resposta = enviar(porta, pedido(), Authorization=valor)
    assert status == 401 and "result" not in resposta
    tela = capsys.readouterr().out
    assert "HTTP 401" in tela and CHAVE not in tela and "errada" not in tela


def test_401_diz_como_se_identificar(porta):
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    conexao.request("POST", "/mcp", "{}", {"Content-Type": "application/json"})
    assert conexao.getresponse().getheader("WWW-Authenticate") == "Bearer"
    conexao.close()


@pytest.mark.parametrize("chave", ["", "curta", "x" * 31])
def test_nao_abre_sem_uma_chave_boa(chave):
    with pytest.raises(ValueError, match="SIORG_MCP_CHAVE"):
        siorg_web.criar_servidor(chave, 0)


def test_nome_em_base64(porta):
    status, resposta = enviar(porta, pedido(), **{"Mcp-Name": "=?base64?Y29uc3VsdGFyX3VuaWRhZGU=?="})
    assert status == 200 and not resposta["result"]["isError"]


@pytest.mark.parametrize("corpo, status, codigo", [
    ("não é json", 400, -32700), (b"\xff\xfe", 400, -32700), ("[1]", 400, -32600), ('{"id": 1, "params": 3}', 400, -32600),
    ("[" * 90_000, 400, -32700), (pedido("outro"), 404, -32601), (pedido(name="outra"), 200, -32602),
])
def test_pedido_ruim(porta, corpo, status, codigo):
    recebido, resposta = enviar(porta, corpo)
    assert (recebido, resposta["error"]["code"]) == (status, codigo)


def test_versao_nao_suportada(porta):
    status, resposta = enviar(porta, pedido(versao="2099-01-01"), **{"MCP-Protocol-Version": "2099-01-01"})
    assert status == 400 and resposta["error"]["data"]["supported"] == [VERSAO]


@pytest.mark.parametrize("opcoes, status", [
    ({"Origin": "https://site.exemplo"}, 403), ({"Origin": "null"}, 403), ({"caminho": "/"}, 404),
    ({"metodo": "GET"}, 405), ({"metodo": "DELETE"}, 405), ({"Content-Type": "text/plain"}, 415),
    ({"Content-Length": "x"}, 411), ({"Content-Length": "-1"}, 411), ({"Content-Length": "999999999999"}, 413),
])
def test_recusas_do_http(porta, opcoes, status):
    assert enviar(porta, pedido(), **opcoes)[0] == status


def test_notificacao_e_aceita_sem_resposta(porta):
    assert enviar(porta, {"jsonrpc": "2.0", "method": "notifications/cancelled"}) == (202, None)


def test_um_cliente_parado_nao_impede_os_outros(porta):
    parado = http.client.HTTPConnection("127.0.0.1", porta)
    parado.connect()
    assert enviar(porta, pedido())[0] == 200
    parado.close()


def test_pedidos_simultaneos_consultam_a_api_um_de_cada_vez(porta, monkeypatch):
    ativos, maximo = [], []

    def abrir(*_, **__):
        ativos.append(1)
        maximo.append(len(ativos))
        time.sleep(0.02)
        ativos.pop()
        return io.BytesIO(json.dumps(UFCA).encode())

    monkeypatch.setattr(siorg, "urlopen", abrir)
    with ThreadPoolExecutor(5) as grupo:  # códigos diferentes: os iguais usariam a resposta guardada
        respostas = list(grupo.map(lambda n: enviar(porta, pedido(arguments={"codigo": str(n)})), range(5)))
    assert all(r["result"]["content"][0]["text"].startswith("UFCA") for _, r in respostas)
    assert maximo == [1] * 5


def test_fila_cheia_desiste_com_aviso(porta, monkeypatch):
    monkeypatch.setattr(siorg, "ESPERA_NA_FILA", 0.05)
    with siorg.FILA:
        _, resposta = enviar(porta, pedido())
    assert resposta["result"]["isError"] and "ocupado" in resposta["result"]["content"][0]["text"]
    assert not enviar(porta, pedido())[1]["result"]["isError"]


def test_pedidos_iguais_ao_mesmo_tempo_consultam_a_api_uma_vez(porta, monkeypatch):
    consultas = []

    def abrir(*_, **__):
        consultas.append(1)
        time.sleep(0.05)
        return io.BytesIO(json.dumps(UFCA).encode())

    monkeypatch.setattr(siorg, "urlopen", abrir)
    with ThreadPoolExecutor(5) as grupo:
        respostas = list(grupo.map(lambda _: enviar(porta, pedido()), range(5)))
    assert all(r["result"]["content"][0]["text"].startswith("UFCA") for _, r in respostas)
    assert len(consultas) == 1


def test_limite_de_pedidos(porta, monkeypatch, capsys):
    monkeypatch.setattr(siorg_web.Limite, "pedir", lambda _: 17)
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
    conexao.request("POST", "/mcp", "{}", {"Content-Type": "application/json", "Authorization": f"Bearer {CHAVE}"})
    resposta = conexao.getresponse()
    assert (resposta.status, resposta.getheader("Retry-After")) == (429, "17")
    assert "tente de novo em 17 segundos" in json.loads(resposta.read())["error"]["message"]
    conexao.close()
    assert "HTTP 429" in capsys.readouterr().out
    assert enviar(porta, pedido(), Authorization=None)[0] == 401  # sem a chave, nem chega ao limite


def test_quem_nao_tem_a_chave_nao_gasta_o_limite(porta, monkeypatch):
    monkeypatch.setattr(siorg_web.Limite, "pedir", lambda _: pytest.fail("contou um pedido sem a chave"))
    assert enviar(porta, pedido(), Authorization="Bearer errada")[0] == 401


def test_conta_do_limite(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(siorg_web.time, "monotonic", lambda: agora[0])
    limite = siorg_web.Limite(2)
    assert limite.pedir() == 0
    agora[0] += 20
    assert limite.pedir() == 0
    agora[0] += 10
    assert limite.pedir() == 30  # o primeiro sai da conta 60 segundos depois de chegar
    agora[0] += 30
    assert limite.pedir() == 0  # e o recusado não contou
    assert limite.pedir() == 20


def test_limite_com_pedidos_simultaneos():
    limite = siorg_web.Limite(50)
    with ThreadPoolExecutor(20) as grupo:
        assert sum(espera == 0 for espera in grupo.map(lambda _: limite.pedir(), range(500))) == 50

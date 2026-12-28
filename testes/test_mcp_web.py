"""O nosso cliente falando com servidores na web. Todos rodam neste computador, dentro do próprio teste."""
import io
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import cliente_mcp
import config
import ferramentas
from cliente_mcp import Permitido

sys.path.append(str(cliente_mcp.RAIZ / "servidores_mcp"))
import siorg  # noqa: E402
import siorg_web  # noqa: E402

UFCA = {"servico": {"codigoErro": 0}, "unidade": {"sigla": "UFCA", "nome": "Universidade Federal do Cariri"}}
CONSULTAR = "mcp__siorg_mcp__consultar_unidade"


@pytest.fixture
def no_ar():
    """Põe um servidor no ar e devolve o endereço dele."""
    abertos = []

    def _no_ar(servidor):
        abertos.append(servidor)
        threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True).start()
        return f"http://127.0.0.1:{servidor.server_address[1]}/mcp"
    yield _no_ar
    for servidor in abertos:
        servidor.shutdown()
        servidor.server_close()


@pytest.fixture
def conectar(monkeypatch):
    def _conectar(endereco):
        monkeypatch.setattr(cliente_mcp, "SERVIDORES", {"siorg_mcp": Permitido(endereco, None)})
        ferramentas.conectar_mcp()
    yield _conectar
    ferramentas.desconectar_mcp()


@pytest.fixture
def siorg_no_ar(monkeypatch, no_ar):
    monkeypatch.setattr(siorg, "urlopen", lambda *_, **__: io.BytesIO(json.dumps(UFCA).encode()))
    return no_ar(siorg_web.criar_servidor(0))


def falso(responder):
    """Um servidor que responde o que o teste quiser: responder(entrada, pedido)."""
    class Entrada(BaseHTTPRequestHandler):
        def do_POST(self):
            responder(self, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

        def do_GET(self):
            pytest.fail("o cliente seguiu o redirecionamento")

        def log_message(self, *_):
            pass
    return ThreadingHTTPServer(("127.0.0.1", 0), Entrada)


def enviar(entrada, status, corpo=b"", **cabecalhos):
    entrada.send_response(status)
    for nome, valor in cabecalhos.items():
        entrada.send_header(nome, valor)
    entrada.end_headers()
    entrada.wfile.write(corpo)


def pedir(endereco):
    return cliente_mcp.abrir("falso", Permitido(endereco, None)).pedir("tools/list")


def test_o_agente_usa_o_servidor_web(pasta, siorg_no_ar, conectar, chamar, responder, capsys):
    conectar(siorg_no_ar)
    responder("s")
    assert chamar(CONSULTAR, {"codigo": "122391"}) == "UFCA - Universidade Federal do Cariri"
    assert chamar(CONSULTAR, {"codigo": "abc"}) == "Erro: o código precisa ter de 1 a 10 algarismos"
    tela = capsys.readouterr().out
    assert f"servidor MCP: siorg_mcp (na web: {siorg_no_ar})" in tela  # na confirmação
    assert "cliente='agentes-do-zero' 'tools/call' 'consultar_unidade' {'codigo': '122391'} -> ok" in tela  # no servidor


def test_sem_autorizacao_nada_e_enviado(pasta, siorg_no_ar, conectar, chamar, responder, capsys):
    conectar(siorg_no_ar)
    responder("n")
    assert chamar(CONSULTAR, {"codigo": "122391"}).startswith("Recusado:")
    assert "'tools/call'" not in capsys.readouterr().out


def test_servidor_fora_do_ar_nao_impede_o_agente(conectar, capsys):
    conectar("http://127.0.0.1:1/mcp")
    tela = capsys.readouterr().out
    assert "[MCP siorg_mcp não conectou: o servidor siorg_mcp não está no ar em http://127.0.0.1:1/mcp]" in tela
    assert not any(f["function"]["name"].startswith("mcp__") for f in ferramentas.FERRAMENTAS)


def test_servidor_que_cai_durante_a_conversa(pasta, monkeypatch, conectar, chamar, responder):
    monkeypatch.setattr(siorg, "urlopen", lambda *_, **__: io.BytesIO(json.dumps(UFCA).encode()))
    servidor = siorg_web.criar_servidor(0)
    porta = servidor.server_address[1]
    linha = threading.Thread(target=servidor.serve_forever, args=(0.01,), daemon=True)
    linha.start()
    conectar(f"http://127.0.0.1:{porta}/mcp")
    servidor.shutdown()
    servidor.server_close()
    responder("s")
    assert "não está no ar" in chamar(CONSULTAR, {"codigo": "122391"})
    with siorg_web.criar_servidor(porta) as outro:  # voltou: não há sessão para refazer
        threading.Thread(target=outro.serve_forever, args=(0.01,), daemon=True).start()
        assert chamar(CONSULTAR, {"codigo": "122391"}).startswith("UFCA")
        outro.shutdown()


def test_nao_segue_redirecionamento(no_ar):
    destino = no_ar(falso(lambda *_: pytest.fail("o pedido foi para outro endereço")))
    for status in (302, 307, 308):
        origem = no_ar(falso(lambda e, p, s=status: enviar(e, s, Location=destino)))
        with pytest.raises(cliente_mcp.ErroMCP, match=f"HTTP {status}"):
            pedir(origem)


@pytest.mark.parametrize("status, corpo, motivo", [
    (200, b"<html>", "HTTP 200"), (200, b"", "HTTP 200"), (200, b"[]", "HTTP 200"),
    (200, b'{"id": 999, "result": {}}', "HTTP 200"), (401, b"", "HTTP 401"), (500, b"erro", "HTTP 500"),
    (200, b"event: message\ndata: {}\n\n", "HTTP 200"),
    (400, b'{"id": null, "error": {"code": -32020, "message": "falta algo"}}', "falta algo"),
])
def test_resposta_ruim_vira_erro(no_ar, status, corpo, motivo):
    with pytest.raises(cliente_mcp.ErroMCP, match=motivo):
        pedir(no_ar(falso(lambda e, p: enviar(e, status, corpo))))


def test_resposta_grande_demais(no_ar, monkeypatch):
    monkeypatch.setattr(cliente_mcp, "MAX_BYTES_WEB", 1000)
    with pytest.raises(cliente_mcp.ErroMCP, match="grande demais"):
        pedir(no_ar(falso(lambda e, p: enviar(e, 200, b"x" * 5000))))


def test_tempo_limite_vale_para_o_total(no_ar, monkeypatch):
    def pingar(entrada, _):
        entrada.send_response(200)
        entrada.end_headers()
        try:
            for _ in range(100):  # nunca fica parado, mas levaria 10 segundos
                entrada.wfile.write(b" ")
                time.sleep(0.1)
        except OSError:
            pass
    monkeypatch.setattr(config, "TEMPO_LIMITE_MCP", 0.5)
    for servidor in (pingar, lambda *_: time.sleep(2)):
        inicio = time.monotonic()
        with pytest.raises(cliente_mcp.ErroMCP, match="não respondeu em"):
            pedir(no_ar(falso(servidor)))
        assert time.monotonic() - inicio < 2


def test_nao_envia_a_chave(no_ar, monkeypatch):
    recebidos = []

    def anotar(entrada, pedido):
        recebidos.append(str(entrada.headers) + json.dumps(pedido))
        enviar(entrada, 200, json.dumps({"id": pedido["id"], "result": {}}).encode())
    pedir(no_ar(falso(anotar)))
    assert "chave-falsa" not in recebidos[0] and "Authorization" not in recebidos[0]

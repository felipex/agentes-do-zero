import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import agente
import config
from conftest import montar_pedaco
from nucleo import loop
from nucleo.transmissao import Tela, receber
from nucleo.uso import Uso

USO = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "cost": 0.001}


def pedido(indice, **funcao):
    return {"tool_calls": [{"index": indice, "function": funcao}]}


@pytest.fixture
def servidor_sse(monkeypatch):
    """Um provedor local que envia os pedaços por HTTP. Se `cortar`, fecha a conexão antes do fim."""
    class Provedor(BaseHTTPRequestHandler):
        pedacos, cortar = [], False

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            corpo = "".join(f"data: {json.dumps(p)}\n\n" for p in self.pedacos).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(corpo) + (100 if self.cortar else 0)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *_):
            pass
    http = HTTPServer(("127.0.0.1", 0), Provedor)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "BASE_URL", f"http://127.0.0.1:{http.server_port}")
    monkeypatch.setattr(config, "MAX_TENTATIVAS", 0)
    yield Provedor
    http.shutdown()
    http.server_close()


def test_monta_texto_raciocinio_e_dois_pedidos():
    def raciocinio(texto):
        return {"reasoning": texto, "reasoning_details": [{"type": "reasoning.text", "text": texto, "index": 0}]}
    resposta = receber([montar_pedaco(d) for d in (
        raciocinio("pen"), raciocinio("sando"), {"content": "vou "}, {"content": "ler"},
        {"tool_calls": [{"index": 0, "id": "a", "type": "function", "function": {"name": "ler_caminho", "arguments": ""}}]},
        pedido(0, arguments='{"cam'), pedido(0, arguments='inho": "a"}'),
        {"tool_calls": [{"index": 1, "id": "b", "type": "function", "function": {"name": "planejar", "arguments": "{}"}}]},
    )] + [montar_pedaco({"content": ""}, "tool_calls", USO)])
    mensagem = resposta.choices[0].message.model_dump(exclude_none=True)
    assert mensagem == {
        "role": "assistant", "content": "vou ler", "reasoning": "pensando",
        "reasoning_details": [{"type": "reasoning.text", "text": "pensando", "index": 0}],
        "tool_calls": [{"id": "a", "type": "function", "function": {"name": "ler_caminho", "arguments": '{"caminho": "a"}'}},
                       {"id": "b", "type": "function", "function": {"name": "planejar", "arguments": "{}"}}]}
    assert resposta.choices[0].finish_reason == "tool_calls" and resposta.usage.cost == 0.001


def test_texto_aparece_antes_do_fim(capsys):
    def pedacos():
        yield montar_pedaco({"content": "um"})
        assert capsys.readouterr().out == "\num"
        yield montar_pedaco({"content": " dois"})
        assert capsys.readouterr().out == " dois"
        yield montar_pedaco({}, "stop", USO)
    receber(pedacos(), Tela())


def test_a_resposta_aparece_uma_vez_so(modelo, criar_resposta, capsys):
    modelo(criar_resposta("resposta final"))
    agente.responder("oi")
    assert capsys.readouterr().out.count("resposta final") == 1


def test_resposta_cortada_mostra_o_motivo_sem_repetir(modelo, criar_resposta, capsys):
    modelo(criar_resposta("pela met", motivo="length"))
    agente.responder("oi")
    saida = capsys.readouterr().out
    assert saida.count("pela met") == 1 and "[parou: length]" in saida


def test_controle_nao_chega_ao_terminal(capsys):
    receber([montar_pedaco({"content": "a\x1b[2J\x9bb\r\nc"}), montar_pedaco({}, "stop")], Tela())
    assert capsys.readouterr().out == "\na[2Jb\nc\n"


def test_sem_motivo_do_fim_e_tratada_como_cortada():
    assert receber([montar_pedaco({"content": "pela"})]).choices[0].finish_reason == "length"


def test_pela_rede(servidor_sse, capsys):
    servidor_sse.pedacos = [montar_pedaco(*p).model_dump() for p in (({"content": "olá"},), ({}, "stop", USO))]
    uso = Uso()
    assert loop.agente("oi", uso=uso, tela=Tela()) == "olá"
    assert uso.total_custo == 0.001 and "olá" in capsys.readouterr().out


@pytest.mark.parametrize("cortar, extra, motivo", [
    (True, [], "Confira a internet"), (False, [{"error": {"message": "modelo sobrecarregado", "code": 502}}], "sobrecarregado")])
def test_falha_no_meio_vira_mensagem_e_mantem_o_historico(servidor_sse, cortar, extra, motivo):
    servidor_sse.pedacos = [montar_pedaco({"content": "come"}).model_dump(), *extra]
    servidor_sse.cortar = cortar
    mensagens = []
    resposta = loop.agente("oi", mensagens)
    assert resposta.startswith("[erro da API]") and motivo in resposta
    assert ("Confira a internet" in resposta) is cortar  # a dica não serve para um erro do provedor
    assert [m["role"] for m in mensagens] == ["system", "user"]


def test_resposta_200_sem_pedacos(servidor_sse):
    assert "resposta vazia" in loop.agente("oi")


def test_interromper_no_meio_do_texto(modelo, criar_resposta, digitar, capsys):
    class Interrompida:
        choices, usage = None, None
    enviadas = modelo(Interrompida(), criar_resposta("r2"))
    original = loop.receber

    def receber_e_parar(pedacos, tela):
        if isinstance(pedacos.pedacos[0], Interrompida):
            pedacos.pedacos = [montar_pedaco({"content": "come"}), KeyboardInterrupt()]
        return original(pedacos, tela)
    loop.receber = receber_e_parar
    try:
        digitar("p1", "p2")
        agente.conversar()
    finally:
        loop.receber = original
    saida = capsys.readouterr().out
    assert "come" in saida and "interrompido" in saida and "não entrou na conta" in saida
    assert [m["role"] for m in enviadas[1]] == ["system", "user", "assistant", "user"]

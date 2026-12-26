import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

import agente
import config
from contexto import REMOVIDO, reduzir_contexto
from uso import Uso

LER = {"ferramenta": "ler_caminho", "argumentos": '{"caminho": "ok.txt"}'}


@pytest.fixture
def modelo(monkeypatch):
    """Troca o cliente da API por respostas prontas. Devolve as mensagens enviadas em cada chamada."""
    def _modelo(*respostas):
        fila, enviadas = list(respostas), []

        def create(**kwargs):
            enviadas.append(list(kwargs["messages"]))
            return fila.pop(0)
        cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        monkeypatch.setattr(agente, "OpenAI", lambda **_: cliente)
        return enviadas
    return _modelo


@pytest.fixture
def servidor(monkeypatch):
    """Um servidor local que sempre responde com o código HTTP escolhido e conta as chamadas."""
    estado = SimpleNamespace(codigo=500, chamadas=0)

    class Resposta(BaseHTTPRequestHandler):
        def do_POST(self):
            estado.chamadas += 1
            self.rfile.read(int(self.headers["Content-Length"]))
            corpo = json.dumps({"error": {"message": "falha simulada"}}).encode()
            self.send_response(estado.codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *_):
            pass

    http = HTTPServer(("127.0.0.1", 0), Resposta)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "BASE_URL", f"http://127.0.0.1:{http.server_port}")
    yield estado
    http.shutdown()
    http.server_close()


def test_usa_a_ferramenta_e_responde(pasta, modelo, criar_resposta):
    enviadas = modelo(criar_resposta(**LER), criar_resposta("pronto"))
    assert agente.agente("oi") == "pronto"
    assert [m["role"] for m in enviadas[1]] == ["system", "user", "assistant", "tool"]
    assert enviadas[1][-1]["content"] == "oi"


def test_recusa_chega_ao_modelo(pasta, modelo, criar_resposta):
    enviadas = modelo(criar_resposta(ferramenta="apagar"), criar_resposta())
    agente.agente("apague tudo")
    assert enviadas[1][-1]["content"].startswith("Recusado:")


def test_para_no_limite_de_gasto(pasta, modelo, criar_resposta):
    enviadas = modelo(criar_resposta(**LER, custo=0.03), criar_resposta(**LER, custo=0.03), criar_resposta())
    assert "limite de gasto" in agente.agente("oi")
    assert len(enviadas) == 2


def test_entrega_resposta_final_mesmo_acima_do_limite(modelo, criar_resposta):
    modelo(criar_resposta("pronto", custo=1.0))
    assert agente.agente("oi") == "pronto"


def test_para_se_nao_sabe_o_custo(pasta, modelo, criar_resposta):
    enviadas = modelo(criar_resposta(**LER, custo=None), criar_resposta())
    assert "não informou o custo" in agente.agente("oi")
    assert len(enviadas) == 1


def test_para_no_limite_de_passos(pasta, modelo, criar_resposta, monkeypatch):
    monkeypatch.setattr(config, "MAX_PASSOS", 3)
    enviadas = modelo(*[criar_resposta(**LER) for _ in range(5)])
    assert "3 passos" in agente.agente("oi")
    assert len(enviadas) == 3


def test_avisa_resposta_interrompida(modelo, criar_resposta):
    modelo(criar_resposta("pela met", motivo="length"))
    assert agente.agente("oi") == "[parou: length] pela met"


def test_erro_do_provedor_com_http_200(modelo):
    modelo(SimpleNamespace(choices=None, error="fora do ar"))
    assert agente.agente("oi") == "[erro do provedor] fora do ar"


@pytest.mark.parametrize("codigo, chamadas, dica", [
    (429, 2, "limite de requisições"), (500, 2, "falha simulada"), (400, 1, "falha simulada"),
    (401, 1, "LLM_API_KEY"), (402, 1, "créditos")])
def test_erro_da_api(servidor, monkeypatch, codigo, chamadas, dica):
    monkeypatch.setattr(config, "MAX_TENTATIVAS", 1)
    servidor.codigo = codigo
    resposta = agente.agente("oi")
    assert resposta.startswith("[erro da API]") and dica in resposta
    assert servidor.chamadas == chamadas  # só erros temporários são repetidos


def test_sem_conexao():
    assert "BASE_URL" in agente.agente("oi")


@pytest.mark.parametrize("argumentos, chave, mensagem", [
    (["--pasta", "/nao/existe", "oi"], "chave-falsa", "a pasta não existe"), (["oi"], "", "defina LLM_API_KEY")])
def test_linha_de_comando_recusa_antes_de_chamar_a_api(argumentos, chave, mensagem):
    programa = Path(agente.__file__)
    r = subprocess.run([sys.executable, str(programa), *argumentos], capture_output=True, text=True,
                       env={**os.environ, "LLM_API_KEY": chave})
    assert r.returncode == 2 and mensagem in r.stderr


@pytest.fixture
def digitar(monkeypatch):
    """Simula o que o usuário digita na conversa. Uma exceção na lista é lançada; no fim, Ctrl+D."""
    def _digitar(*entradas):
        fila = [*entradas, EOFError()]

        def entrada(_):
            item = fila.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item
        monkeypatch.setattr("builtins.input", entrada)
    return _digitar


def test_executa_ferramenta_mesmo_com_finish_reason_stop(pasta, modelo, criar_resposta):
    enviadas = modelo(criar_resposta(**LER, motivo="stop"), criar_resposta("pronto"))
    assert agente.agente("oi") == "pronto"
    assert enviadas[1][-1]["content"] == "oi"


def test_nao_executa_pedido_cortado(pasta, modelo, criar_resposta):
    enviadas = modelo(criar_resposta(**LER, motivo="length"))
    assert agente.agente("oi").startswith("[parou: length]")
    assert len(enviadas) == 1


def test_conversa_lembra_e_soma_o_custo(modelo, criar_resposta, digitar, capsys):
    enviadas = modelo(criar_resposta("r1"), criar_resposta("r2"))
    digitar("p1", "", "p2", "/sair")
    agente.conversar()
    assert [m["content"] for m in enviadas[1]] == [config.SISTEMA, "p1", "r1", "p2"]
    assert "sessão US$ 0,002000" in capsys.readouterr().out


def test_limpar_esquece_a_conversa_mas_nao_o_gasto(modelo, criar_resposta, digitar, capsys):
    enviadas = modelo(criar_resposta("r1"), criar_resposta("r2"))
    digitar("p1", "/limpar", "p2")
    agente.conversar()
    assert [m["content"] for m in enviadas[1]] == [config.SISTEMA, "p2"]
    assert "sessão US$ 0,002000" in capsys.readouterr().out


def test_conversa_acima_do_limite_nao_chama_mais_a_api(modelo, criar_resposta, digitar, capsys):
    enviadas = modelo(criar_resposta("r1", custo=0.06))
    digitar("p1", "p2", "/limpar", "p3")
    agente.conversar()
    assert len(enviadas) == 1
    assert capsys.readouterr().out.count("limite de gasto") == 2


def test_conversa_continua_depois_de_erro_da_api(digitar, capsys):
    digitar("p1", "p2")
    agente.conversar()
    assert capsys.readouterr().out.count("[erro da API]") == 2


def test_interromper_mantem_o_historico_valido(pasta, modelo, criar_resposta, digitar, monkeypatch):
    def interromper(_):
        raise KeyboardInterrupt
    monkeypatch.setattr(agente, "executar", interromper)
    enviadas = modelo(criar_resposta(**LER), criar_resposta("r2"))
    digitar("p1", "p2", KeyboardInterrupt())
    agente.conversar()
    assert [m["role"] for m in enviadas[1]] == ["system", "user", "user"]


def test_reduz_so_os_resultados_de_ferramentas():
    longo = "x" * 1_000
    mensagens = [{"role": "user", "content": longo}, {"role": "tool", "tool_call_id": "c1", "content": longo},
                 {"role": "tool", "tool_call_id": "c2", "content": "curto"}, {"role": "assistant", "content": longo}]
    assert reduzir_contexto(mensagens) == 1
    assert [m["content"] for m in mensagens] == [longo, REMOVIDO, "curto", longo]
    assert mensagens[1]["tool_call_id"] == "c1"


@pytest.mark.parametrize("limite, reduz", [(3_199, True), (3_200, False)])
def test_reduz_quando_o_contexto_passa_do_limite(pasta, modelo, criar_resposta, monkeypatch, limite, reduz):
    monkeypatch.setattr(config, "MAX_CONTEXTO", limite)
    (pasta / "ok.txt").write_text("x" * 1_000)
    enviadas = modelo(criar_resposta(**LER), criar_resposta("r1"), criar_resposta("r2"))
    mensagens, uso = [], Uso()
    agente.agente("p1", mensagens, uso)
    assert enviadas[1][-1]["content"] == "x" * 1_000  # na própria pergunta, o resultado fica
    agente.agente("p2", mensagens, uso)
    assert (enviadas[2][3]["content"] == REMOVIDO) == reduz

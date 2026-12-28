import json
import os
import sys
import time

import pytest

import config
from ferramentas import comandos
from ferramentas.comandos import Comando


@pytest.fixture
def python(monkeypatch):
    """Registra um comando chamado "teste" que roda o código Python dado."""
    def _python(codigo):
        monkeypatch.setitem(comandos.COMANDOS, "teste", Comando("teste", [sys.executable, "-c", codigo]))
    return _python


def rodar(chamar, **extras):
    return chamar("executar_comando", {"nome": "teste", **extras})


def test_roda_na_pasta_e_devolve_codigo_e_saida(pasta, chamar, responder, python, capsys):
    python("import os, sys; print(os.getcwd()); print('erro', file=sys.stderr, flush=True); sys.exit(3)")
    responder("s")
    resposta = rodar(chamar)
    assert resposta.startswith("código de saída: 3\n")
    assert str(pasta) in resposta and "erro" in resposta
    assert "na pasta: " + str(pasta) in capsys.readouterr().out
    registro = json.loads(config.LOG.read_text())
    assert (registro["ferramenta"], registro["arquivo"]) == ("executar_comando:teste", str(pasta))


def test_nao_entrega_a_chave_ao_comando(pasta, chamar, responder, python):
    python("import os; print(dict(os.environ))")
    responder("s")
    resposta = rodar(chamar)
    assert "PATH" in resposta
    assert "LLM_API_KEY" not in resposta and "chave-falsa" not in resposta
    assert "SIORG_MCP_CHAVE" not in resposta and "chave-siorg-falsa" not in resposta


@pytest.mark.parametrize("texto, interativo", [("n", True), ("", True), ("s", False)])
def test_sem_autorizacao_nao_roda(pasta, chamar, responder, python, texto, interativo):
    python("open('rodou', 'w')")
    responder(texto, interativo)
    assert rodar(chamar).startswith("Recusado:")
    assert not (pasta / "rodou").exists() and not config.LOG.exists()


@pytest.mark.parametrize("argumentos", [
    {"nome": "rm -rf ."}, {"nome": "testes; ls"}, {"nome": ""}, {"nome": ["ls"]},
    {"nome": "testes", "argumentos": ["--help"]}, {"comando": "ls"}])
def test_so_aceita_nomes_da_lista(pasta, chamar, responder, monkeypatch, argumentos):
    responder("s")
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria pedir confirmação"))
    monkeypatch.setattr(comandos.subprocess, "Popen", lambda *_, **__: pytest.fail("não deveria rodar"))
    assert chamar("executar_comando", argumentos).startswith("Erro:")


def test_corta_o_inicio_de_saida_longa(pasta, chamar, responder, python, monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_SAIDA", 20)
    python("print('começo' + 'x' * 100 + 'fim')")
    responder("s")
    resposta = rodar(chamar)
    assert "início cortado" in resposta and resposta.endswith("fim") and "começo" not in resposta


def test_tempo_esgotado_encerra_tambem_os_filhos(pasta, chamar, responder, python, monkeypatch):
    monkeypatch.setattr(config, "TEMPO_LIMITE_COMANDO", 1)
    python("import subprocess; p = subprocess.Popen(['sleep', '30']); open('pid', 'w').write(str(p.pid)); p.wait()")
    responder("s")
    inicio = time.monotonic()
    assert "foi encerrado" in rodar(chamar)
    assert time.monotonic() - inicio < 10
    filho = int((pasta / "pid").read_text())
    for _ in range(50):  # o sistema pode levar um instante para recolher o processo
        try:
            os.kill(filho, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    pytest.fail("o processo filho continuou rodando")


def test_programa_que_nao_existe(pasta, chamar, responder, monkeypatch):
    monkeypatch.setitem(comandos.COMANDOS, "teste", Comando("teste", ["programa-que-nao-existe"]))
    responder("s")
    assert rodar(chamar).startswith("Erro:")

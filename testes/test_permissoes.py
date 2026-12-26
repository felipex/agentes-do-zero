import sys
from types import SimpleNamespace

import pytest

import ferramentas
import permissoes
from permissoes import Regra


@pytest.fixture
def apagados(monkeypatch):
    """Registra uma ferramenta falsa, sem regra, que só anota o que apagaria."""
    lista = []
    monkeypatch.setitem(ferramentas.FUNCOES, "apagar", lambda caminho: lista.append(caminho) or "feito")
    return lista


@pytest.fixture
def responder(monkeypatch):
    """Simula o usuário no terminal."""
    def _responder(texto, interativo=True):
        def entrada(_):
            if texto is None:
                raise EOFError
            return texto
        monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: interativo))
        monkeypatch.setattr("builtins.input", entrada)
    return _responder


def test_toda_ferramenta_tem_descricao_funcao_e_regra():
    descritas = {f["function"]["name"] for f in ferramentas.FERRAMENTAS}
    assert descritas == set(ferramentas.FUNCOES) == set(permissoes.REGRAS)


def test_sem_regra_e_recusada(apagados, chamar):
    assert chamar("apagar", {"caminho": "a"}).startswith("Recusado:")
    assert apagados == []


def test_regra_recusar(apagados, chamar, responder, monkeypatch):
    monkeypatch.setitem(permissoes.REGRAS, "apagar", Regra.RECUSAR)
    responder("s")
    assert chamar("apagar", {"caminho": "a"}).startswith("Recusado:")
    assert apagados == []


@pytest.mark.parametrize("texto", ["s", "SIM", " s "])
def test_usuario_autoriza(apagados, chamar, responder, monkeypatch, texto):
    monkeypatch.setitem(permissoes.REGRAS, "apagar", Regra.CONFIRMAR)
    responder(texto)
    assert chamar("apagar", {"caminho": "a"}) == "feito"
    assert apagados == ["a"]


@pytest.mark.parametrize("texto", ["", "n", "talvez", None])
def test_qualquer_outra_resposta_recusa(apagados, chamar, responder, monkeypatch, texto):
    monkeypatch.setitem(permissoes.REGRAS, "apagar", Regra.CONFIRMAR)
    responder(texto)
    assert "não autorizou" in chamar("apagar", {"caminho": "a"})
    assert apagados == []


def test_sem_terminal_interativo_recusa(apagados, chamar, responder, monkeypatch):
    monkeypatch.setitem(permissoes.REGRAS, "apagar", Regra.CONFIRMAR)
    responder("s", interativo=False)
    assert "não autorizou" in chamar("apagar", {"caminho": "a"})
    assert apagados == []


def test_confirmacao_nao_executa_caracteres_de_controle(responder, capsys):
    responder("n")
    permissoes.confirmar("apagar", {"caminho": "a\x1b[2K"})
    saida = capsys.readouterr().out
    assert "\x1b" not in saida and "\\x1b[2K" in saida

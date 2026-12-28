import pytest

from ferramentas import registro
from seguranca import permissoes
from seguranca.permissoes import Regra


@pytest.fixture
def apagados(monkeypatch):
    """Registra uma ferramenta falsa, sem regra, que só anota o que apagaria."""
    lista = []
    monkeypatch.setitem(registro.FUNCOES, "apagar", lambda caminho: lista.append(caminho) or "feito")
    return lista


def test_toda_ferramenta_tem_descricao_funcao_e_regra():
    descritas = {f["function"]["name"] for f in registro.FERRAMENTAS}
    assert descritas == set(registro.FUNCOES) == set(permissoes.REGRAS)


def test_so_consultas_dispensam_confirmacao():
    livres = {nome for nome, regra in permissoes.REGRAS.items() if regra is Regra.PERMITIR}
    assert livres == {"ler_caminho", "buscar_texto", "listar_municipios", "carregar_skill", "ler_arquivo_da_skill",
                      "listar_lembrancas", "planejar"}
    assert set(registro.PREVIAS) == set(permissoes.REGRAS) - livres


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

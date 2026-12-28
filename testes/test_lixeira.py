import json

import pytest

import config

OK = {"nome": "ok.txt"}


@pytest.fixture
def nao_perguntar(responder, monkeypatch):
    """Pedido inválido deve falhar antes de chegar ao usuário."""
    responder("s")
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria pedir confirmação"))


def na_lixeira(pasta):
    lixeira = pasta / ".lixeira"
    return sorted(lixeira.iterdir()) if lixeira.exists() else []


def test_apaga_e_restaura(pasta, chamar, responder, capsys):
    responder("s")
    assert chamar("apagar_arquivo", OK).startswith("Pronto")
    assert not (pasta / "ok.txt").exists()
    assert [p.read_text() for p in na_lixeira(pasta)] == ["oi"]
    saida = capsys.readouterr().out
    assert str(pasta / "ok.txt") in saida and "2 bytes" in saida

    assert chamar("restaurar_arquivo", OK).startswith("Pronto")
    assert (pasta / "ok.txt").read_text() == "oi"
    assert na_lixeira(pasta) == []
    registros = [json.loads(linha) for linha in config.LOG.read_text().splitlines()]
    assert [r["ferramenta"] for r in registros] == ["apagar_arquivo", "restaurar_arquivo"]


def test_guarda_todas_as_versoes_e_restaura_a_mais_recente(pasta, chamar, responder):
    responder("s")
    for texto in ("v1", "v2", "v3"):
        (pasta / "a_b.txt").write_text(texto)
        chamar("apagar_arquivo", {"nome": "a_b.txt"})
    assert [p.read_text() for p in na_lixeira(pasta)] == ["v1", "v2", "v3"]
    chamar("restaurar_arquivo", {"nome": "a_b.txt"})
    assert (pasta / "a_b.txt").read_text() == "v3"


@pytest.mark.parametrize("texto, interativo", [("n", True), ("", True), ("s", False)])
def test_sem_autorizacao_nada_muda(pasta, chamar, responder, texto, interativo):
    responder(texto, interativo)
    assert chamar("apagar_arquivo", OK).startswith("Recusado:")
    assert (pasta / "ok.txt").read_text() == "oi"
    assert not (pasta / ".lixeira").exists() and not config.LOG.exists()


@pytest.mark.parametrize("nome", [
    ".env", "sub", "sub/dentro.txt", "link_fora", "link_dentro", "link_sub", "atalho", "../fora.txt", ".", "", "nada.txt"])
def test_apagar_bloqueia_caminho(pasta, chamar, nao_perguntar, nome):
    (pasta / "atalho").symlink_to(pasta / "ok.txt")
    assert chamar("apagar_arquivo", {"nome": nome}).startswith("Erro:")
    assert (pasta / "ok.txt").exists() and (pasta / ".env").exists() and (pasta / "sub" / "dentro.txt").exists()
    assert (pasta.parent / "fora.txt").exists() and na_lixeira(pasta) == []


@pytest.mark.parametrize("nome", ["ok.txt", "nada.txt", ".env", "../novo.txt", "sub/novo.txt", ""])
def test_restaurar_recusa(pasta, chamar, nao_perguntar, nome):
    assert chamar("restaurar_arquivo", {"nome": nome}).startswith("Erro:")
    assert (pasta / "ok.txt").read_text() == "oi"


def test_restaurar_nao_sobrescreve(pasta, chamar, responder):
    responder("s")
    chamar("apagar_arquivo", OK)
    (pasta / "ok.txt").write_text("outro")
    assert "já existe" in chamar("restaurar_arquivo", OK)
    assert (pasta / "ok.txt").read_text() == "outro" and len(na_lixeira(pasta)) == 1


def test_modelo_nao_acessa_a_lixeira(pasta, chamar, responder):
    responder("s")
    (pasta / "ok.txt").write_text("conteudo apagado")
    chamar("apagar_arquivo", OK)
    caminho = f".lixeira/{na_lixeira(pasta)[0].name}"
    assert chamar("ler_caminho", {"caminho": caminho}).startswith("Erro:")
    assert chamar("apagar_arquivo", {"nome": caminho}).startswith("Erro:")
    assert "conteudo apagado" not in chamar("buscar_texto", {"texto": "conteudo"})


def test_lixeira_nao_pode_ser_link_para_fora(pasta, chamar, nao_perguntar):
    (pasta.parent / "externa").mkdir()
    (pasta / ".lixeira").symlink_to(pasta.parent / "externa")
    assert "link" in chamar("apagar_arquivo", OK)
    assert (pasta / "ok.txt").exists()


def test_sem_log_nao_apaga(pasta, chamar, responder, monkeypatch):
    responder("s")
    monkeypatch.setattr(config, "LOG", pasta / "nao_existe" / "log")
    assert chamar("apagar_arquivo", OK).startswith("Erro:")
    assert (pasta / "ok.txt").exists()

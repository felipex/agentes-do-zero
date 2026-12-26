import json

import pytest

import config

CRIAR = {"nome": "novo.txt", "conteudo": "olá\n"}
EDITAR = {"nome": "ok.txt", "trecho": "oi", "novo": "tchau"}


def test_cria_com_confirmacao(pasta, chamar, responder, capsys):
    responder("s")
    assert chamar("criar_arquivo", CRIAR).startswith("Pronto")
    assert (pasta / "novo.txt").read_text() == "olá\n"
    assert "+olá" in capsys.readouterr().out


def test_edita_com_confirmacao_e_mostra_a_diferenca(pasta, chamar, responder, capsys):
    responder("s")
    assert chamar("editar_arquivo", EDITAR).startswith("Pronto")
    assert (pasta / "ok.txt").read_text() == "tchau"
    saida = capsys.readouterr().out
    assert "-oi" in saida and "+tchau" in saida and str(pasta / "ok.txt") in saida


@pytest.mark.parametrize("texto, interativo", [("n", True), ("", True), ("s", False)])
def test_sem_autorizacao_nada_muda(pasta, chamar, responder, texto, interativo):
    responder(texto, interativo)
    assert chamar("criar_arquivo", CRIAR).startswith("Recusado:")
    assert chamar("editar_arquivo", EDITAR).startswith("Recusado:")
    assert not (pasta / "novo.txt").exists()
    assert (pasta / "ok.txt").read_text() == "oi"
    assert not config.LOG.exists()


@pytest.fixture
def nao_perguntar(responder, monkeypatch):
    """Pedido inválido deve falhar antes de chegar ao usuário."""
    responder("s")
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria pedir confirmação"))


@pytest.mark.parametrize("nome", [
    ".env", ".novo", "sub/novo.txt", "link_sub/novo.txt", "../novo.txt", "/tmp/novo.txt", ".", "", "a\nb"])
def test_criar_bloqueia_caminho(pasta, chamar, nao_perguntar, nome):
    assert chamar("criar_arquivo", {"nome": nome, "conteudo": "x"}).startswith("Erro:")
    assert (pasta / ".env").read_text() == "segredo"


def test_criar_nao_sobrescreve(pasta, chamar, nao_perguntar):
    assert "já existe" in chamar("criar_arquivo", {"nome": "ok.txt", "conteudo": "x"})
    assert (pasta / "ok.txt").read_text() == "oi"


def test_criar_nao_segue_link_quebrado_para_fora(pasta, chamar, nao_perguntar):
    (pasta / "quebrado").symlink_to(pasta.parent / "inexistente.txt")
    assert chamar("criar_arquivo", {"nome": "quebrado", "conteudo": "x"}).startswith("Erro:")
    assert not (pasta.parent / "inexistente.txt").exists()


@pytest.mark.parametrize("nome", [".env", "sub/dentro.txt", "link_dentro", "link_fora", "../fora.txt", "sub", "nada.txt"])
def test_editar_bloqueia_caminho(pasta, chamar, nao_perguntar, nome):
    resposta = chamar("editar_arquivo", {"nome": nome, "trecho": "segredo", "novo": "x"})
    assert resposta.startswith("Erro:")
    assert (pasta.parent / "fora.txt").read_text() == "segredo"


@pytest.mark.parametrize("trecho, novo, erro", [
    ("não tem", "x", "não encontrado"), ("aa", "x", "mais de uma vez"), ("", "x", "vazio"), ("b", "b", "igual")])
def test_editar_recusa_trecho_ruim(pasta, chamar, nao_perguntar, trecho, novo, erro):
    (pasta / "t.txt").write_text("aaa b")
    assert erro in chamar("editar_arquivo", {"nome": "t.txt", "trecho": trecho, "novo": novo})
    assert (pasta / "t.txt").read_text() == "aaa b"


def test_editar_preserva_quebras_do_windows(pasta, chamar, responder):
    responder("s")
    (pasta / "win.txt").write_bytes(b"um\r\ndois\r\ntres\r\n")
    chamar("editar_arquivo", {"nome": "win.txt", "trecho": "um\ndois", "novo": "1\n2"})
    assert (pasta / "win.txt").read_bytes() == b"1\r\n2\r\ntres\r\n"


def test_previa_mostra_caracteres_escondidos(pasta, chamar, responder, capsys):
    responder("n")
    chamar("criar_arquivo", {"nome": "a.txt", "conteudo": "ruim\x1b[2K\rbom\u202e"})
    saida = capsys.readouterr().out
    previa = saida[saida.index("O agente quer"):]
    assert "\\x1b[2K\\rbom\\u202e" in previa
    assert not {"\x1b", "\r", "\u202e"} & set(previa)


def test_registra_no_log(pasta, chamar, responder):
    responder("s")
    chamar("criar_arquivo", CRIAR)
    chamar("editar_arquivo", EDITAR)
    registros = [json.loads(linha) for linha in config.LOG.read_text().splitlines()]
    assert [(r["ferramenta"], r["arquivo"]) for r in registros] == [
        ("criar_arquivo", str(pasta / "novo.txt")), ("editar_arquivo", str(pasta / "ok.txt"))]
    assert all(r["quando"] for r in registros)


def test_sem_log_nao_altera(pasta, chamar, responder, monkeypatch):
    responder("s")
    monkeypatch.setattr(config, "LOG", pasta / "nao_existe" / "log")
    assert chamar("editar_arquivo", EDITAR).startswith("Erro:")
    assert (pasta / "ok.txt").read_text() == "oi"

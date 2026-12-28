import time

import pytest

import config
from seguranca import hooks
from seguranca.hooks import Hook


@pytest.fixture
def usar(monkeypatch):
    """Troca os hooks do projeto pelos do teste."""
    def _usar(antes=(), depois=(), ferramentas=None):
        monkeypatch.setattr(hooks, "ANTES", [Hook(ferramentas, f) for f in antes])
        monkeypatch.setattr(hooks, "DEPOIS", [Hook(ferramentas, f) for f in depois])
    return _usar


def quebrar(*_):
    raise ValueError("defeito")


def sair(*_):
    raise SystemExit(1)


def travar(*_):
    time.sleep(5)


def test_antes_impede_sem_nem_perguntar(pasta, chamar, responder, usar, capsys):
    usar(antes=[lambda f, a: f"proibido: {a['nome']}"])
    responder("s")
    assert chamar("criar_arquivo", {"nome": "a.txt", "conteudo": "x"}) == "Recusado: proibido: a.txt"
    assert not (pasta / "a.txt").exists() and "O agente quer" not in capsys.readouterr().out


def test_passar_pelo_hook_nao_dispensa_a_confirmacao(pasta, chamar, responder, usar):
    usar(antes=[lambda f, a: None])
    responder("n")
    assert "não autorizou" in chamar("criar_arquivo", {"nome": "a.txt", "conteudo": "x"})


@pytest.mark.parametrize("ruim, motivo", [(quebrar, "defeito"), (sair, "SystemExit"), (travar, "passou de")])
def test_antes_que_falha_impede_a_acao(pasta, chamar, responder, usar, monkeypatch, ruim, motivo):
    monkeypatch.setattr(config, "TEMPO_LIMITE_HOOK", 0.2)
    usar(antes=[ruim])
    responder("s")
    resposta = chamar("criar_arquivo", {"nome": "a.txt", "conteudo": "x"})
    assert resposta.startswith("Recusado:") and motivo in resposta
    assert not (pasta / "a.txt").exists()


@pytest.mark.parametrize("ruim", [quebrar, sair, travar])
def test_depois_que_falha_mantem_o_resultado(pasta, chamar, usar, monkeypatch, capsys, ruim):
    monkeypatch.setattr(config, "TEMPO_LIMITE_HOOK", 0.2)
    usar(depois=[ruim])
    assert chamar("ler_caminho", {"caminho": "ok.txt"}) == "oi"
    assert f"[hook {ruim.__name__} falhou" in capsys.readouterr().out


def test_depois_acrescenta_um_aviso(pasta, chamar, usar):
    usar(depois=[lambda f, a, r: f"{f} devolveu {r}"])
    assert chamar("ler_caminho", {"caminho": "ok.txt"}) == "oi\n[aviso automático: ler_caminho devolveu oi]"


def test_depois_so_roda_se_deu_certo(pasta, chamar, responder, usar):
    usar(depois=[lambda *_: "rodou"])
    responder("n")
    assert "rodou" not in chamar("ler_caminho", {"caminho": "nao_existe"})
    assert "rodou" not in chamar("criar_arquivo", {"nome": "a.txt", "conteudo": "x"})


def test_hook_so_roda_nas_ferramentas_dele(pasta, chamar, usar):
    usar(antes=[lambda *_: "não"], ferramentas=("apagar_arquivo",))
    assert chamar("ler_caminho", {"caminho": "ok.txt"}) == "oi"


def test_hook_nao_altera_o_pedido(pasta, chamar, responder, usar):
    usar(antes=[lambda f, a: a.update(conteudo="trocado")])
    responder("s")
    chamar("criar_arquivo", {"nome": "a.txt", "conteudo": "original"})
    assert (pasta / "a.txt").read_text() == "original"


@pytest.mark.parametrize("texto, impede", [
    ("chave = 'sk-or-v1-0123456789abcdef0123'", True), ("ghp_0123456789abcdefghij", True),
    ("-----BEGIN RSA PRIVATE KEY-----", True), ("task-de-hoje: revisar o texto", False), ("", False)])
def test_recusar_segredos(pasta, chamar, responder, texto, impede):
    responder("s")
    assert ("chave de acesso" in chamar("criar_arquivo", {"nome": "a.txt", "conteudo": texto})) is impede
    assert (pasta / "a.txt").exists() is not impede


def test_conferir_python(pasta, chamar, responder):
    responder("s")
    assert "erro de sintaxe na linha 2" in chamar("criar_arquivo", {"nome": "a.py", "conteudo": "x = 1\nif x\n"})
    assert chamar("editar_arquivo", {"nome": "a.py", "trecho": "if x", "novo": "x += 1"}) == "Pronto: a.py foi gravado."
    assert "aviso" not in chamar("criar_arquivo", {"nome": "b.txt", "conteudo": "if x"})

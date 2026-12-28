import json

import pytest

import config
from extensoes import memoria
from nucleo import loop


def test_guarda_em_uma_conversa_e_usa_em_outra(pasta, chamar, responder, modelo, criar_resposta, capsys):
    responder("s")
    assert chamar("guardar_lembranca", {"texto": "prefere respostas\n em tópicos"}).startswith("Pronto")
    assert config.MEMORIA.read_text() == "- prefere respostas em tópicos\n"
    assert "prefere respostas em tópicos" in capsys.readouterr().out  # o usuário viu o texto inteiro
    enviadas = modelo(criar_resposta())
    loop.agente("oi")
    assert "- prefere respostas em tópicos" in enviadas[0][0]["content"]
    assert json.loads(config.LOG.read_text())["ferramenta"] == "guardar_lembranca"


def test_sem_lembrancas_o_prompt_nao_muda(modelo, criar_resposta):
    enviadas = modelo(criar_resposta())
    loop.agente("oi")
    assert enviadas[0][0]["content"] == config.SISTEMA


@pytest.mark.parametrize("ferramenta", ["guardar_lembranca", "esquecer_lembranca"])
def test_nada_muda_sem_confirmacao(chamar, responder, ferramenta):
    config.MEMORIA.write_text("- a\n")
    responder("n")
    assert chamar(ferramenta, {"texto": "b" if "guardar" in ferramenta else "a"}).startswith("Recusado:")
    assert config.MEMORIA.read_text() == "- a\n"


def test_esquece_so_a_escolhida_e_preserva_o_que_o_usuario_escreveu(chamar, responder):
    config.MEMORIA.write_text("# Minhas notas\n- a\ntexto solto\n- b\n")
    responder("s")
    assert chamar("listar_lembrancas", {}) == "- a\n- b"
    assert chamar("esquecer_lembranca", {"texto": "a"}).startswith("Pronto")
    assert config.MEMORIA.read_text() == "# Minhas notas\ntexto solto\n- b\n"
    assert "não encontrada" in chamar("esquecer_lembranca", {"texto": "a"})


def test_guarda_mesmo_se_faltar_a_quebra_no_fim(chamar, responder):
    config.MEMORIA.write_text("- a")
    responder("s")
    chamar("guardar_lembranca", {"texto": "b"})
    assert memoria.ler_lembrancas() == ["a", "b"]


@pytest.mark.parametrize("texto, motivo", [
    ("", "de 1 a"), ("x" * 301, "de 1 a"), ("a", "já está"), ("a senha do banco é 1234", "senha"),
    ("API_KEY=abc", "senha"), ("use sk-or-v1-abcdef0123456789abcdef01", "senha"),
])
def test_recusa_sem_perguntar(chamar, responder, texto, motivo, capsys):
    config.MEMORIA.write_text("- a\n")
    responder("s")
    assert motivo in chamar("guardar_lembranca", {"texto": texto})
    assert "O agente quer" not in capsys.readouterr().out
    assert config.MEMORIA.read_text() == "- a\n"


@pytest.mark.parametrize("texto", ["gosta de senhas fortes", "o projeto se chama agentes-do-zero", "a chave da sala fica com a Ana"])
def test_nao_confunde_texto_comum_com_segredo(texto):
    assert memoria.preparar_lembranca(texto) == texto


def test_memoria_cheia(monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_MEMORIA", 20)
    config.MEMORIA.write_text("- " + "a" * 12 + "\n")
    with pytest.raises(ValueError, match="cheia"):
        memoria.preparar_lembranca("bbbbbb")


def test_corta_e_avisa_se_o_usuario_escreveu_demais(monkeypatch, capsys):
    monkeypatch.setattr(config, "MAX_CARACTERES_MEMORIA", 20)
    config.MEMORIA.write_text("- " + "a" * 100 + "\n")
    assert "a" * 19 not in memoria.resumir_lembrancas()
    assert "cortada em 20" in capsys.readouterr().out


def test_arquivo_ilegivel_nao_impede_a_conversa(capsys):
    config.MEMORIA.write_bytes(b"- \xff\xfe")
    assert memoria.resumir_lembrancas() == ""
    assert "memória ignorada" in capsys.readouterr().out


def test_o_agente_nao_alcanca_o_arquivo_pelas_outras_ferramentas(chamar, responder, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "MEMORIA", tmp_path / ".memoria.md")  # na própria pasta do agente
    config.MEMORIA.write_text("- a\n")
    responder("s")
    assert "ocultos" in chamar("ler_caminho", {"caminho": ".memoria.md"})
    assert "ocultos" in chamar("editar_arquivo", {"nome": ".memoria.md", "trecho": "a", "novo": "b"})

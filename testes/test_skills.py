from pathlib import Path

import pytest

import config
from extensoes import skills
from ferramentas import registro
from nucleo import loop

VALIDA = "---\ndescription: Faz café\n---\n\n# Passos\n1. Ferva a água.\n"


@pytest.fixture
def criar_skill():
    def _criar(nome, conteudo=VALIDA):
        pasta_da_skill = config.PASTA_SKILLS / nome
        pasta_da_skill.mkdir(parents=True)
        (pasta_da_skill / "SKILL.md").write_text(conteudo, encoding="utf-8")
    return _criar


def test_sem_skills_o_prompt_nao_muda():
    assert skills.resumir_skills() == ""


def test_prompt_tem_so_nome_e_descricao(pasta, modelo, criar_resposta, criar_skill):
    criar_skill("cafe")
    enviadas = modelo(criar_resposta())
    loop.agente("que horas são?")
    enviado = str(enviadas[0])
    assert "- cafe: Faz café" in enviado and "Ferva" not in enviado


def test_modelo_carrega_o_texto_completo(pasta, modelo, criar_resposta, criar_skill):
    criar_skill("cafe")
    enviadas = modelo(criar_resposta(ferramenta="carregar_skill", argumentos='{"nome": "cafe"}'), criar_resposta())
    loop.agente("faça um café")
    assert enviadas[1][-1]["content"] == "# Passos\n1. Ferva a água."


@pytest.mark.parametrize("nome", ["nada", "", "../segredo", "cafe/../cafe", "/etc", ".", ["cafe"]])
def test_so_abre_skills_da_pasta(chamar, criar_skill, nome):
    criar_skill("cafe")
    criar_skill("../segredo")
    resposta = chamar("carregar_skill", {"nome": nome})
    assert resposta.startswith("Erro:") and "Ferva" not in resposta


@pytest.mark.parametrize("conteudo", [
    "", "sem cabeçalho", "---\ndescription: x\n", "---\nname: x\n---\ntexto", "---\ndescription:\n---\ntexto",
    "---\ndescription: x\n---\n", "texto antes\n---\ndescription: x\n---\ntexto"])
def test_skill_invalida_e_ignorada_com_aviso(criar_skill, capsys, conteudo):
    criar_skill("cafe")
    criar_skill("ruim", conteudo)
    resumo = skills.resumir_skills()
    assert "cafe" in resumo and "ruim" not in resumo
    assert "[skill ruim ignorada" in capsys.readouterr().out


def test_descricao_com_dois_pontos_e_quebras_do_windows():
    skill = skills.ler_skill("---\r\ndescription: Faz: café\r\n---\r\ntexto\r\n---\r\nfim")
    assert skill == ("Faz: café", "texto\n---\nfim")


def test_skills_do_projeto(monkeypatch):
    """As skills de verdade são válidas e só citam ferramentas que existem."""
    monkeypatch.setattr(config, "PASTA_SKILLS", Path(skills.__file__).parent.parent / "skills")
    validas, invalidas = skills.ler_skills()
    assert "relatorio-municipios" in validas and invalidas == []
    texto = validas["relatorio-municipios"].texto
    for nome in ("salvar_municipios_csv", "listar_municipios", "criar_arquivo"):
        assert nome in texto and nome in registro.FUNCOES

import pytest

import config


def test_lista_so_arquivos_visiveis(pasta, chamar):
    nomes = chamar("ler_caminho", {"caminho": "."}).splitlines()
    assert "ok.txt" in nomes
    assert not {"sub", "sub/", ".env", "link_sub"} & set(nomes)


def test_avisa_que_ha_subpastas_sem_dizer_quais(pasta, chamar):
    assert chamar("ler_caminho", {"caminho": "."}).endswith("\n(há subpastas, mas elas não são acessíveis)")


def test_subpasta_oculta_nao_gera_aviso(pasta, chamar, monkeypatch):
    (pasta / "nova" / ".git").mkdir(parents=True)
    monkeypatch.setattr("ferramentas.PASTA", pasta / "nova")
    assert "subpastas" not in chamar("ler_caminho", {"caminho": "."})


def test_pasta_sem_arquivos(pasta, chamar, monkeypatch):
    monkeypatch.setattr("ferramentas.PASTA", pasta / "vazia")
    (pasta / "vazia").mkdir()
    assert chamar("ler_caminho", {"caminho": "."}) == "(nenhum arquivo)"


def test_le_arquivo(pasta, chamar):
    assert chamar("ler_caminho", {"caminho": "ok.txt"}) == "oi"


@pytest.mark.parametrize("caminho", [
    ".env", "sub", "sub/dentro.txt", "link_sub", "link_dentro", "link_fora", "..", "../fora.txt", "/etc/passwd"])
def test_bloqueia_caminho(pasta, chamar, caminho):
    conteudo = chamar("ler_caminho", {"caminho": caminho})
    assert conteudo.startswith("Erro:")
    assert "segredo" not in conteudo


def test_corta_arquivo_grande(pasta, chamar, monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_ARQUIVO", 1_000)
    (pasta / "exato.txt").write_text("a" * 1_000)
    (pasta / "grande.txt").write_text("a" * 1_001)
    assert chamar("ler_caminho", {"caminho": "exato.txt"}) == "a" * 1_000
    assert chamar("ler_caminho", {"caminho": "grande.txt"}) == "a" * 1_000 + "\n[... arquivo cortado em 1.000 caracteres]"


@pytest.mark.parametrize("argumentos", ["isto não é json", "[]", "{}", '{"outro": 1}', '{"caminho": "nao_existe"}'])
def test_erro_vira_texto_para_o_modelo(pasta, chamar, argumentos):
    assert chamar("ler_caminho", argumentos).startswith("Erro:")

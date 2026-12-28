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
    monkeypatch.setattr("seguranca.pasta.PASTA", pasta / "nova")
    assert "subpastas" not in chamar("ler_caminho", {"caminho": "."})


def test_pasta_sem_arquivos(pasta, chamar, monkeypatch):
    monkeypatch.setattr("seguranca.pasta.PASTA", pasta / "vazia")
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


def test_busca_mostra_arquivo_e_linha(pasta, chamar):
    (pasta / "notas.txt").write_text("primeira\n  Ação aqui\n")
    (pasta / "outro.txt").write_text("AÇÃO")
    assert chamar("buscar_texto", {"texto": "ação"}) == "notas.txt:2: Ação aqui\noutro.txt:1: AÇÃO\n(2 linha(s) no total)"


def test_busca_nao_le_arquivos_bloqueados(pasta, chamar):
    (pasta / "link_oculto").symlink_to(pasta / ".env")
    assert chamar("buscar_texto", {"texto": "segredo"}) == "(nada encontrado)"


def test_busca_trata_o_texto_como_literal(pasta, chamar):
    assert chamar("buscar_texto", {"texto": "o."}) == "(nada encontrado)"


def test_busca_limita_resultados_e_linhas(pasta, chamar, monkeypatch):
    monkeypatch.setattr(config, "MAX_RESULTADOS_BUSCA", 2)
    monkeypatch.setattr(config, "MAX_CARACTERES_LINHA", 5)
    (pasta / "muitos.txt").write_text("alvo-comprido\n" * 3)
    linhas = chamar("buscar_texto", {"texto": "alvo"}).splitlines()
    assert linhas[:2] == ["muitos.txt:1: alvo-", "muitos.txt:2: alvo-"]
    assert "2 de 3" in linhas[2] and len(linhas) == 3


def test_busca_ignora_binario_e_avisa(pasta, chamar):
    (pasta / "foto.bin").write_bytes(b"oi\xff\xfe")
    assert chamar("buscar_texto", {"texto": "oi"}) == "ok.txt:1: oi\n(1 linha(s) no total)\n(1 arquivo(s) que não são texto foram ignorados)"


@pytest.mark.parametrize("texto", ["", "  "])
def test_busca_vazia_e_erro(pasta, chamar, texto):
    assert chamar("buscar_texto", {"texto": texto}).startswith("Erro:")

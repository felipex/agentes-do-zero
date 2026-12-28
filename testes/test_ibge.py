import io
import json
from urllib.error import URLError

import pytest

import config
from ferramentas import ibge


@pytest.fixture
def api(monkeypatch):
    """Troca a internet por uma resposta pronta. Devolve as URLs consultadas."""
    def _api(corpo):
        urls = []

        def abrir(url, timeout):
            urls.append(url)
            if isinstance(corpo, Exception):
                raise corpo
            return io.BytesIO(corpo)
        monkeypatch.setattr(ibge, "urlopen", abrir)
        return urls
    return _api


@pytest.mark.parametrize("uf", ["CE", "ce", " Ce "])
def test_devolve_so_os_nomes_e_o_total(chamar, api, uf):
    urls = api(json.dumps([{"id": 1, "nome": "Abaiara"}, {"id": 2, "nome": "Icó"}]).encode())
    assert chamar("listar_municipios", {"uf": uf}) == "2 município(s) em CE:\nAbaiara\nIcó"
    assert urls == ["https://servicodados.ibge.gov.br/api/v1/localidades/estados/CE/municipios"]


@pytest.mark.parametrize("uf", ["XX", "", "Ceará", "CE/../SP", "CE|SP"])
def test_uf_invalida_nao_chama_a_api(chamar, api, uf):
    urls = api(b"[]")
    assert "UF inválida" in chamar("listar_municipios", {"uf": uf})
    assert urls == []


@pytest.mark.parametrize("corpo", [URLError("sem rede"), TimeoutError("tempo esgotado"), b"<html>manutencao</html>"])
def test_falha_da_api_vira_texto_para_o_modelo(chamar, api, corpo):
    api(corpo)
    assert chamar("listar_municipios", {"uf": "CE"}).startswith("Erro: a API do IBGE")


DOIS = json.dumps([{"nome": "Abaiara"}, {"nome": "Icó, a cidade"}]).encode()


def test_salva_csv_com_confirmacao(pasta, chamar, responder, api, capsys):
    urls = api(DOIS)
    responder("s")
    resposta = chamar("salvar_municipios_csv", {"ufs": ["CE", "ba", "CE"], "nome": "cidades.csv"})
    assert resposta == "Pronto: cidades.csv foi gravado. 4 municípios (CE: 2, BA: 2)"
    assert (pasta / "cidades.csv").read_text(encoding="utf-8") == (
        'uf,municipio\nCE,Abaiara\nCE,"Icó, a cidade"\nBA,Abaiara\nBA,"Icó, a cidade"\n')
    assert len(urls) == 2  # uma consulta por UF, somando a prévia e a gravação
    assert "4 municípios (CE: 2, BA: 2)" in capsys.readouterr().out
    assert "salvar_municipios_csv" in config.LOG.read_text()


def test_previa_do_csv_e_curta(pasta, chamar, responder, api, capsys):
    api(json.dumps([{"nome": f"Cidade {n}"} for n in range(500)]).encode())
    responder("n")
    assert chamar("salvar_municipios_csv", {"ufs": ["CE"], "nome": "c.csv"}).startswith("Recusado:")
    saida = capsys.readouterr().out
    assert "500 municípios" in saida and "Cidade 0" in saida and "Cidade 100" not in saida
    assert not (pasta / "c.csv").exists()


@pytest.mark.parametrize("ufs, nome", [
    (["CE"], "ok.txt"), (["CE"], "existe.csv"), (["CE"], "../c.csv"), (["CE"], "sub/c.csv"), (["CE"], ".c.csv"),
    (["CE", "XX"], "c.csv"), ([], "c.csv")])
def test_csv_invalido_falha_antes_de_consultar_e_perguntar(pasta, chamar, responder, api, monkeypatch, ufs, nome):
    urls = api(DOIS)
    responder("s")
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria pedir confirmação"))
    (pasta / "existe.csv").write_text("original")
    assert chamar("salvar_municipios_csv", {"ufs": ufs, "nome": nome}).startswith("Erro:")
    assert urls == [] and (pasta / "existe.csv").read_text() == "original"


def test_falha_no_meio_nao_grava_csv_incompleto(pasta, chamar, responder, monkeypatch):
    def abrir(url, timeout):
        if "/BA/" in url:
            raise URLError("sem rede")
        return io.BytesIO(DOIS)
    monkeypatch.setattr(ibge, "urlopen", abrir)
    responder("s")
    assert chamar("salvar_municipios_csv", {"ufs": ["CE", "BA"], "nome": "c.csv"}).startswith("Erro:")
    assert not (pasta / "c.csv").exists()

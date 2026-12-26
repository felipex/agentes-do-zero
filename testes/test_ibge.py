import io
import json
from urllib.error import URLError

import pytest

import ibge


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

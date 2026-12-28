from types import SimpleNamespace

import pytest
from openai import APIConnectionError

import agente
import config
from nucleo import chave

DADOS = {"label": "sk-or-v1-abc...xyz", "creator_user_id": "user_1", "limit": 5, "limit_remaining": 4.25,
         "usage": 0.75, "usage_daily": 0.0123, "usage_monthly": 0.5}


@pytest.fixture
def provedor(monkeypatch):
    """Um OpenRouter falso, que devolve `corpo` ou lança o erro. Anota os caminhos pedidos."""
    def _provedor(corpo):
        pedidos = []

        class Cliente:
            def __init__(self, **_):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def get(self, caminho, cast_to):
                pedidos.append(caminho)
                if isinstance(corpo, Exception):
                    raise corpo
                return corpo
        monkeypatch.setattr(config, "BASE_URL", "https://openrouter.ai/api/v1")
        monkeypatch.setattr(chave, "OpenAI", Cliente)
        return pedidos
    return _provedor


def test_mostra_dia_mes_e_restante_sem_dados_da_conta(provedor):
    pedidos = provedor({"data": DADOS})
    texto = chave.consultar_chave()
    assert pedidos == ["/key"]
    assert "US$ 0,0123" in texto and "US$ 0,5000" in texto and "US$ 4,2500 de US$ 5,0000" in texto
    assert "sk-" not in texto and "user_1" not in texto and "chave-falsa" not in texto


def test_chave_sem_limite(provedor):
    provedor({"data": DADOS | {"limit": None, "limit_remaining": None}})
    assert "sem limite definido" in chave.consultar_chave()


@pytest.mark.parametrize("corpo", [{}, None, {"data": None}, {"data": {"limit": 5}}, {"data": DADOS | {"usage_daily": "x"}}])
def test_formato_inesperado(provedor, corpo):
    provedor(corpo)
    assert "formato inesperado" in chave.consultar_chave()


@pytest.mark.parametrize("endereco", ["https://api.openai.com/v1", "https://openrouter.ai.exemplo.com/v1"])
def test_outro_provedor_avisa_sem_consultar(provedor, monkeypatch, endereco):
    pedidos = provedor({"data": DADOS})
    monkeypatch.setattr(config, "BASE_URL", endereco)
    assert "só existe no OpenRouter" in chave.consultar_chave()
    assert pedidos == []


def test_na_conversa_e_com_erro_da_api(provedor, digitar, capsys):
    provedor({"data": DADOS})
    digitar("/gasto")
    agente.conversar()
    assert "US$ 0,0123" in capsys.readouterr().out
    provedor(APIConnectionError(request=SimpleNamespace(headers={})))
    digitar("/gasto")
    agente.conversar()
    assert "[erro da API]" in capsys.readouterr().out

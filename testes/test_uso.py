import pytest

import config
from nucleo.uso import Uso, mostrar_painel, registrar_uso, verificar_orcamento


def test_soma_a_sessao_e_guarda_a_ultima_chamada(criar_resposta):
    uso = Uso()
    registrar_uso(uso, criar_resposta(custo=0.001))
    registrar_uso(uso, criar_resposta(custo=0.002))
    assert (uso.contexto, uso.cache, uso.saida, uso.custo) == (3200, 256, 180, 0.002)
    assert (uso.total_entrada, uso.total_saida) == (6400, 360)
    assert uso.total_custo == pytest.approx(0.003)
    assert not uso.estimado


def test_estima_quando_o_provedor_nao_informa(criar_resposta, monkeypatch):
    monkeypatch.setattr(config, "PRECO_ENTRADA", 1.0)
    monkeypatch.setattr(config, "PRECO_SAIDA", 2.0)
    uso = Uso()
    registrar_uso(uso, criar_resposta(custo=None))
    assert uso.custo == pytest.approx(0.00356)
    assert uso.estimado


def test_custo_informado_tem_prioridade_sobre_a_estimativa(criar_resposta, monkeypatch):
    monkeypatch.setattr(config, "PRECO_ENTRADA", 1.0)
    monkeypatch.setattr(config, "PRECO_SAIDA", 2.0)
    uso = Uso()
    registrar_uso(uso, criar_resposta(custo=0))
    assert uso.custo == 0 and not uso.estimado


def test_resposta_sem_usage(criar_resposta):
    uso = Uso()
    registrar_uso(uso, criar_resposta(com_uso=False))
    assert uso.custo is None and uso.total_entrada == 0


@pytest.mark.parametrize("uso, para", [
    (Uso(total_custo=0.049), False), (Uso(total_custo=0.05), True), (Uso(custo=None), True)])
def test_orcamento(uso, para):
    assert (verificar_orcamento(uso) is not None) == para


@pytest.mark.parametrize("modelo", ["modelo/teste", "x" * 90])
def test_painel_alinhado(capsys, monkeypatch, modelo):
    monkeypatch.setattr(config, "MODELO", modelo)
    mostrar_painel(Uso(contexto=3200, saida=180, custo=0.001, total_custo=0.002), 2)
    linhas = capsys.readouterr().out.splitlines()
    assert len({len(linha) for linha in linhas}) == 1
    assert "passo 2" in linhas[0] and modelo in linhas[0]
    assert "3.200 / 1.000.000 tokens (0,3%)" in linhas[1]
    assert "US$ 0,001000" in linhas[4]

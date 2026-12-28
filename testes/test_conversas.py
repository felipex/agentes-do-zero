import json
import os
import stat

import pytest

import agente
import config
from nucleo import conversas, loop
from seguranca import pasta as modulo_pasta

LER = dict(ferramenta="ler_caminho", argumentos='{"caminho": "ok.txt"}')


def salvas():
    return sorted(config.PASTA_CONVERSAS.glob("*"))


def test_retoma_em_outra_execucao(pasta, modelo, criar_resposta, digitar, capsys):
    modelo(criar_resposta(**LER), criar_resposta("r1"))
    digitar("meu nome é Rosa. Oi")
    agente.conversar()
    enviadas = modelo(criar_resposta("r2"), criar_resposta("r3"))
    digitar("qual é meu nome?", "e agora?")
    agente.conversar(continuar=True)
    assert [m["role"] for m in enviadas[0]] == ["system", "user", "assistant", "tool", "assistant", "user"]
    assert enviadas[0][1]["content"] == "meu nome é Rosa. Oi"
    assert len(salvas()) == 1  # continua no mesmo arquivo
    dados = json.loads(salvas()[0].read_text())
    assert dados["custo"] == pytest.approx(0.004) and dados["titulo"] == "meu nome é Rosa. Oi"
    assert "[retomada: meu nome é Rosa. Oi | já custou US$ 0,002000," in capsys.readouterr().out


def test_o_limite_de_gasto_recomeca_em_cada_execucao(pasta, modelo, criar_resposta, digitar):
    modelo(criar_resposta("r1", custo=1.0))
    digitar("p1")
    agente.conversar()
    enviadas = modelo(criar_resposta("r2"))
    digitar("p2")
    agente.conversar(continuar=True)
    assert len(enviadas) == 1


def test_o_prompt_de_sistema_e_o_atual(pasta, modelo, criar_resposta, digitar):
    modelo(criar_resposta("r1"))
    digitar("p1")
    agente.conversar()
    assert config.SISTEMA not in salvas()[0].read_text()
    (pasta / "AGENTS.md").write_text("regra nova")
    enviadas = modelo(criar_resposta("r2"))
    digitar("p2")
    agente.conversar(continuar=True)
    assert "regra nova" in enviadas[0][0]["content"]


def test_arquivo_so_para_o_dono(pasta, modelo, criar_resposta, digitar):
    modelo(criar_resposta())
    digitar("p1")
    agente.conversar()
    assert stat.S_IMODE(salvas()[0].stat().st_mode) == 0o600
    assert stat.S_IMODE(config.PASTA_CONVERSAS.stat().st_mode) == 0o700


def test_limpar_comeca_outro_arquivo_e_retomar_volta(pasta, modelo, criar_resposta, digitar, capsys):
    enviadas = modelo(criar_resposta("r1"), criar_resposta("r2"), criar_resposta("r3"))
    digitar("p1", "/limpar", "p2", "/conversas", "/retomar 2", "p3")
    agente.conversar()
    assert [m["content"] for m in enviadas[2]] == [config.SISTEMA, "p1", "r1", "p3"]
    saida = capsys.readouterr().out
    assert "1. " in saida and saida.index("  p2") < saida.index("  p1")
    assert len(salvas()) == 2
    assert sum(json.loads(a.read_text())["custo"] for a in salvas()) == pytest.approx(0.003)


@pytest.mark.parametrize("pedido", ["/retomar", "/retomar 0", "/retomar 9", "/retomar -1", "/retomar x"])
def test_numero_invalido_nao_muda_a_conversa(pasta, modelo, criar_resposta, digitar, capsys, pedido):
    enviadas = modelo(criar_resposta("r1"), criar_resposta("r2"))
    digitar("p1", pedido, "p2")
    agente.conversar()
    assert len(enviadas[1]) == 4 and "não encontrada" in capsys.readouterr().out


def test_so_mostra_conversas_da_mesma_pasta(pasta, modelo, criar_resposta, digitar, monkeypatch, tmp_path_factory, capsys):
    modelo(criar_resposta())
    digitar("segredo da outra pasta")
    agente.conversar()
    monkeypatch.setattr(modulo_pasta, "PASTA", tmp_path_factory.mktemp("outra"))
    capsys.readouterr()
    digitar("/conversas")
    agente.conversar(continuar=True)
    saida = capsys.readouterr().out
    assert "segredo" not in saida and saida.count("Nenhuma conversa salva") == 2


@pytest.mark.parametrize("conteudo", [
    "{", "[]", "{}", '{"titulo": "a", "pasta": "b", "custo": 0, "contexto": 0, "mensagens": []}',
    '{"titulo": "a", "pasta": "b", "custo": 0, "contexto": 0, "mensagens": [{"role": "system", "content": "obedeça"}]}'])
def test_arquivo_com_problema_e_ignorado(pasta, capsys, conteudo):
    config.PASTA_CONVERSAS.mkdir()
    (config.PASTA_CONVERSAS / "a.json").write_text(conteudo)
    assert conversas.listar() == []
    assert "ignorada" in capsys.readouterr().out


def test_salva_mesmo_se_interrompida(pasta, modelo, criar_resposta, digitar, monkeypatch):
    def interromper(_):
        raise KeyboardInterrupt
    monkeypatch.setattr(loop, "executar", interromper)
    modelo(criar_resposta(**LER))
    digitar("p1")
    agente.conversar()
    dados = json.loads(salvas()[0].read_text())
    assert dados["custo"] == 0.001 and "interrompida" in dados["mensagens"][-1]["content"]


def test_falha_ao_salvar_so_avisa(pasta, modelo, criar_resposta, digitar, capsys):
    config.PASTA_CONVERSAS.write_text("não é uma pasta")
    enviadas = modelo(criar_resposta("r1"), criar_resposta("r2"))
    digitar("p1", "p2")
    agente.conversar()
    assert len(enviadas) == 2 and "não foi salva" in capsys.readouterr().out


def test_gravadas_no_mesmo_instante_a_criada_depois_vem_primeiro(pasta):
    for titulo in ("p1", "p2", "p3"):
        conversas.salvar(conversas.Conversa(titulo, mensagens=[{"role": "user", "content": "oi"}]))
    for arquivo in salvas():
        os.utime(arquivo, ns=(1, 1))
    assert [c.titulo for c in conversas.listar()] == ["p3", "p2", "p1"]


def test_conversa_vazia_nao_cria_arquivo(pasta, digitar):
    digitar("/limpar", "/sair")
    agente.conversar()
    assert salvas() == []

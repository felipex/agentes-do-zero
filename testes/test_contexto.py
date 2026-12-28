from types import SimpleNamespace

import pytest
from openai import APIConnectionError

import config
from nucleo import contexto, loop
from nucleo.contexto import ABERTURA, REMOVIDO, achar_corte, transcrever
from nucleo.uso import Uso


def pedido(numero, resultado="r"):
    return [{"role": "assistant", "tool_calls": [{"id": f"c{numero}", "type": "function",
                                                  "function": {"name": "ler_caminho", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": f"c{numero}", "content": resultado}]


def conversa(tamanho=3000):
    return [{"role": "system", "content": "sistema"}, {"role": "user", "content": "meu nome é Rosa"},
            *pedido(1, "a" * tamanho), {"role": "assistant", "content": "li"}, {"role": "user", "content": "e agora?"},
            *pedido(2, "b" * tamanho), {"role": "assistant", "content": "li de novo"}]


def valido(mensagens):
    """O que a API exige: todo resultado vem logo depois do pedido dele."""
    pendentes = []
    for m in mensagens:
        if m["role"] == "tool":
            assert m["tool_call_id"] in pendentes
            pendentes.remove(m["tool_call_id"])
        else:
            assert not pendentes
            pendentes = [c["id"] for c in m.get("tool_calls", [])]
    assert not pendentes


@pytest.fixture
def cliente(modelo):
    """Um cliente com respostas prontas, como o `agente` criaria."""
    def _cliente(*respostas):
        enviadas = modelo(*respostas)
        return loop.OpenAI(), enviadas
    return _cliente


@pytest.fixture
def recentes(monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_RECENTES", 3500)
    monkeypatch.setattr(config, "MIN_CARACTERES_RESUMO", 1000)


def test_corte_nunca_separa_pedido_de_resultado(monkeypatch):
    mensagens = conversa()
    for limite in range(0, 8000, 50):
        monkeypatch.setattr(config, "MAX_CARACTERES_RECENTES", limite)
        corte = achar_corte(mensagens)
        assert 1 <= corte < len(mensagens)
        valido(mensagens[corte:])
        valido(mensagens[:corte])


def test_o_ultimo_grupo_fica_mesmo_que_seja_enorme(monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_RECENTES", 10)
    mensagens = conversa()[:-1]
    assert mensagens[achar_corte(mensagens):] == mensagens[-2:]


def test_troca_a_parte_antiga_pelo_resumo(cliente, criar_resposta, recentes, capsys):
    api, enviadas = cliente(criar_resposta("- O usuário se chama Rosa", custo=0.002))
    mensagens, uso = conversa(), Uso(contexto=60_000)
    fim = mensagens[-3:]
    contexto.ajustar_contexto(api, mensagens, uso)
    assert mensagens[0] == {"role": "system", "content": "sistema"}
    assert mensagens[1] == {"role": "user", "content": ABERTURA + "- O usuário se chama Rosa"}
    assert mensagens[-3:] == fim
    valido(mensagens)
    assert uso.total_custo == 0.002 and uso.contexto == 0
    assert "viraram um resumo" in capsys.readouterr().out
    assert "meu nome é Rosa" in enviadas[0][1]["content"]


def test_a_pergunta_atual_nunca_e_resumida(cliente, criar_resposta, recentes):
    api, _ = cliente(criar_resposta("resumo"))
    atual = {"role": "user", "content": "faça tudo isso"}
    mensagens = [*conversa(), atual, *pedido(3, "c" * 3000), *pedido(4, "d" * 3000)]
    contexto.ajustar_contexto(api, mensagens, Uso(contexto=60_000), atual)
    assert [m["role"] for m in mensagens] == ["system", "user", "user", "assistant", "tool"]
    assert mensagens[2] is atual
    valido(mensagens)


@pytest.mark.parametrize("ruim", [
    dict(texto=""), dict(texto="cortado", motivo="length"), dict(texto="x" * 50_000)])
def test_resumo_ruim_volta_ao_descarte(cliente, criar_resposta, recentes, capsys, ruim):
    api, _ = cliente(criar_resposta(custo=0.002, **ruim))
    mensagens, uso = conversa(), Uso(contexto=60_000)
    contexto.ajustar_contexto(api, mensagens, uso)
    assert len(mensagens) == len(conversa()) and mensagens[3]["content"] == REMOVIDO
    assert uso.total_custo == 0.002  # já foi pago
    assert "removido(s)" in capsys.readouterr().out


def test_erro_da_api_no_resumo_no_meio_da_pergunta_mantem_os_recentes(recentes):
    class Fora:
        def create(self, **_):
            raise APIConnectionError(request=SimpleNamespace(headers={}))
    api = type("C", (), {"chat": type("H", (), {"completions": Fora()})})
    atual = {"role": "user", "content": "leia"}
    mensagens = [*conversa(), atual, *pedido(3, "c" * 3000)]
    contexto.ajustar_contexto(api, mensagens, Uso(contexto=60_000), atual)
    assert mensagens[3]["content"] == REMOVIDO and mensagens[-1]["content"] == "c" * 3000


def test_sem_orcamento_nao_paga_resumo(cliente, recentes):
    api, enviadas = cliente()
    mensagens = conversa()
    contexto.ajustar_contexto(api, mensagens, Uso(contexto=60_000, total_custo=1.0))
    assert enviadas == [] and mensagens[3]["content"] == REMOVIDO


def test_abaixo_do_limite_ou_com_pouco_a_resumir_nada_e_pago(cliente):
    api, enviadas = cliente()
    mensagens = conversa(10)
    contexto.ajustar_contexto(api, mensagens, Uso(contexto=50_000))
    contexto.ajustar_contexto(api, mensagens, Uso(contexto=60_000))
    assert enviadas == [] and mensagens == conversa(10)


def test_transcricao_corta_resultados_longos_e_mostra_pedidos():
    texto = transcrever(conversa(9000)[1:4])
    assert "USUÁRIO: meu nome é Rosa" in texto and "[pediu ler_caminho({})]" in texto and "[... resto omitido" in texto
    assert len(texto) < 2300


def test_resume_no_meio_de_uma_pergunta(pasta, modelo, criar_resposta, monkeypatch):
    monkeypatch.setattr(config, "MAX_CONTEXTO", 3000)  # as respostas de teste informam 3200
    monkeypatch.setattr(config, "MAX_CARACTERES_RECENTES", 10)
    monkeypatch.setattr(config, "MIN_CARACTERES_RESUMO", 100)
    (pasta / "grande.txt").write_text("z" * 5000)
    ler = criar_resposta(ferramenta="ler_caminho", argumentos='{"caminho": "grande.txt"}')
    enviadas = modelo(ler, ler, criar_resposta("li o arquivo"), criar_resposta("pronto"))
    assert loop.agente("leia duas vezes") == "pronto"
    ultima = enviadas[-1]
    assert ultima[1]["content"] == ABERTURA + "li o arquivo" and ultima[2]["content"] == "leia duas vezes"
    valido(ultima)


def test_resumo_que_estoura_o_limite_de_gasto_para_a_sessao(pasta, modelo, criar_resposta, recentes):
    enviadas = modelo(criar_resposta("resumo", custo=1.0))
    uso = Uso(contexto=60_000)
    assert "limite de gasto" in loop.agente("oi", conversa(), uso)
    assert len(enviadas) == 1

"""Peças comuns aos testes. Nenhum teste chama a API real nem gasta créditos."""
import json
import sys
from types import SimpleNamespace

import pytest
from openai.types.chat import ChatCompletion, ChatCompletionChunk

import config
from extensoes import cliente_mcp
from ferramentas import ibge, registro
from nucleo import loop

sys.path.append(str(cliente_mcp.RAIZ / "servidores_mcp"))  # os servidores não fazem parte do projeto
import siorg  # noqa: E402


@pytest.fixture(autouse=True)
def ambiente_isolado(monkeypatch, tmp_path):
    """Chave falsa, endereço local sem servidor e limites fixos, seja qual for o config.py."""
    ibge.buscar_municipios.cache_clear()
    siorg.GUARDADAS.clear()
    for modulo in (ibge, siorg):
        monkeypatch.setattr(modulo, "urlopen", lambda *_, **__: pytest.fail("teste tentou acessar a internet"))
    monkeypatch.setenv("LLM_API_KEY", "chave-falsa")
    monkeypatch.setenv("SIORG_MCP_CHAVE", "chave-siorg-falsa-com-mais-de-32-caracteres")
    monkeypatch.setattr(config, "BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setattr(config, "MODELO", "modelo/teste")
    monkeypatch.setattr(config, "JANELA", 1_000_000)
    monkeypatch.setattr(config, "LOG", tmp_path / "alteracoes.log")
    monkeypatch.setattr(config, "MEMORIA", tmp_path / "memoria.md")
    monkeypatch.setattr(config, "PASTA_CONVERSAS", tmp_path / ".conversas")
    monkeypatch.setattr(config, "MAX_CONVERSAS_LISTADAS", 10)
    monkeypatch.setattr(config, "MAX_CARACTERES_LEMBRANCA", 300)
    monkeypatch.setattr(config, "MAX_CARACTERES_MEMORIA", 4_000)
    monkeypatch.setattr(config, "TEMPO_LIMITE_MCP", 15)
    monkeypatch.setattr(config, "MAX_FERRAMENTAS_MCP", 20)
    monkeypatch.setattr(config, "MAX_CARACTERES_FERRAMENTA_MCP", 4_000)
    monkeypatch.setattr(config, "TEMPO_LIMITE_COMANDO", 30)
    monkeypatch.setattr(config, "TEMPO_LIMITE_HOOK", 5)
    monkeypatch.setattr(config, "MAX_CARACTERES_SAIDA", 10_000)
    monkeypatch.setattr(config, "MAX_CARACTERES_INSTRUCOES", 8_000)
    monkeypatch.setattr(config, "PASTA_SKILLS", tmp_path / "skills")
    monkeypatch.setattr("seguranca.pasta.PASTA", tmp_path)  # nunca a pasta real do projeto
    monkeypatch.setattr(config, "MAX_PASSOS", 10)
    monkeypatch.setattr(config, "MAX_TENTATIVAS", 0)
    monkeypatch.setattr(config, "MAX_CONTEXTO", 50_000)
    monkeypatch.setattr(config, "MAX_CARACTERES_RECENTES", 40_000)
    monkeypatch.setattr(config, "MIN_CARACTERES_RESUMO", 4_000)
    monkeypatch.setattr(config, "MAX_CARACTERES_RESULTADO_RESUMO", 2_000)
    monkeypatch.setattr(config, "MAX_CARACTERES_ARQUIVO", 20_000)
    monkeypatch.setattr(config, "MAX_RESULTADOS_BUSCA", 50)
    monkeypatch.setattr(config, "MAX_CARACTERES_LINHA", 200)
    monkeypatch.setattr(config, "MAX_CUSTO", 0.05)
    monkeypatch.setattr(config, "PRECO_ENTRADA", None)
    monkeypatch.setattr(config, "PRECO_SAIDA", None)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Uma pasta com arquivo comum, oculto, subpasta e links, com um segredo do lado de fora."""
    raiz = tmp_path / "raiz"
    (raiz / "sub").mkdir(parents=True)
    (raiz / "ok.txt").write_text("oi")
    (raiz / ".env").write_text("segredo")
    (raiz / "sub" / "dentro.txt").write_text("segredo")
    (tmp_path / "fora.txt").write_text("segredo")
    (raiz / "link_fora").symlink_to(tmp_path / "fora.txt")
    (raiz / "link_sub").symlink_to(raiz / "sub")
    (raiz / "link_dentro").symlink_to(raiz / "sub" / "dentro.txt")
    monkeypatch.setattr("seguranca.pasta.PASTA", raiz.resolve())
    return raiz


@pytest.fixture
def chamar():
    """Executa uma ferramenta como o modelo pediria e devolve o texto que ele receberia."""
    def _chamar(nome, argumentos):
        texto = argumentos if isinstance(argumentos, str) else json.dumps(argumentos)
        chamada = SimpleNamespace(id="c1", function=SimpleNamespace(name=nome, arguments=texto))
        mensagem = registro.executar(chamada)
        assert mensagem["role"] == "tool" and mensagem["tool_call_id"] == "c1"
        return mensagem["content"]
    return _chamar


@pytest.fixture
def responder(monkeypatch):
    """Simula o usuário no terminal, respondendo à confirmação."""
    def _responder(texto, interativo=True):
        def entrada(_):
            if texto is None:
                raise EOFError
            return texto
        monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: interativo))
        monkeypatch.setattr("builtins.input", entrada)
    return _responder


@pytest.fixture
def criar_resposta():
    """Monta uma resposta da API. Com `ferramenta`, o modelo pede para usá-la; sem, ele responde."""
    def _criar(texto="fim", ferramenta=None, argumentos="{}", custo=0.001, motivo=None, com_uso=True):
        mensagem = {"role": "assistant", "content": texto}
        if ferramenta:
            mensagem = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": ferramenta, "arguments": argumentos}}]}
        dados = {"id": "r1", "object": "chat.completion", "created": 1, "model": "modelo/teste", "choices": [
            {"index": 0, "finish_reason": motivo or ("tool_calls" if ferramenta else "stop"), "message": mensagem}]}
        if com_uso:
            dados["usage"] = {"prompt_tokens": 3200, "completion_tokens": 180, "total_tokens": 3380,
                              "prompt_tokens_details": {"cached_tokens": 256}}
            if custo is not None:
                dados["usage"]["cost"] = custo
        return ChatCompletion.model_validate(dados)
    return _criar


class Pedacos:
    """Uma resposta pronta entregue em pedaços, como no streaming."""
    def __init__(self, resposta):
        self.pedacos, self.fechado = [resposta], False
        if isinstance(resposta, ChatCompletion):
            dados = resposta.model_dump(exclude_none=True)
            escolha, uso = dados["choices"][0], dados.get("usage")
            texto, deltas = escolha["message"].get("content"), []
            if texto is not None:
                deltas += [{"content": texto[:2]}, {"content": texto[2:]}]
            for i, c in enumerate(escolha["message"].get("tool_calls", [])):
                argumentos = c["function"]["arguments"]
                deltas += [{"tool_calls": [{"index": i, "id": c["id"], "type": "function",
                                            "function": {"name": c["function"]["name"], "arguments": ""}}]},
                           *({"tool_calls": [{"index": i, "function": {"arguments": a}}]}
                             for a in (argumentos[:3], argumentos[3:]))]
            self.pedacos = [montar_pedaco(d) for d in deltas]
            self.pedacos.append(montar_pedaco({}, escolha["finish_reason"], uso))

    def __iter__(self):
        for pedaco in self.pedacos:
            if isinstance(pedaco, BaseException):
                raise pedaco
            yield pedaco

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechado = True


def montar_pedaco(delta, fim=None, uso=None):
    return ChatCompletionChunk.model_validate({
        "id": "r1", "object": "chat.completion.chunk", "created": 1, "model": "modelo/teste", "usage": uso,
        "choices": [{"index": 0, "delta": {"role": "assistant", **delta}, "finish_reason": fim}]})


@pytest.fixture
def modelo(monkeypatch):
    """Troca o cliente da API por respostas prontas. Devolve as mensagens enviadas em cada chamada."""
    def _modelo(*respostas):
        fila, enviadas = list(respostas), []

        def create(**kwargs):
            enviadas.append(list(kwargs["messages"]))
            resposta = fila.pop(0)
            return Pedacos(resposta) if kwargs.get("stream") else resposta
        cliente = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        monkeypatch.setattr(loop, "OpenAI", lambda **_: cliente)
        return enviadas
    return _modelo


@pytest.fixture
def digitar(monkeypatch):
    """Simula o que o usuário digita na conversa. Uma exceção na lista é lançada; no fim, Ctrl+D."""
    def _digitar(*entradas):
        fila = [*entradas, EOFError()]

        def entrada(_):
            item = fila.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item
        monkeypatch.setattr("builtins.input", entrada)
    return _digitar

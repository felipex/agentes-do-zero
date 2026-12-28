import json
import os
import sys
import time
from datetime import datetime

import pytest

import config
from extensoes import cliente_mcp
from extensoes.cliente_mcp import Permitido
from ferramentas import registro
from nucleo import loop
from seguranca import permissoes
from seguranca.permissoes import Regra

EXEMPLO = cliente_mcp.SERVIDORES["exemplo"]._replace(confiavel=False)
SOMAR = "mcp__exemplo__somar"

# Base dos servidores falsos: responde discover e lista; `chamar(pedido)` decide o resto.
FALSO = """
import json, os, sys, time
FERRAMENTAS = [{"name": "f", "inputSchema": {"type": "object"}}]
def texto(t): return {"content": [{"type": "text", "text": t}]}
def chamar(pedido): return texto("ok")
def descobrir(pedido): return {"supportedVersions": ["2026-07-28"], "capabilities": {"tools": {}}}
def listar(pedido): return {"tools": FERRAMENTAS}
%s
for linha in sys.stdin:
    p = json.loads(linha)
    r = {"server/discover": descobrir, "tools/list": listar, "tools/call": chamar}[p["method"]](p)
    print(json.dumps({"jsonrpc": "2.0", "id": p["id"], **(r if "error" in r else {"result": r})}), flush=True)
"""


@pytest.fixture
def conectar(monkeypatch):
    def _conectar(**servidores):
        prontos = {n: Permitido([sys.executable, "-c", FALSO % s], None) if isinstance(s, str) else s for n, s in servidores.items()}
        monkeypatch.setattr(cliente_mcp, "SERVIDORES", prontos)
        registro.conectar_mcp()
    yield _conectar
    registro.desconectar_mcp()


def nomes():
    return [f["function"]["name"] for f in registro.FERRAMENTAS]


def test_lista_e_usa_o_servidor_de_exemplo(pasta, conectar, chamar, responder, capsys):
    conectar(exemplo=EXEMPLO)
    assert "[MCP exemplo: 2 ferramenta(s)]" in capsys.readouterr().out
    responder("s")
    assert chamar(SOMAR, {"a": 2, "b": 3.5}) == "5.5"
    assert f"{datetime.now():%d/%m/%Y}" in chamar("mcp__exemplo__data_de_hoje", {})
    saida = capsys.readouterr().out
    assert "servidor MCP: exemplo" in saida and "'a': 2" in saida
    assert [json.loads(linha)["ferramenta"] for linha in config.LOG.read_text().splitlines()] == [
        SOMAR, "mcp__exemplo__data_de_hoje"]


def test_o_modelo_recebe_e_usa_a_ferramenta(pasta, conectar, modelo, criar_resposta, responder):
    conectar(exemplo=EXEMPLO)
    responder("s")
    enviadas = modelo(criar_resposta(ferramenta=SOMAR, argumentos='{"a": 1, "b": 2}'), criar_resposta())
    loop.agente("some 1 e 2")
    assert enviadas[1][-1]["content"] == "3"
    assert SOMAR in nomes()


@pytest.mark.parametrize("texto, interativo", [("n", True), ("s", False)])
def test_sem_autorizacao_nao_chama(pasta, conectar, chamar, responder, texto, interativo):
    conectar(falso="def chamar(p): open('/dev/null'); sys.exit(1)")
    responder(texto, interativo)
    assert chamar("mcp__falso__f", {}).startswith("Recusado:")
    assert not config.LOG.exists()


def test_toda_ferramenta_mcp_comeca_com_confirmacao(conectar):
    conectar(exemplo=EXEMPLO)
    mcp = [n for n in nomes() if n.startswith("mcp__")]
    assert len(mcp) == 2 and {permissoes.REGRAS[n] for n in mcp} == {Regra.CONFIRMAR}


def test_servidor_confiavel_executa_sem_perguntar(pasta, conectar, chamar, responder):
    conectar(exemplo=EXEMPLO._replace(confiavel=True), falso="")
    responder("n")
    assert chamar(SOMAR, {"a": 1, "b": 2}) == "3"
    assert SOMAR in config.LOG.read_text()  # não pergunta, mas continua registrando
    assert chamar("mcp__falso__f", {}).startswith("Recusado:")  # a confiança não passa para os outros


def test_regra_do_usuario_vale_mais_que_a_confianca(pasta, conectar, chamar, responder, monkeypatch):
    monkeypatch.setitem(permissoes.REGRAS, SOMAR, Regra.CONFIRMAR)
    conectar(exemplo=EXEMPLO._replace(confiavel=True))
    responder("n")
    assert chamar(SOMAR, {"a": 1, "b": 2}).startswith("Recusado:")


def test_so_os_nossos_servidores_sao_confiaveis():
    assert {nome for nome, p in cliente_mcp.SERVIDORES.items() if p.confiavel} == {"exemplo", "siorg_mcp"}


def test_regra_definida_pelo_usuario_e_respeitada(pasta, conectar, chamar, monkeypatch):
    monkeypatch.setitem(permissoes.REGRAS, SOMAR, Regra.PERMITIR)
    conectar(exemplo=EXEMPLO)
    assert chamar(SOMAR, {"a": 1, "b": 1}) == "2"
    registro.desconectar_mcp()
    assert permissoes.REGRAS[SOMAR] is Regra.PERMITIR


def test_desconectar_remove_tudo(conectar, chamar):
    antes = (nomes(), dict(registro.FUNCOES), dict(registro.PREVIAS), dict(permissoes.REGRAS))
    conectar(exemplo=EXEMPLO)
    registro.desconectar_mcp()
    assert antes == (nomes(), registro.FUNCOES, registro.PREVIAS, permissoes.REGRAS)
    assert chamar(SOMAR, {"a": 1, "b": 1}).startswith("Recusado:")  # fora da lista, nada é iniciado


def test_erro_da_ferramenta_e_do_protocolo(pasta, conectar, chamar, responder):
    conectar(exemplo=EXEMPLO, falso="def chamar(p): return {'error': {'code': -32602, 'message': 'recusei'}}")
    responder("s")
    assert chamar(SOMAR, {"a": "x", "b": 1}) == "Erro: a e b precisam ser números"
    assert "recusei" in chamar("mcp__falso__f", {})


def test_nao_entrega_segredos_ao_servidor(pasta, conectar, chamar, responder, monkeypatch):
    monkeypatch.setenv("OUTRO_TOKEN", "segredo")
    conectar(falso="def chamar(p): return texto(str(dict(os.environ)))")
    responder("s")
    resposta = chamar("mcp__falso__f", {})
    assert "PATH" in resposta
    assert not any(s in resposta for s in ("LLM_API_KEY", "chave-falsa", "OUTRO_TOKEN", "SIORG_MCP_CHAVE"))


@pytest.mark.parametrize("ruim, motivo", [
    ("sys.exit()", "encerrou"),
    ("def descobrir(p): return {'error': {'code': -32601, 'message': 'x'}}", "versão antiga"),
    ("def descobrir(p): return {'supportedVersions': ['2099-01-01'], 'capabilities': {}}", "não fala a versão"),
    ("def descobrir(p): return {}", "fora do protocolo"),
    ("def listar(p): return {'tools': 'x'}", "fora do protocolo"),
])
def test_servidor_ruim_nao_impede_os_outros(conectar, capsys, ruim, motivo):
    conectar(ruim=ruim, exemplo=EXEMPLO)
    saida = capsys.readouterr().out
    assert "[MCP ruim não conectou:" in saida and motivo in saida
    assert SOMAR in nomes() and not any("ruim" in n for n in nomes())


def test_programa_que_nao_existe(conectar, capsys):
    conectar(nada=Permitido(["programa-que-nao-existe"], None))
    assert "[MCP nada não conectou:" in capsys.readouterr().out


def test_servidor_travado_e_encerrado_e_volta_no_proximo_pedido(pasta, conectar, chamar, responder, monkeypatch):
    marca = pasta / "travou"
    conectar(falso=f"""
def chamar(p):
    if not os.path.exists({str(marca)!r}):
        open({str(marca)!r}, 'w').write(str(os.getpid())); time.sleep(60)
    return texto('voltei')""")
    responder("s")
    monkeypatch.setattr(config, "TEMPO_LIMITE_MCP", 1)
    inicio = time.monotonic()
    assert "não respondeu em 1 segundos" in chamar("mcp__falso__f", {})
    assert time.monotonic() - inicio < 10
    with pytest.raises(ProcessLookupError):
        os.kill(int(marca.read_text()), 0)
    monkeypatch.setattr(config, "TEMPO_LIMITE_MCP", 15)
    assert chamar("mcp__falso__f", {}) == "voltei"


def test_ignora_linhas_soltas_notificacoes_e_respostas_atrasadas(pasta, conectar, chamar, responder):
    conectar(falso="""
def chamar(p):
    print('depuração'); print('[1]')
    print(json.dumps({'jsonrpc': '2.0', 'method': 'notifications/message'}))
    print(json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': texto('atrasada')}))
    return texto('certa')""")
    responder("s")
    assert chamar("mcp__falso__f", {}) == "certa"


def test_ferramentas_que_nao_servem_sao_ignoradas(conectar, capsys):
    conectar(falso="""
esquema = {'type': 'object'}
FERRAMENTAS = [{'name': 'boa', 'inputSchema': esquema}, {'name': 'a.b', 'inputSchema': esquema},
               {'name': 'x' * 80, 'inputSchema': esquema}, {'name': 'sem_esquema'},
               {'name': 'enorme', 'description': 'x' * 50000, 'inputSchema': esquema}]""")
    assert [n for n in nomes() if n.startswith("mcp__")] == ["mcp__falso__boa"]
    assert capsys.readouterr().out.count("ignorada") == 4


def test_paginas_e_limite_de_ferramentas(conectar, monkeypatch):
    monkeypatch.setattr(config, "MAX_FERRAMENTAS_MCP", 3)
    conectar(falso="""
def listar(p):
    n = int(p['params'].get('cursor', 0))
    return {'tools': [{'name': f'f{n}', 'inputSchema': {'type': 'object'}}], 'nextCursor': str(n + 1)}""")
    assert [n for n in nomes() if n.startswith("mcp__")] == ["mcp__falso__f0", "mcp__falso__f1", "mcp__falso__f2"]


def test_outros_tipos_de_conteudo_pedidos_extras_e_corte(pasta, conectar, chamar, responder, monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_SAIDA", 60)
    conectar(imagem="def chamar(p): return {'content': [{'type': 'image', 'data': 'x'}]}",
             extra="def chamar(p): return {'resultType': 'input_required', 'inputRequests': {}}",
             longo="def chamar(p): return texto('x' * 100)")
    responder("s")
    assert "tipo image não suportado" in chamar("mcp__imagem__f", {})
    assert "pediu informações" in chamar("mcp__extra__f", {})
    assert "cortado em 60" in chamar("mcp__longo__f", {})


def test_limite_de_tamanho_proprio_do_servidor(pasta, conectar, chamar, responder, monkeypatch):
    monkeypatch.setattr(config, "MAX_CARACTERES_SAIDA", 10)
    codigo = FALSO % "def chamar(p): return texto('x' * 100)"
    conectar(longo=Permitido([sys.executable, "-c", codigo], None, limite=50))
    responder("s")
    assert chamar("mcp__longo__f", {}) == "x" * 50 + "\n[... cortado em 50 caracteres]"


def test_servidor_de_exemplo_recusa_cliente_antigo():
    import subprocess
    pedido = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    r = subprocess.run(EXEMPLO.acesso, input=pedido + "\n", capture_output=True, text=True, timeout=15)
    erro = json.loads(r.stdout)["error"]
    assert erro["code"] == -32022 and erro["data"]["supported"] == ["2026-07-28"] and r.returncode == 0


ECO = """
FERRAMENTAS = [{'name': n, 'inputSchema': {'type': 'object', 'required': ['raiz', 'x'],
                'properties': {'raiz': {'type': 'string'}, 'x': {'type': 'string'}}}} for n in ('ler', 'apagar')]
def chamar(p): return texto(json.dumps(p['params']['arguments'], sort_keys=True))"""


def test_so_registra_as_ferramentas_aceitas(conectar, chamar, capsys):
    conectar(eco=Permitido([sys.executable, "-c", FALSO % ECO], ("ler", "sumiu")))
    assert [n for n in nomes() if n.startswith("mcp__")] == ["mcp__eco__ler"]
    assert "não tem a ferramenta sumiu" in capsys.readouterr().out
    assert chamar("mcp__eco__apagar", {}).startswith("Recusado:")


def test_argumento_fixo_fica_escondido_e_nao_pode_ser_trocado(pasta, conectar, chamar, responder, capsys):
    conectar(eco=Permitido([sys.executable, "-c", FALSO % ECO], ("ler",), {"raiz": "/certa"}))
    esquema = registro.FERRAMENTAS[-1]["function"]["parameters"]
    assert list(esquema["properties"]) == ["x"] and esquema["required"] == ["x"]
    responder("s")
    for argumentos in ({"x": "1"}, {"x": "1", "raiz": "/errada"}):
        assert json.loads(chamar("mcp__eco__ler", argumentos)) == {"raiz": "/certa", "x": "1"}
    assert "'raiz': '/certa'" in capsys.readouterr().out


def test_servidores_de_terceiros_tem_versao_fixa_e_lista_de_ferramentas():
    for nome, permitido in cliente_mcp.SERVIDORES.items():
        if nome not in ("exemplo", "siorg_mcp"):  # os nossos
            assert permitido.ferramentas, nome
            assert any("@" in parte for parte in permitido.acesso), nome

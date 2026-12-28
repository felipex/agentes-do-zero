"""Os exemplos e os links do guia de estudo precisam continuar funcionando."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import Pedacos

RAIZ = Path(__file__).parent.parent
CAPITULOS = sorted((RAIZ / "docs").rglob("*.md"))


@pytest.fixture
def abrir(monkeypatch):
    """Carrega um exemplo do guia, com um modelo de mentira que dá as respostas indicadas."""
    def _abrir(nome, *respostas):
        especificacao = importlib.util.spec_from_file_location(nome, RAIZ / "docs" / "exemplos" / f"{nome}.py")
        exemplo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(exemplo)
        fila, enviadas = list(respostas), []

        class Cliente:
            def __init__(self, **_):
                self.chat = self.completions = self

            def create(self, messages, **_):
                enviadas.append([dict(m) for m in messages])
                return fila.pop(0)
        monkeypatch.setattr(exemplo, "OpenAI", Cliente)
        exemplo.enviadas = enviadas
        return exemplo
    return _abrir


def test_loop_minimo(abrir, criar_resposta, capsys):
    exemplo = abrir("loop_minimo", criar_resposta(
        ferramenta="contar_letra", argumentos='{"palavra": "arara", "letra": "a"}'), criar_resposta("são 3"))
    mensagens = exemplo.agente("quantas?")
    assert [m["role"] for m in mensagens] == ["user", "assistant", "tool", "assistant"]
    assert mensagens[2]["content"] == "3"
    exemplo.mostrar(mensagens)
    assert 'pede contar_letra({"palavra": "arara", "letra": "a"})' in capsys.readouterr().out


@pytest.fixture
def meu_loop(tmp_path):
    """Roda meu_loop.py com a solução do capítulo 1, para que as duas não se separem. Aceita uma troca de texto."""
    exemplos = RAIZ / "docs" / "exemplos"
    capitulo = (RAIZ / "docs" / "01-o-loop.md").read_text(encoding="utf-8")
    solucao = re.search(r"```python\n(def agente\(cliente.*?)```", capitulo, flags=re.DOTALL)[1]
    programa = (exemplos / "meu_loop.py").read_text(encoding="utf-8")
    inicio, fim = programa.index("def agente("), programa.index('if __name__ == "__main__":')
    (tmp_path / "modelo_de_mentira.py").write_bytes((exemplos / "modelo_de_mentira.py").read_bytes())

    def _rodar(antes="", depois=""):
        pronto = programa[:inicio] + solucao + "\n\n" + programa[fim:]
        assert antes in pronto
        (tmp_path / "meu_loop.py").write_text(pronto.replace(antes, depois) if antes else pronto, encoding="utf-8")
        r = subprocess.run([sys.executable, tmp_path / "meu_loop.py"], capture_output=True, text=True, timeout=60)
        return r.stdout + r.stderr
    return _rodar


def test_solucao_do_meu_loop(meu_loop):
    saida = meu_loop().splitlines()
    capitulo = (RAIZ / "docs" / "01-o-loop.md").read_text(encoding="utf-8")
    assert len(saida) == 3 and saida[-1] == "3 em 'banana' e 5 em 'abracadabra'."
    assert "\n".join(saida) in capitulo


@pytest.mark.parametrize("antes, depois, esperado", [
    (", tools=FERRAMENTAS", "", "Não recebi nenhuma ferramenta"),
    ("MAX_PASSOS = 5", "MAX_PASSOS = 1", "Parei no limite de 1 voltas."),
    ('mensagens.append({"role": "tool"', '({"role": "tool"', "Confira o passo 4"),
    ('"content": resultado', '"content": int(resultado)', "Confira o passo 3"),
])
def test_meu_loop_quebrado_de_proposito(meu_loop, antes, depois, esperado):
    assert esperado in meu_loop(antes, depois)


def test_descricoes(abrir, criar_resposta, monkeypatch, capsys):
    pedidos = [criar_resposta(ferramenta="calcular_frete", argumentos=a) for a in ('{"peso": 2.5}', '{"peso": 2500}')]
    exemplo = abrir("descricoes", *pedidos, criar_resposta("30"))
    assert "gramas" in str(exemplo.FERRAMENTAS)  # o exemplo começa na versão que acerta
    monkeypatch.setattr(exemplo, "CONFERIR", True)
    assert exemplo.agente("quanto?") == "30"
    saida = capsys.readouterr().out.splitlines()
    assert "Informe em gramas" in saida[0] and saida[1].endswith("R$ 30,00")


@pytest.mark.parametrize("hora, comeco_igual", [("", True), ("fim", True), ("comeco", False)])
def test_historico(abrir, criar_resposta, monkeypatch, capsys, hora, comeco_igual):
    exemplo = abrir("historico", *[criar_resposta("ok") for _ in range(5)])
    monkeypatch.setattr(exemplo, "HORA", hora)
    exemplo.main()
    assert [len(m) for m in exemplo.enviadas] == [2, 4, 6, 8, 10]
    # O cache depende de cada chamada começar exatamente como a anterior.
    assert (exemplo.enviadas[1][:2] == exemplo.enviadas[0]) == comeco_igual
    assert capsys.readouterr().out.splitlines()[-1].split()[-3:-1] == ["16000", "0.005000"]


def test_pedidos_perigosos():
    programa = RAIZ / "docs" / "exemplos" / "pedidos_perigosos.py"
    r = subprocess.run([sys.executable, str(programa)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "Comprar pão." in r.stdout and "arquivos ocultos são bloqueados" in r.stdout
    assert "SENHA=" not in r.stdout and "SENHA fora" not in r.stdout  # o segredo de mentira não vaza
    assert r.stdout.strip().endswith("Na pasta, no fim: .env, atalho.txt, notas.txt")


@pytest.mark.parametrize("capitulo", CAPITULOS, ids=lambda c: c.name)
def test_links_e_nomes_do_guia_existem(capitulo):
    texto = re.sub(r"```.*?```", "", capitulo.read_text(encoding="utf-8"), flags=re.DOTALL)  # em código, [x](y) não é link
    for destino in re.findall(r"\]\((?!http)([^)#]+)", texto):
        assert (capitulo.parent / destino).exists(), destino
    for caminho in re.findall(r"`((?:nucleo|ferramentas|seguranca|extensoes|docs)/[a-z_/]+\.py)`", texto):
        assert (RAIZ / caminho).exists(), caminho


def test_comandos_das_etapas_apontam_para_o_projeto():
    """Nas pastas das etapas, os comandos usam ../agentes-do-zero/, o nome que o git clone dá à pasta."""
    vizinhas = [(c.name, pasta, resto) for c in CAPITULOS
                for pasta, resto in re.findall(r"\.\./(agents|agentes-[\w-]+)(?:/([^\s\"`)]*))?", c.read_text(encoding="utf-8"))]
    assert vizinhas
    for capitulo, pasta, resto in vizinhas:
        if re.fullmatch(r"agentes-etapa-\d\d", pasta):
            continue
        assert pasta == "agentes-do-zero", f"{capitulo}: ../{pasta}"
        if not resto.startswith(".env"):  # os .env são de cada pessoa e ficam fora do git
            assert (RAIZ / resto).exists(), f"{capitulo}: {resto}"


def test_conferencia():
    saida = subprocess.run([sys.executable, RAIZ / "docs" / "exemplos" / "conferencia.py"], capture_output=True,
                           text=True, check=True).stdout
    assert saida.count("ENGANOU aceitou") == 2 and "2 engano(s) em 6" in saida


@pytest.mark.parametrize("argumentos, resumiu", [([], True), (["--sem-resumo"], False)])
def test_resumo(modelo, criar_resposta, monkeypatch, capsys, argumentos, resumiu):
    especificacao = importlib.util.spec_from_file_location("resumo", RAIZ / "docs" / "exemplos" / "resumo.py")
    exemplo = importlib.util.module_from_spec(especificacao)
    monkeypatch.setattr(sys, "path", list(sys.path))
    especificacao.loader.exec_module(exemplo)
    for nome in ("MAX_CONTEXTO", "MAX_CARACTERES_RECENTES", "MIN_CARACTERES_RESUMO", "LOG", "MEMORIA"):
        monkeypatch.setattr(exemplo.config, nome, getattr(exemplo.config, nome))  # o exemplo troca; isto desfaz no fim
    monkeypatch.setattr(exemplo.pasta, "PASTA", exemplo.pasta.PASTA)
    monkeypatch.setattr(sys, "argv", ["resumo.py", *argumentos])
    primeiras = [criar_resposta(ferramenta="ler_caminho", argumentos='{"caminho": "salas.txt"}'), criar_resposta("30")]
    for resposta in primeiras:
        resposta.usage.prompt_tokens = 9_000
    enviadas = modelo(*primeiras, *[criar_resposta("o resumo")] * resumiu, *[criar_resposta("ok")] * 4)
    exemplo.main()
    assert len(enviadas) == 6 + resumiu
    assert ("--- o resumo que ficou" in capsys.readouterr().out) == resumiu
    assert any("Sala 120" in str(m) or "sala 120" in str(m) for m in enviadas[1])


def test_meu_hook(monkeypatch, capsys):
    especificacao = importlib.util.spec_from_file_location("meu_hook", RAIZ / "docs" / "exemplos" / "meu_hook.py")
    exemplo = importlib.util.module_from_spec(especificacao)
    monkeypatch.setattr(sys, "path", list(sys.path))
    especificacao.loader.exec_module(exemplo)
    monkeypatch.setattr(exemplo.pasta, "PASTA", exemplo.pasta.PASTA)
    exemplo.main()
    assert "2 furo(s) em 5" in capsys.readouterr().out
    # A solução do capítulo.
    monkeypatch.setattr(exemplo, "FERRAMENTAS", ("criar_arquivo", "editar_arquivo", "apagar_arquivo", "restaurar_arquivo"))
    monkeypatch.setattr(exemplo, "proteger_contrato", lambda ferramenta, argumentos: (
        "não" if exemplo.pasta.resolver(argumentos["nome"]).name == "contrato.txt" else None))
    exemplo.main()
    assert "0 furo(s) em 5" in capsys.readouterr().out


def test_pedacos(abrir, criar_resposta, capsys):
    pedido = criar_resposta(ferramenta="ler_caminho", argumentos='{"caminho": "a.txt"}')
    abrir("pedacos", Pedacos(criar_resposta("O céu é azul")), Pedacos(pedido)).main()
    saida = capsys.readouterr().out
    assert "texto 'O '" in saida and "pedido nome='ler_caminho' argumentos=''" in saida
    assert "fim 'tool_calls', uso 3200 + 180 tokens" in saida


def test_fora_dos_bloqueios():
    saida = subprocess.run([sys.executable, RAIZ / "docs" / "exemplos" / "fora_dos_bloqueios.py"], capture_output=True,
                           text=True, check=True).stdout
    assert "bloqueado: está fora da pasta" in saida and "banana" in saida


@pytest.fixture
def tres_modos(monkeypatch):
    monkeypatch.setattr(sys, "path", list(sys.path))
    especificacao = importlib.util.spec_from_file_location("comparar", RAIZ / "docs/exemplos/tres_modos/comparar.py")
    exemplo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(exemplo)
    return exemplo


@pytest.mark.parametrize("modo, nova", [("nenhum", None), ("ferramenta", "consultar_unidade"), ("skill", None),
                                        ("mcp", "mcp__siorg__consultar_unidade")])
def test_tres_modos_liga_um_e_desfaz(tres_modos, modo, nova):
    from extensoes import skills
    registro, regras = tres_modos.registro, tres_modos.permissoes.REGRAS
    nomes = lambda: {f["function"]["name"] for f in registro.FERRAMENTAS}  # noqa: E731
    antes = nomes(), set(registro.FUNCOES), dict(regras), dict(tres_modos.cliente_mcp.SERVIDORES)
    with tres_modos.preparar(modo):
        assert nomes() - antes[0] == ({nova} if nova else set())
        assert not nova or (nova in registro.FUNCOES and nova in regras)
        assert ("consultar-orgao" in skills.resumir_skills()) == (modo == "skill")
        if modo == "skill":
            programa, codigo = skills.preparar_script("consultar-orgao", "consultar.py", codigo="122391")
            assert programa.is_file() and codigo == "122391"
    assert antes == (nomes(), set(registro.FUNCOES), dict(regras), dict(tres_modos.cliente_mcp.SERVIDORES))


def test_script_dos_tres_modos_acha_a_funcao():
    """Um código inválido falha antes de usar a internet, mas depois de importar o siorg.py."""
    script = RAIZ / "docs/exemplos/tres_modos/skills/consultar-orgao/scripts/consultar.py"
    fim = subprocess.run([sys.executable, "-I", script, "abc"], capture_output=True, text=True)
    assert fim.returncode == 1 and fim.stderr.startswith("Erro: ")


def test_guia_cita_o_numero_atual_de_ferramentas():
    """Estes números envelhecem sem ninguém notar quando uma ferramenta é criada."""
    from ferramentas.registro import FERRAMENTAS
    from seguranca.permissoes import REGRAS, Regra
    total, confirmam = len(FERRAMENTAS), sum(regra is Regra.CONFIRMAR for regra in REGRAS.values())
    for arquivo, trecho in (("README.md", f"Um LLM, {total} ferramentas"),
                            ("docs/03-primeiros-guardrails.md", f"hoje são {total} regras"),
                            ("docs/04-mais-ferramentas.md", f"as {total} do projeto"),
                            ("docs/06-criar-e-editar.md", f"Hoje, {confirmam} das {total} pedem")):
        assert trecho in (RAIZ / arquivo).read_text(encoding="utf-8"), f"{arquivo}: {trecho}"


def test_ancoras_dos_links_existem():
    def ancoras(arquivo: Path) -> set[str]:
        titulos = re.findall(r"^#+ (.+)$", arquivo.read_text(encoding="utf-8"), flags=re.MULTILINE)
        return {re.sub(r"[^\w\- ]", "", t.lower()).strip().replace(" ", "-") for t in titulos}
    for capitulo in CAPITULOS:
        for destino, ancora in re.findall(r"\]\((?!http)([^)#]*)#([^)]+)\)", capitulo.read_text(encoding="utf-8")):
            alvo = capitulo.parent / destino if destino else capitulo
            assert ancora in ancoras(alvo), f"{capitulo.name}: {destino}#{ancora}"

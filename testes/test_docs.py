"""Os exemplos e os links do guia de estudo precisam continuar funcionando."""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_conferencia():
    saida = subprocess.run([sys.executable, RAIZ / "docs" / "exemplos" / "conferencia.py"], capture_output=True,
                           text=True, check=True).stdout
    assert saida.count("ENGANOU aceitou") == 2 and "2 engano(s) em 6" in saida

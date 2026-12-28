"""Os exemplos e os links do guia de estudo precisam continuar funcionando."""
import importlib.util
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent
CAPITULOS = sorted((RAIZ / "docs").glob("*.md"))


@pytest.fixture
def abrir(monkeypatch):
    """Carrega um exemplo do guia, com um modelo de mentira que dá as respostas indicadas."""
    def _abrir(nome, *respostas):
        especificacao = importlib.util.spec_from_file_location(nome, RAIZ / "docs" / "exemplos" / f"{nome}.py")
        exemplo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(exemplo)
        fila = list(respostas)

        class Cliente:
            def __init__(self, **_):
                self.chat = self.completions = self

            def create(self, **_):
                return fila.pop(0)
        monkeypatch.setattr(exemplo, "OpenAI", Cliente)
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


@pytest.mark.parametrize("capitulo", CAPITULOS, ids=lambda c: c.name)
def test_links_e_nomes_do_guia_existem(capitulo):
    texto = re.sub(r"```.*?```", "", capitulo.read_text(encoding="utf-8"), flags=re.DOTALL)  # em código, [x](y) não é link
    for destino in re.findall(r"\]\((?!http)([^)#]+)", texto):
        assert (capitulo.parent / destino).exists(), destino
    for caminho in re.findall(r"`((?:nucleo|ferramentas|seguranca|extensoes|docs)/[a-z_/]+\.py)`", texto):
        assert (RAIZ / caminho).exists(), caminho

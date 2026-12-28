"""Os exemplos e os links do guia de estudo precisam continuar funcionando."""
import importlib.util
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent
CAPITULOS = sorted((RAIZ / "docs").glob("*.md"))


def test_loop_minimo(monkeypatch, criar_resposta, capsys):
    caminho = RAIZ / "docs" / "exemplos" / "loop_minimo.py"
    especificacao = importlib.util.spec_from_file_location("loop_minimo", caminho)
    exemplo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(exemplo)
    respostas = [criar_resposta(ferramenta="contar_letra", argumentos='{"palavra": "arara", "letra": "a"}'),
                 criar_resposta("são 3")]

    class Cliente:
        def __init__(self, **_):
            self.chat = self.completions = self

        def create(self, **_):
            return respostas.pop(0)
    monkeypatch.setattr(exemplo, "OpenAI", Cliente)
    mensagens = exemplo.agente("quantas?")
    assert [m["role"] for m in mensagens] == ["user", "assistant", "tool", "assistant"]
    assert mensagens[2]["content"] == "3"
    exemplo.mostrar(mensagens)
    assert 'pede contar_letra({"palavra": "arara", "letra": "a"})' in capsys.readouterr().out


@pytest.mark.parametrize("capitulo", CAPITULOS, ids=lambda c: c.name)
def test_links_e_nomes_do_guia_existem(capitulo):
    texto = capitulo.read_text(encoding="utf-8")
    for destino in re.findall(r"\]\((?!http)([^)#]+)", texto):
        assert (capitulo.parent / destino).exists(), destino
    for caminho in re.findall(r"`((?:nucleo|ferramentas|seguranca|extensoes|docs)/[a-z_/]+\.py)`", texto):
        assert (RAIZ / caminho).exists(), caminho

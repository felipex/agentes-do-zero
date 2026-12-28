"""O modelo pede, o harness decide: cada ferramenta tem uma regra, e sem regra ela não roda.

Veja docs/03-primeiros-guardrails.md.
"""
import sys
from collections.abc import Callable
from enum import Enum


class Regra(Enum):
    PERMITIR = "permitir"
    CONFIRMAR = "confirmar"  # pergunta ao usuário no terminal
    RECUSAR = "recusar"


REGRAS = {
    "ler_caminho": Regra.PERMITIR,
    "buscar_texto": Regra.PERMITIR,
    "criar_arquivo": Regra.CONFIRMAR,
    "editar_arquivo": Regra.CONFIRMAR,
    "apagar_arquivo": Regra.CONFIRMAR,
    "restaurar_arquivo": Regra.CONFIRMAR,
    "executar_comando": Regra.CONFIRMAR,  # a lista de comandos fica em ferramentas/comandos.py
    "salvar_municipios_csv": Regra.CONFIRMAR,
    "guardar_lembranca": Regra.CONFIRMAR,  # vale para todas as conversas seguintes
    "esquecer_lembranca": Regra.CONFIRMAR,
    "listar_lembrancas": Regra.PERMITIR,
    "planejar": Regra.PERMITIR,  # só mostra a lista no terminal
    "carregar_skill": Regra.PERMITIR,  # só lê a pasta skills/ do projeto
    "ler_arquivo_da_skill": Regra.PERMITIR,  # idem
    "executar_script": Regra.CONFIRMAR,  # um programa, fora dos bloqueios de pasta.py
    "listar_municipios": Regra.PERMITIR,  # só envia a sigla da UF, sempre para o mesmo endereço público
}


def autorizar(nome: str, argumentos: dict, previa: Callable[..., str] | None = None) -> str | None:
    """Devolve o motivo da recusa, ou None se a ferramenta pode rodar.

    `previa` recebe os argumentos e devolve o texto mostrado ao usuário antes de confirmar.
    """
    regra = REGRAS.get(nome, Regra.RECUSAR)
    if regra is Regra.PERMITIR:
        return None
    if regra is Regra.CONFIRMAR:
        if confirmar(nome, argumentos, previa):
            return None
        return "o usuário não autorizou esta ação; não tente de novo sem que ele peça"
    return f"a ferramenta {nome!r} não é permitida"


def visivel(texto: str) -> str:
    """Mostra caracteres de controle e invisíveis em vez de deixá-los agir no terminal e disfarçar o conteúdo."""
    return "".join(c if c.isprintable() or c in "\n\t" else c.encode("unicode_escape").decode() for c in texto)


def confirmar(nome: str, argumentos: dict, previa: Callable[..., str] | None = None) -> bool:
    if not sys.stdin.isatty():  # sem alguém no terminal para responder, a resposta é não
        return False
    detalhes = previa(**argumentos) if previa else "\n".join(f"  {c!r}: {v!r}" for c, v in argumentos.items())
    print(f"\nO agente quer executar {nome!r}:\n{visivel(detalhes)}\n")
    try:
        return input("Autorizar? [s/N] ").strip().lower() in ("s", "sim")
    except EOFError:
        return False

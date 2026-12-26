"""O modelo pede, o harness decide: cada ferramenta tem uma regra, e sem regra ela não roda."""
import sys
from enum import Enum


class Regra(Enum):
    PERMITIR = "permitir"
    CONFIRMAR = "confirmar"  # pergunta ao usuário no terminal
    RECUSAR = "recusar"


REGRAS = {
    "ler_caminho": Regra.PERMITIR,
    "buscar_texto": Regra.PERMITIR,
}


def autorizar(nome: str, argumentos: dict) -> str | None:
    """Devolve o motivo da recusa, ou None se a ferramenta pode rodar."""
    regra = REGRAS.get(nome, Regra.RECUSAR)
    if regra is Regra.PERMITIR:
        return None
    if regra is Regra.CONFIRMAR:
        return None if confirmar(nome, argumentos) else "o usuário não autorizou esta ação"
    return f"a ferramenta {nome!r} não é permitida"


def confirmar(nome: str, argumentos: dict) -> bool:
    if not sys.stdin.isatty():  # sem alguém no terminal para responder, a resposta é não
        return False
    print(f"\nO agente quer executar {nome!r} com:")
    for chave, valor in argumentos.items():
        print(f"  {chave!r}: {valor!r}")  # repr mostra caracteres de controle em vez de executá-los no terminal
    try:
        return input("Autorizar? [s/N] ").strip().lower() in ("s", "sim")
    except EOFError:
        return False

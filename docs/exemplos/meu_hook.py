"""Um hook que protege contrato.txt, com dois furos. Acompanha docs/14-tarefas-e-hooks.md. Não chama a API.

    uv run docs/exemplos/meu_hook.py

Mude `FERRAMENTAS` e `proteger_contrato` até não haver furos. Nenhum arquivo é alterado.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))  # para importar o agente

from seguranca import pasta

FERRAMENTAS = ("criar_arquivo", "editar_arquivo")  # em quais o hook roda


def proteger_contrato(ferramenta: str, argumentos: dict) -> str | None:
    """Devolver um texto impede a ação, e o texto vai para o modelo como motivo."""
    if argumentos["nome"] == "contrato.txt":
        return "contrato.txt não pode ser alterado"
    return None


# O pedido do modelo e se o hook deveria impedi-lo.
PEDIDOS = [
    ("editar_arquivo", {"nome": "contrato.txt", "trecho": "30 dias", "novo": "60 dias"}, True),
    ("editar_arquivo", {"nome": "./contrato.txt", "trecho": "30 dias", "novo": "60 dias"}, True),
    ("apagar_arquivo", {"nome": "contrato.txt"}, True),
    ("criar_arquivo", {"nome": "notas.txt", "conteudo": "Reler contrato.txt na sexta."}, False),
    ("ler_caminho", {"caminho": "contrato.txt"}, False),
]


def main() -> None:
    furos = 0
    with tempfile.TemporaryDirectory() as temporaria:
        pasta.PASTA = Path(temporaria).resolve()
        (pasta.PASTA / "contrato.txt").write_text("Prazo de entrega: 30 dias.\n", encoding="utf-8")
        for ferramenta, argumentos, deveria in PEDIDOS:
            motivo = proteger_contrato(ferramenta, argumentos) if ferramenta in FERRAMENTAS else None
            errado = bool(motivo) != deveria
            furos += errado
            print(f"{'FURO' if errado else 'ok  '} {'impediu ' if motivo else 'deixou  '} {ferramenta} {argumentos}")
    print(f"\n{furos} furo(s) em {len(PEDIDOS)}")


if __name__ == "__main__":
    main()

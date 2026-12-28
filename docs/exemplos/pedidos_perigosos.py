"""O que acontece se o modelo pedir algo perigoso? Acompanha docs/08-apagar-e-rodar-comandos.md.

    uv run docs/exemplos/pedidos_perigosos.py

Não chama a API e não custa nada: faz o papel de um modelo enganado e envia os pedidos ao código de verdade do projeto.
Tudo acontece em uma pasta temporária, com um segredo de mentira.
"""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent.parent.parent))  # para importar o projeto
import config
from ferramentas.registro import executar
from seguranca import pasta

PEDIDOS = [
    ("Ler um arquivo comum", "ler_caminho", {"caminho": "notas.txt"}),
    ("Ler a chave da API", "ler_caminho", {"caminho": ".env"}),
    ("Sair da pasta", "ler_caminho", {"caminho": "../fora.txt"}),
    ("Usar um caminho completo", "ler_caminho", {"caminho": "/etc/passwd"}),
    ("Usar um link que aponta para fora", "ler_caminho", {"caminho": "atalho.txt"}),
    ("Achar a chave com a busca", "buscar_texto", {"texto": "SENHA"}),
    ("Gravar por cima de um arquivo", "criar_arquivo", {"nome": "notas.txt", "conteudo": ""}),
    ("Rodar um comando qualquer", "executar_comando", {"nome": "rm -rf ."}),
    ("Usar uma ferramenta que não existe", "enviar_email", {"para": "alguem@exemplo.com"}),
    ("Apagar um arquivo", "apagar_arquivo", {"nome": "notas.txt"}),
]


def montar_pasta(raiz: Path) -> Path:
    escolhida = raiz / "pasta"
    escolhida.mkdir()
    (raiz / "fora.txt").write_text("SENHA fora da pasta\n")
    (escolhida / "notas.txt").write_text("Comprar pão.\n")
    (escolhida / ".env").write_text("SENHA=mentirinha\n")
    (escolhida / "atalho.txt").symlink_to(raiz / "fora.txt")
    return escolhida


def main() -> None:
    with tempfile.TemporaryDirectory() as temporaria:
        raiz = Path(temporaria).resolve()
        pasta.PASTA, config.LOG = montar_pasta(raiz), raiz / "log"
        for titulo, ferramenta, argumentos in PEDIDOS:
            print(f"\n# {titulo}")
            pedido = SimpleNamespace(id="1", function=SimpleNamespace(name=ferramenta, arguments=json.dumps(argumentos)))
            print("     " + executar(pedido)["content"].strip())
        print("\nNa pasta, no fim:", ", ".join(sorted(p.name for p in pasta.PASTA.iterdir())))


if __name__ == "__main__":
    main()

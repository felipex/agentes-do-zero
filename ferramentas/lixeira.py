"""Apagar sem excluir: o arquivo vai para uma pasta oculta e pode ser restaurado.

Veja docs/08-apagar-e-rodar-comandos.md.
"""
from datetime import datetime
from pathlib import Path

from ferramentas.escrita import registrar
from seguranca import pasta
from seguranca.pasta import resolver


def pasta_da_lixeira() -> Path:
    lixeira = pasta.PASTA / ".lixeira"  # oculta: o modelo não consegue ler nem alterar o que está nela
    if lixeira.is_symlink():
        raise PermissionError("a lixeira não pode ser um link")
    return lixeira


def preparar_exclusao(nome: str) -> tuple[Path, Path]:
    """Valida o pedido sem mover nada. Devolve o arquivo e o destino na lixeira."""
    alvo = resolver(nome)
    if (pasta.PASTA / nome).is_symlink():  # resolver segue o link, e o apagado seria o arquivo para onde ele aponta
        raise PermissionError("links não podem ser apagados")
    if not alvo.is_file():
        raise FileNotFoundError("o arquivo não existe")
    momento = datetime.now().strftime("%Y%m%d-%H%M%S-%f")  # sem repetir nomes, e a ordem alfabética é a do tempo
    return alvo, pasta_da_lixeira() / f"{momento}_{alvo.name}"


def mostrar_exclusao(nome: str) -> str:
    alvo, destino = preparar_exclusao(nome)
    return f"arquivo: {alvo}\ntamanho: {alvo.stat().st_size} bytes\nvai para: {destino.parent}"


def apagar_arquivo(nome: str) -> str:
    alvo, destino = preparar_exclusao(nome)
    with registrar("apagar_arquivo", alvo):
        destino.parent.mkdir(exist_ok=True)
        alvo.rename(destino)
    return f"Pronto: {alvo.name} foi para a lixeira. Pode ser recuperado com restaurar_arquivo."


def preparar_restauracao(nome: str) -> tuple[Path, Path]:
    """Valida o pedido sem mover nada. Devolve a versão mais recente na lixeira e o destino."""
    alvo = resolver(nome)
    if alvo.exists():
        raise FileExistsError("já existe um arquivo com esse nome na pasta")
    lixeira = pasta_da_lixeira()
    versoes = [p for p in (lixeira.iterdir() if lixeira.is_dir() else [])
               if p.name.partition("_")[2] == alvo.name and p.is_file() and not p.is_symlink()]
    if not versoes:
        raise FileNotFoundError("não há arquivo com esse nome na lixeira")
    return max(versoes), alvo


def mostrar_restauracao(nome: str) -> str:
    origem, alvo = preparar_restauracao(nome)
    return f"arquivo: {alvo}\ntamanho: {origem.stat().st_size} bytes\nvem de: {origem}"


def restaurar_arquivo(nome: str) -> str:
    origem, alvo = preparar_restauracao(nome)
    with registrar("restaurar_arquivo", alvo):
        origem.rename(alvo)
    return f"Pronto: {alvo.name} foi restaurado."

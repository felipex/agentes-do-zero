"""A pasta que o agente enxerga e os bloqueios de todas as ferramentas que usam arquivos."""
from pathlib import Path

# Os outros módulos leem pasta.PASTA no momento do uso, porque --pasta troca o valor.
PASTA = Path.cwd().resolve()  # o agente só enxerga os arquivos desta pasta


def resolver(caminho: str) -> Path:
    """Os bloqueios de todas as ferramentas: devolve o caminho real ou dá erro se ele não for permitido."""
    alvo = (PASTA / caminho).resolve()
    relativo = alvo.relative_to(PASTA)  # dá erro se o caminho sair da pasta
    if any(parte.startswith(".") for parte in relativo.parts):
        raise PermissionError("arquivos ocultos são bloqueados")
    if len(relativo.parts) > 1 or (alvo != PASTA and alvo.is_dir()):
        raise PermissionError("subpastas são bloqueadas")
    return alvo

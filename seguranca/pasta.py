"""A pasta que o agente enxerga e os bloqueios das ferramentas que usam arquivos.

Não valem para programas à parte: comandos, scripts de skills e servidores MCP locais. Veja
docs/03-primeiros-guardrails.md.
"""
from pathlib import Path

# Use sempre pasta.PASTA, nunca `from seguranca.pasta import PASTA`: --pasta troca o valor, e a cópia ficaria com o
# antigo.
PASTA = Path.cwd().resolve()


def resolver(caminho: str) -> Path:
    """Devolve o caminho real, ou dá erro se ele não for permitido."""
    alvo = (PASTA / caminho).resolve()  # segue os links e resolve os "..": o que se confere é o destino final
    relativo = alvo.relative_to(PASTA)  # dá erro se o caminho sair da pasta
    if any(parte.startswith(".") for parte in relativo.parts):
        raise PermissionError("arquivos ocultos são bloqueados")
    if len(relativo.parts) > 1 or (alvo != PASTA and alvo.is_dir()):
        raise PermissionError("subpastas são bloqueadas")
    return alvo

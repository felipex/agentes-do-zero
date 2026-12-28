"""Rules: instruções do projeto, lidas do AGENTS.md da pasta e somadas ao prompt de sistema.

O arquivo é texto de fora: influencia o modelo, mas não muda permissões, que ficam no código.
"""
import config
from pasta import resolver

ARQUIVO = "AGENTS.md"


def montar_sistema() -> str:
    """Devolve o prompt de sistema e avisa o usuário quando houver instruções da pasta."""
    try:
        texto = resolver(ARQUIVO).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return config.SISTEMA
    except (OSError, ValueError) as erro:  # link para fora, pasta com esse nome, sem permissão ou não é texto
        print(f"[{ARQUIVO} ignorado: {erro}]")
        return config.SISTEMA
    if not texto:
        return config.SISTEMA
    limite, aviso = config.MAX_CARACTERES_INSTRUCOES, ""
    if len(texto) > limite:
        aviso = f", cortado nos primeiros {limite}"
        texto = texto[:limite]
    print(f"[{ARQUIVO} carregado: {len(texto)} caracteres{aviso}]")
    return (f"{config.SISTEMA}\n\nInstruções do arquivo {ARQUIVO} desta pasta. Siga-as, a menos que contrariem o usuário "
            f"ou o que foi dito acima:\n\n{texto}")

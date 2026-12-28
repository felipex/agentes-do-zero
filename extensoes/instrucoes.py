"""O prompt de sistema: o texto do config, as skills disponíveis, as lembranças e as rules.

Rules são instruções do projeto, lidas do AGENTS.md da pasta. O arquivo é texto de fora: influencia o modelo, mas não
muda permissões, que ficam no código. Veja docs/09-rules-e-skills.md.
"""
import config
from extensoes.memoria import resumir_lembrancas
from extensoes.skills import resumir_skills
from seguranca.pasta import resolver

ARQUIVO = "AGENTS.md"


def montar_sistema() -> str:
    return config.SISTEMA + resumir_skills() + resumir_lembrancas() + ler_instrucoes()


def ler_instrucoes() -> str:
    """Devolve o trecho com as instruções da pasta, se houver, e avisa o usuário."""
    try:
        texto = resolver(ARQUIVO).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""
    except (OSError, ValueError) as erro:  # link para fora, pasta com esse nome, sem permissão ou não é texto
        print(f"[{ARQUIVO} ignorado: {erro}]")
        return ""
    if not texto:
        return ""
    limite, aviso = config.MAX_CARACTERES_INSTRUCOES, ""
    if len(texto) > limite:
        aviso = f", cortado nos primeiros {limite}"
        texto = texto[:limite]
    print(f"[{ARQUIVO} carregado: {len(texto)} caracteres{aviso}]")
    return (f"\n\nInstruções do arquivo {ARQUIVO} desta pasta. Siga-as, a menos que contrariem o usuário "
            f"ou o que foi dito acima:\n\n{texto}")

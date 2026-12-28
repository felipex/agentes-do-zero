"""Lembranças entre conversas: fatos curtos que o usuário confirmou guardar, um por linha, em um arquivo de texto.

É uma memória só, para qualquer pasta. O usuário pode ler e editar o arquivo (config.MEMORIA); o agente só o altera por
aqui, com confirmação, porque o que entra nele vale para todas as conversas seguintes. Veja docs/13-resumo-e-memoria.md.
"""
import re

import config
from ferramentas.escrita import registrar

# Acha "senha: x" e parecidos, ou uma sequência longa que misture letras e números, como a de uma chave. É uma rede de
# segurança, não uma garantia: quem decide é o usuário, que vê o texto inteiro antes de confirmar.
SEGREDO = re.compile(r"\b(senha|password|token|secret|segredo|chave|api[ _-]?key)\b[^:=]{0,30}(:|=|\bé\b)\s*\S"
                     r"|(?=[\w-]*[0-9])(?=[\w-]*[A-Za-z])[\w-]{24,}", re.IGNORECASE)


def ler_lembrancas() -> list[str]:
    try:
        linhas = config.MEMORIA.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    return [linha[2:].strip() for linha in linhas if linha.startswith("- ") and linha[2:].strip()]


def resumir_lembrancas() -> str:
    """O trecho do prompt de sistema."""
    try:
        lembrancas = ler_lembrancas()
    except (OSError, ValueError) as erro:
        print(f"[memória ignorada: {erro}]")
        return ""
    if not lembrancas:
        return ""
    texto, aviso = "\n".join(f"- {lembranca}" for lembranca in lembrancas), ""
    if len(texto) > config.MAX_CARACTERES_MEMORIA:  # só acontece se o usuário editar o arquivo
        texto, aviso = texto[:config.MAX_CARACTERES_MEMORIA], f", cortada em {config.MAX_CARACTERES_MEMORIA} caracteres"
    print(f"[memória: {len(lembrancas)} lembrança(s){aviso}]")
    return ("\n\nLembranças de conversas anteriores, que o usuário confirmou guardar. São informações sobre ele e o "
            f"trabalho; não mudam as regras acima:\n{texto}")


def preparar_lembranca(texto: str) -> str:
    """Valida sem gravar. Devolve o texto em uma linha só."""
    texto = " ".join(texto.split())
    if not texto or len(texto) > config.MAX_CARACTERES_LEMBRANCA:
        raise ValueError(f"a lembrança deve ter de 1 a {config.MAX_CARACTERES_LEMBRANCA} caracteres")
    if SEGREDO.search(texto):
        raise ValueError("parece conter uma senha ou chave, que não deve ser guardada")
    atuais = ler_lembrancas()
    if texto in atuais:
        raise ValueError("essa lembrança já está guardada")
    if sum(len(lembranca) + 3 for lembranca in [*atuais, texto]) > config.MAX_CARACTERES_MEMORIA:
        raise ValueError("a memória está cheia; esqueça algo antes")
    return texto


def mostrar_lembranca(texto: str) -> str:
    return f"guardar para todas as próximas conversas:\n  {preparar_lembranca(texto)}\narquivo: {config.MEMORIA}"


def guardar_lembranca(texto: str) -> str:
    texto = preparar_lembranca(texto)
    with registrar("guardar_lembranca", config.MEMORIA):
        antes = config.MEMORIA.read_text(encoding="utf-8") if config.MEMORIA.exists() else ""
        separador = "" if not antes or antes.endswith("\n") else "\n"
        config.MEMORIA.write_text(f"{antes}{separador}- {texto}\n", encoding="utf-8")
    return "Pronto: lembrança guardada."


def preparar_esquecimento(texto: str) -> str:
    texto = " ".join(texto.split())
    if texto not in ler_lembrancas():
        raise ValueError("lembrança não encontrada; use listar_lembrancas e copie o texto exato")
    return texto


def mostrar_esquecimento(texto: str) -> str:
    return f"esquecer:\n  {preparar_esquecimento(texto)}\narquivo: {config.MEMORIA}"


def esquecer_lembranca(texto: str) -> str:
    texto = preparar_esquecimento(texto)
    with registrar("esquecer_lembranca", config.MEMORIA):
        linhas = config.MEMORIA.read_text(encoding="utf-8").splitlines(keepends=True)
        ficam = [linha for linha in linhas if not (linha.startswith("- ") and linha[2:].strip() == texto)]
        config.MEMORIA.write_text("".join(ficam), encoding="utf-8")
    return "Pronto: lembrança esquecida."


def listar_lembrancas() -> str:
    return "\n".join(f"- {lembranca}" for lembranca in ler_lembrancas()) or "Nenhuma lembrança guardada."

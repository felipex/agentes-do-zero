"""A lógica do siorg_mcp: recebe um código e devolve um texto. Não sabe nada de MCP, nem de quem chamou.

Para testar sozinha: python servidores_mcp/siorg.py 123
"""
import re
import sys


def consultar_codigo(codigo: str) -> str:
    # Pode vir de qualquer um: confere antes de usar. [0-9], e não \d, que aceitaria algarismos de outros alfabetos.
    if not isinstance(codigo, str) or not re.fullmatch(r"[0-9]{1,10}", codigo):
        raise ValueError("o código precisa ter de 1 a 10 algarismos")
    return f"Resposta provisória para o código {codigo}"  # TODO: trocar pela consulta de verdade


if __name__ == "__main__":
    print(consultar_codigo(sys.argv[1]))

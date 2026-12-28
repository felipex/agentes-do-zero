"""A lógica do siorg_mcp: recebe o código de uma unidade e devolve "sigla - nome". Não sabe nada de MCP.

Usa a API pública do SIORG, a estrutura organizacional do governo federal, que não precisa de chave.
Para testar sozinha: python servidores_mcp/siorg.py 122391
"""
import json
import re
import sys
from http.client import HTTPException
from urllib.request import urlopen

URL = "https://estruturaorganizacional.dados.gov.br/doc/unidade-organizacional/"
TEMPO_LIMITE = 15  # segundos; menor que o do cliente, para que ele receba o nosso erro em vez de desistir antes
MAX_BYTES = 1_000_000  # uma resposta normal tem cerca de 1.000


def consultar_unidade(codigo: str) -> str:
    # Pode vir de qualquer um e vai para o endereço: só algarismos impedem consultar outra página.
    # [0-9], e não \d, que aceitaria algarismos de outros alfabetos.
    if not isinstance(codigo, str) or not re.fullmatch(r"[0-9]{1,10}", codigo):
        raise ValueError("o código precisa ter de 1 a 10 algarismos")
    try:
        with urlopen(URL + codigo, timeout=TEMPO_LIMITE) as resposta:
            dados = json.loads(resposta.read(MAX_BYTES))
        servico, unidade = dados["servico"], dados["unidade"]
        if servico["codigoErro"] == 0:
            # split e join tiram os espaços que sobram em alguns nomes. A sigla pode faltar.
            partes = [" ".join(unidade[campo].split()) for campo in ("sigla", "nome") if unidade[campo]]
            return " - ".join(partes)
        motivo = str(servico["mensagem"])
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as erro:
        print(f"siorg: {erro!r}", file=sys.stderr)  # o detalhe fica aqui; quem chamou recebe só o aviso
        raise RuntimeError("a API do SIORG não respondeu como esperado") from erro
    # A API devolve HTTP 200 também nos erros, como o de unidade que não existe.
    raise ValueError(f"o SIORG recusou o código {codigo}: {motivo}")


if __name__ == "__main__":
    print(consultar_unidade(sys.argv[1]))

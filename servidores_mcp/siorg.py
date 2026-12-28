"""A lógica do siorg_mcp: consulta unidades do governo federal pelo código. Não sabe nada de MCP.

Usa a API pública do SIORG, a estrutura organizacional do governo federal, que não precisa de chave. Ela só aceita uma
consulta por vez de cada IP e devolve HTTP 200 também nos erros, como o de unidade que não existe.
Para testar sozinha:
    python servidores_mcp/siorg.py consultar_unidade 122391
    python servidores_mcp/siorg.py listar_unidades 122391
"""
import json
import re
import sys
import threading
from http.client import HTTPException
from urllib.request import urlopen

API = "https://estruturaorganizacional.dados.gov.br/doc/"
TEMPO_LIMITE = 15  # segundos; menor que o do cliente, para que ele receba o nosso erro em vez de desistir antes
MAX_BYTES = 10_000_000  # a estrutura da AGU, com 1.222 unidades, tem 1,2 milhão
FILA = threading.Lock()  # na versão web chegam pedidos ao mesmo tempo, e a API só aceita um por vez
ESPERA_NA_FILA = 10  # segundos


def consultar_unidade(codigo: str) -> str:
    return consultar("unidade-organizacional/{}", codigo, lambda dados: descrever(dados["unidade"]))


def listar_unidades(codigo: str) -> str:
    """Todas as unidades do órgão, que é uma delas. Sem os órgãos e entidades vinculados."""
    def montar(dados: dict) -> str:
        # A API não segue uma ordem. Começar pela superior deixa juntas as unidades ligadas à mesma.
        unidades = sorted((extrair_codigo(unidade["codigoUnidadePai"]), descrever(unidade),
                           extrair_codigo(unidade["codigoUnidade"])) for unidade in dados["unidades"])
        linhas = [f"{proprio} | {superior} | {texto}" for superior, texto, proprio in unidades]
        return "\n".join([f"{len(linhas)} unidade(s)", "código | código da unidade superior | sigla - nome", *linhas])

    return consultar("estrutura-organizacional/resumida?codigoPoder=1&codigoEsfera=1"  # Executivo, federal
                     "&retornarOrgaoEntidadeVinculados=NAO&codigoUnidade={}", codigo, montar)


def descrever(unidade: dict) -> str:
    # split e join tiram os espaços que sobram em alguns nomes. A sigla pode faltar.
    return " - ".join(" ".join(unidade[campo].split()) for campo in ("sigla", "nome") if unidade[campo])


def extrair_codigo(endereco: str | None) -> str:
    """A API identifica as unidades por endereços, como https://.../unidade-organizacional/122391."""
    return endereco.rsplit("/", 1)[-1] if endereco else "-"


def consultar(caminho: str, codigo: str, montar) -> str:
    # O código pode vir de qualquer um e vai para o endereço: só algarismos impedem consultar outra página.
    # [0-9], e não \d, que aceitaria algarismos de outros alfabetos.
    if not isinstance(codigo, str) or not re.fullmatch(r"[0-9]{1,10}", codigo):
        raise ValueError("o código precisa ter de 1 a 10 algarismos")
    if not FILA.acquire(timeout=ESPERA_NA_FILA):
        raise RuntimeError("o servidor está ocupado com outras consultas; tente de novo em alguns segundos")
    try:
        with urlopen(API + caminho.format(codigo), timeout=TEMPO_LIMITE) as resposta:
            dados = json.loads(resposta.read(MAX_BYTES))
        if dados["servico"]["codigoErro"] == 0:
            return montar(dados)
        motivo = str(dados["servico"]["mensagem"])
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as erro:
        print(f"siorg: {erro!r}", file=sys.stderr)  # o detalhe fica aqui; quem chamou recebe só o aviso
        raise RuntimeError("a API do SIORG não respondeu como esperado") from erro
    finally:
        FILA.release()
    raise ValueError(f"o SIORG recusou o código {codigo}: {motivo}")


if __name__ == "__main__":
    print({"consultar_unidade": consultar_unidade, "listar_unidades": listar_unidades}[sys.argv[1]](sys.argv[2]))

"""Consulta à API pública do IBGE, que não precisa de chave."""
import json
from urllib.request import urlopen

import config

UFS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ",
       "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO")


def listar_municipios(uf: str) -> str:
    uf = uf.strip().upper()
    if uf not in UFS:  # a API devolveria uma lista vazia, como se a UF não tivesse municípios
        raise ValueError(f"UF inválida: {uf!r}. Use a sigla, ex.: 'CE'")
    url = f"https://servicodados.ibge.gov.br/api/v1/localidades/estados/{uf}/municipios"
    try:
        with urlopen(url, timeout=config.TEMPO_LIMITE_HTTP) as resposta:
            municipios = json.load(resposta)
    except (OSError, ValueError) as erro:  # rede, HTTP, tempo esgotado ou resposta que não é JSON
        raise RuntimeError(f"a API do IBGE não respondeu como esperado ({erro})") from erro
    # Só os nomes: a resposta completa é dezenas de vezes maior e encheria o contexto.
    nomes = [municipio["nome"] for municipio in municipios]
    return f"{len(nomes)} município(s) em {uf}:\n" + "\n".join(nomes)

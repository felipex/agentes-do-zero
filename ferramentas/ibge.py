"""Consulta à API pública do IBGE, que não precisa de chave. Veja docs/07-internet.md."""
import csv
import io
import json
from functools import cache
from urllib.request import urlopen

import config

UFS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ",
       "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO")


def validar_uf(uf: str) -> str:
    uf = uf.strip().upper()
    if uf not in UFS:  # a API devolveria uma lista vazia, como se a UF não tivesse municípios
        raise ValueError(f"UF inválida: {uf!r}. Use a sigla, ex.: 'CE'")
    return uf


@cache  # evita repetir a consulta, e garante que a prévia e o arquivo gravado tenham os mesmos dados
def buscar_municipios(uf: str) -> tuple[str, ...]:
    url = f"https://servicodados.ibge.gov.br/api/v1/localidades/estados/{uf}/municipios"
    try:
        with urlopen(url, timeout=config.TEMPO_LIMITE_HTTP) as resposta:
            municipios = json.load(resposta)
    except (OSError, ValueError) as erro:  # rede, HTTP, tempo esgotado ou resposta que não é JSON
        raise RuntimeError(f"a API do IBGE não respondeu como esperado ({erro})") from erro
    # Só os nomes: a resposta completa é dezenas de vezes maior e encheria o contexto.
    return tuple(municipio["nome"] for municipio in municipios)


def listar_municipios(uf: str) -> str:
    uf = validar_uf(uf)
    nomes = buscar_municipios(uf)
    return f"{len(nomes)} município(s) em {uf}:\n" + "\n".join(nomes)


def municipios_por_uf(ufs: list[str]) -> dict[str, tuple[str, ...]]:
    siglas = [validar_uf(uf) for uf in ufs]  # valida todas antes da primeira consulta
    if not siglas:
        raise ValueError("informe ao menos uma UF")
    return {uf: buscar_municipios(uf) for uf in siglas}


def montar_csv(municipios: dict[str, tuple[str, ...]]) -> str:
    texto = io.StringIO()
    escritor = csv.writer(texto, lineterminator="\n")
    escritor.writerow(["uf", "municipio"])
    escritor.writerows([uf, nome] for uf, nomes in municipios.items() for nome in nomes)
    return texto.getvalue()

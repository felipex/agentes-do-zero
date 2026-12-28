"""Procura erros de preenchimento em um CSV e escreve um por linha. Só lê; não altera nada. Não depende do projeto.

    python conferir.py planilha.csv
"""
import csv
import io
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import median

MAX_BYTES = 10_000_000
MAX_PROBLEMAS = 100  # escritos; o total é sempre informado
FORMATOS = ("%Y-%m-%d", "%d/%m/%Y")
MAIORIA = 0.8  # a coluna é de números ou datas se tantos dos campos preenchidos forem


def ler_numero(texto: str) -> float | None:
    """Aceita 1234.56, 1234,56 e 1.234,56."""
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", texto):
        texto = texto.replace(".", "")
    return float(texto.replace(",", ".")) if re.fullmatch(r"-?\d+([.,]\d+)?", texto) else None


def ler_data(texto: str) -> datetime | None:
    for formato in FORMATOS:
        try:
            return datetime.strptime(texto, formato)
        except ValueError:
            pass
    return None


def parece_data(texto: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{4}", texto))


def simplificar(texto: str) -> str:
    """Sem maiúsculas, acentos nem espaços a mais."""
    sem_acentos = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))
    return " ".join(sem_acentos.split())


def conferir_coluna(campos: list[tuple[int, str]], identifica: bool) -> tuple[str, list[tuple[int, str, str]]]:
    """Recebe (linha, valor) de uma coluna. Devolve o tipo dela e os problemas, como (linha, tipo, valor)."""
    problemas = [(linha, "campo vazio", "") for linha, valor in campos if not valor.strip()]
    problemas += [(linha, "espaço sobrando", valor) for linha, valor in campos if valor.strip() and valor != valor.strip()]
    cheios = [(linha, valor.strip()) for linha, valor in campos if valor.strip()]
    if not cheios:
        return "vazia", problemas
    vezes = Counter(valor for _, valor in cheios)
    if identifica and len(vezes) >= 0.9 * len(cheios):  # quase toda única: é um identificador
        return "identificador", problemas + [(linha, "identificador repetido", valor) for linha, valor in cheios if vezes[valor] > 1]
    if sum(parece_data(valor) for _, valor in cheios) >= MAIORIA * len(cheios):
        return "data", problemas + [(linha, "data inválida", valor) for linha, valor in cheios if ler_data(valor) is None]
    numeros = [(linha, valor, ler_numero(valor)) for linha, valor in cheios]
    validos = [numero for *_, numero in numeros if numero is not None]
    if len(validos) >= MAIORIA * len(cheios):
        problemas += [(linha, "número inválido", valor) for linha, valor, numero in numeros if numero is None]
        if sum(numero < 0 for numero in validos) <= 0.1 * len(validos):  # se muitos são negativos, é normal na coluna
            problemas += [(linha, "valor negativo", valor) for linha, valor, numero in numeros if (numero or 0) < 0]
        comum = median(abs(numero) for numero in validos)
        problemas += [(linha, "valor muito alto", valor) for linha, valor, numero in numeros
                      if comum and numero and numero > 20 * comum]
        return "número", problemas
    formas: dict[str, Counter] = {}
    for _, valor in cheios:
        formas.setdefault(simplificar(valor), Counter())[valor] += 1
    preferida = {chave: contagem.most_common(1)[0][0] for chave, contagem in formas.items()}
    return "texto", problemas + [(linha, "escrita diferente", f"{valor} (o comum é {preferida[simplificar(valor)]})")
                                 for linha, valor in cheios if valor != preferida[simplificar(valor)]]


def conferir(texto: str) -> tuple[list[str], int, list[tuple[int, str, str, str, str]]]:
    """Devolve as colunas com o tipo, quantas linhas há e os problemas: (linha, identificador, coluna, tipo, valor)."""
    primeira = texto.lstrip("\n").split("\n", 1)[0]
    leitor = csv.reader(io.StringIO(texto, newline=""), delimiter=max(",;\t", key=primeira.count))
    cabecalho, linhas, problemas, vistas = None, [], [], {}
    for campos in leitor:
        if not any(campo.strip() for campo in campos):
            continue
        if cabecalho is None:
            cabecalho = [nome.strip() or f"coluna {i}" for i, nome in enumerate(campos, 1)]
            continue
        numero = leitor.line_num
        linhas.append(numero)
        if len(campos) != len(cabecalho):
            problemas.append((numero, campos[0], "-", "número de colunas errado", f"{len(campos)} em vez de {len(cabecalho)}"))
        elif tuple(campos) in vistas:
            problemas.append((numero, campos[0], "-", "linha repetida", f"igual à linha {vistas[tuple(campos)]}"))
        else:  # as com colunas a mais ou a menos e as cópias não entram na conferência dos campos
            vistas[tuple(campos)] = numero
    if not linhas:
        raise ValueError("a planilha não tem linhas de dados")
    colunas = []
    for i, nome in enumerate(cabecalho):
        tipo, achados = conferir_coluna([(numero, campos[i]) for campos, numero in vistas.items()], identifica=i == 0)
        colunas.append(f"{nome} ({tipo})")
        primeiro = {numero: campos[0] for campos, numero in vistas.items()}
        problemas += [(linha, primeiro[linha], nome, problema, valor) for linha, problema, valor in achados]
    return colunas, len(linhas), sorted(problemas)


def main() -> None:
    arquivo = Path(sys.argv[1])
    if arquivo.stat().st_size > MAX_BYTES:
        raise SystemExit("planilha grande demais, acima de 10 MB")
    dados = arquivo.read_bytes()
    try:
        texto = dados.decode("utf-8-sig")
    except UnicodeDecodeError:  # comum em planilhas exportadas no Windows
        texto = dados.decode("cp1252", errors="replace")
    try:
        colunas, linhas, problemas = conferir(texto)
    except (ValueError, csv.Error) as erro:
        raise SystemExit(f"não foi possível conferir: {erro}") from None
    print(f"{arquivo.name}: {linhas} linhas de dados, {len(problemas)} problema(s)\ncolunas: {', '.join(colunas)}")
    for tipo, vezes in Counter(p[3] for p in problemas).most_common():
        print(f"  {vezes} x {tipo}")
    if problemas:
        print("\nlinha | identificador | coluna | problema | valor")
    for linha, identificador, coluna, tipo, valor in problemas[:MAX_PROBLEMAS]:
        # repr impede que uma quebra de linha dentro do campo crie linhas falsas aqui.
        print(f"{linha} | {identificador[:30]!r} | {coluna[:30]} | {tipo} | {valor[:60]!r}")
    if len(problemas) > MAX_PROBLEMAS:
        print(f"... e mais {len(problemas) - MAX_PROBLEMAS}, não mostrados")


if __name__ == "__main__":
    main()

"""Ferramentas que gravam arquivos, e o log de toda alteração.

As funções preparar_* validam sem gravar; as mostrar_* montam o que o usuário vê antes de confirmar.
A gravação prepara tudo de novo com a mesma função, para gravar o que foi aprovado. Veja docs/06-criar-e-editar.md.
"""
import difflib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import config
from ferramentas.ibge import montar_csv, municipios_por_uf
from seguranca import pasta
from seguranca.pasta import resolver


@contextmanager
def registrar(ferramenta: str, alvo: Path) -> Iterator[None]:
    """Toda alteração de arquivo acontece dentro dele. Abre o log antes: se não der para registrar, não altera nada."""
    with open(config.LOG, "a", encoding="utf-8") as log:
        yield
        registro = {"quando": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "ferramenta": ferramenta, "arquivo": str(alvo)}
        log.write(json.dumps(registro, ensure_ascii=False) + "\n")


def gravar(ferramenta: str, alvo: Path, texto: str, modo: str) -> str:
    with registrar(ferramenta, alvo), open(alvo, modo, encoding="utf-8", newline="") as arquivo:
        arquivo.write(texto)
    return f"Pronto: {alvo.name} foi gravado."


def preparar_criacao(nome: str, conteudo: str) -> tuple[Path, str, str]:
    """Valida o pedido sem gravar nada. Devolve o arquivo e o texto antes e depois."""
    alvo = resolver(nome)
    if alvo == pasta.PASTA or not alvo.name.isprintable():
        raise ValueError("nome de arquivo inválido")
    if alvo.exists():
        raise FileExistsError("o arquivo já existe; use editar_arquivo")
    return alvo, "", conteudo


def preparar_edicao(nome: str, trecho: str, novo: str) -> tuple[Path, str, str]:
    """Valida o pedido sem gravar nada. Devolve o arquivo e o texto antes e depois."""
    alvo = resolver(nome)
    if not alvo.is_file():
        raise FileNotFoundError("o arquivo não existe; use criar_arquivo")
    antes = alvo.read_text(encoding="utf-8", newline="")  # newline="" preserva as quebras de linha do Windows
    if "\r\n" in antes:  # ler_caminho mostra só \n, então o modelo nunca enviaria \r\n
        trecho, novo = (t.replace("\r\n", "\n").replace("\n", "\r\n") for t in (trecho, novo))
    if not trecho or trecho == novo:
        raise ValueError("o trecho está vazio ou é igual ao novo texto")
    inicio = antes.find(trecho)
    if inicio < 0:
        raise ValueError("trecho não encontrado; leia o arquivo e copie o texto exato")
    if antes.find(trecho, inicio + 1) >= 0:
        raise ValueError("o trecho aparece mais de uma vez; inclua linhas vizinhas")
    return alvo, antes, antes[:inicio] + novo + antes[inicio + len(trecho):]


def mostrar_diferenca(alvo: Path, antes: str, depois: str) -> str:
    # split("\n"), e não splitlines(), para que uma quebra de linha no fim do arquivo também apareça
    velhas, novas = (t.replace("\r\n", "\n").split("\n") if t else [] for t in (antes, depois))
    diferenca = difflib.unified_diff(velhas, novas, "antes", "depois", lineterm="")
    return "\n".join([f"arquivo: {alvo}", *diferenca])


def criar_arquivo(nome: str, conteudo: str) -> str:
    alvo, _, depois = preparar_criacao(nome, conteudo)
    return gravar("criar_arquivo", alvo, depois, "x")  # "x" falha se o arquivo surgir nesse meio-tempo


def editar_arquivo(nome: str, trecho: str, novo: str) -> str:
    alvo, _, depois = preparar_edicao(nome, trecho, novo)
    return gravar("editar_arquivo", alvo, depois, "w")


def preparar_csv(ufs: list[str], nome: str) -> tuple[Path, str, str]:
    """Valida o pedido sem gravar nada. Devolve o arquivo, o conteúdo e um resumo das quantidades."""
    if not nome.lower().endswith(".csv"):
        raise ValueError("o nome deve terminar em .csv")
    alvo, _, _ = preparar_criacao(nome, "")  # antes da consulta: não adianta buscar se não der para gravar
    municipios = municipios_por_uf(ufs)
    total = sum(map(len, municipios.values()))
    resumo = f"{total} municípios (" + ", ".join(f"{uf}: {len(n)}" for uf, n in municipios.items()) + ")"
    return alvo, montar_csv(municipios), resumo


def mostrar_csv(ufs: list[str], nome: str) -> str:
    alvo, texto, resumo = preparar_csv(ufs, nome)
    linhas = texto.splitlines()
    inicio = linhas[:6] + (["..."] if len(linhas) > 6 else [])  # podem ser milhares de linhas
    return "\n".join([f"arquivo: {alvo}", resumo, "", *inicio])


def salvar_municipios_csv(ufs: list[str], nome: str) -> str:
    alvo, texto, resumo = preparar_csv(ufs, nome)
    return f"{gravar('salvar_municipios_csv', alvo, texto, 'x')} {resumo}"

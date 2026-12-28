"""Conversas salvas, para continuar em outra execução. Cada uma é um arquivo JSON em config.PASTA_CONVERSAS.

Os arquivos podem conter o que foi lido da pasta do usuário: ficam fora do git, e só o seu usuário do sistema pode
abri-los. Veja docs/15-uso-diario.md.
"""
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import config
from seguranca import pasta
from seguranca.permissoes import visivel


@dataclass
class Conversa:
    titulo: str = ""  # a primeira pergunta
    pasta: str = field(default_factory=lambda: str(pasta.PASTA))
    custo: float = 0.0  # de todas as execuções
    contexto: int = 0  # tokens na última chamada, para o resumo funcionar também ao retomar
    mensagens: list = field(default_factory=list)
    arquivo: Path | None = None


def salvar(conversa: Conversa) -> None:
    """Grava sem o prompt de sistema, que é refeito ao retomar. Uma falha aqui não interrompe a conversa."""
    dados = asdict(conversa) | {"mensagens": [m for m in conversa.mensagens if m["role"] != "system"]}
    del dados["arquivo"]
    if not dados["mensagens"]:
        return
    try:
        config.PASTA_CONVERSAS.mkdir(mode=0o700, exist_ok=True)
        if conversa.arquivo is None:
            conversa.arquivo = config.PASTA_CONVERSAS / f"{datetime.now():%Y%m%d-%H%M%S-%f}.json"
        # Grava ao lado e troca de uma vez: se o programa cair no meio, a versão anterior continua inteira.
        novo = conversa.arquivo.with_suffix(".novo")
        with open(os.open(novo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as saida:
            json.dump(dados, saida, ensure_ascii=False)
        novo.replace(conversa.arquivo)
    except OSError as erro:
        print(f"[a conversa não foi salva: {erro}]")


def ler(arquivo: Path) -> Conversa:
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    mensagens = dados["mensagens"]
    # Um arquivo alterado não pode trazer um prompt de sistema próprio.
    if not mensagens or any(m["role"] not in ("user", "assistant", "tool") for m in mensagens):
        raise ValueError("mensagens inválidas")
    return Conversa(str(dados["titulo"]), str(dados["pasta"]), float(dados["custo"]), int(dados["contexto"]), mensagens,
                    arquivo)


def listar() -> list[Conversa]:
    """As últimas conversas desta pasta, da mais recente para a mais antiga. As de outras pastas não aparecem."""
    achadas = []
    # O nome, que tem a data de criação, desempata arquivos gravados no mesmo instante.
    arquivos = sorted(config.PASTA_CONVERSAS.glob("*.json"), key=lambda a: (a.stat().st_mtime_ns, a.name), reverse=True)
    for arquivo in arquivos:
        try:
            conversa = ler(arquivo)
        except (OSError, ValueError, KeyError, TypeError):
            print(f"[conversa ignorada, arquivo com problema: {arquivo.name}]")
            continue
        if conversa.pasta == str(pasta.PASTA):
            achadas.append(conversa)
        if len(achadas) == config.MAX_CONVERSAS_LISTADAS:
            break
    return achadas


def mostrar(conversas: list[Conversa]) -> None:
    for numero, conversa in enumerate(conversas, 1):
        data = datetime.fromtimestamp(conversa.arquivo.stat().st_mtime)
        print(f"  {numero}. {data:%d/%m/%Y %H:%M}  {visivel(' '.join(conversa.titulo.split()))[:70]}")
    print("Use /retomar N para continuar uma delas." if conversas else "Nenhuma conversa salva nesta pasta.")

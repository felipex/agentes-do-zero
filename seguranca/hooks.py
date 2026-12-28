"""Hooks: código que roda sempre antes ou depois de uma ferramenta, sem depender de o modelo lembrar.

São definidos aqui, por você. Nem o modelo nem o AGENTS.md podem criá-los ou desligá-los. Eles não substituem as
permissões: uma ação que passa pelos hooks ainda segue a regra dela. Veja docs/14-tarefas-e-hooks.md.
"""
import ast
import copy
import queue
import re
import threading
from collections.abc import Callable
from typing import NamedTuple

import config
from seguranca.pasta import resolver
from seguranca.permissoes import visivel


class Hook(NamedTuple):
    ferramentas: tuple[str, ...] | None  # None: todas
    funcao: Callable[..., str | None]


def recusar_segredos(ferramenta: str, argumentos: dict) -> str | None:
    """Impede gravar em um arquivo comum algo com o formato de uma chave de acesso."""
    texto = argumentos.get("conteudo") or argumentos.get("novo") or ""
    # Começos de chaves da OpenAI e do OpenRouter, do GitHub e da AWS. Outros formatos passam: é uma ajuda, não garantia.
    if re.search(r"\b(sk-|ghp_|github_pat_|AKIA)[A-Za-z0-9_-]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY-----", texto):
        return "o texto parece conter uma chave de acesso, que não deve ser gravada em arquivo"
    return None


def conferir_python(ferramenta: str, argumentos: dict, resultado: str) -> str | None:
    """Avisa se um arquivo .py ficou com erro de sintaxe. Só analisa o texto; não executa nada."""
    nome = argumentos["nome"]
    if not nome.endswith(".py"):
        return None
    try:
        ast.parse(resolver(nome).read_text(encoding="utf-8"))
    except SyntaxError as erro:
        return f"{nome} ficou com erro de sintaxe na linha {erro.lineno}: {erro.msg}. Corrija."
    return None


# Recebe (ferramenta, argumentos). Devolver um texto impede a ação, e o texto vai para o modelo como motivo.
ANTES = [Hook(("criar_arquivo", "editar_arquivo"), recusar_segredos)]

# Recebe (ferramenta, argumentos, resultado), só se a ferramenta deu certo. Um texto devolvido é acrescentado ao resultado.
DEPOIS = [Hook(("criar_arquivo", "editar_arquivo"), conferir_python)]


def chamar(hook: Hook, *dados) -> str | None:
    """Roda o hook com tempo limite. Ele recebe cópias, para não alterar o pedido que o usuário vai confirmar."""
    saida: queue.SimpleQueue = queue.SimpleQueue()

    def rodar() -> None:
        try:
            saida.put((hook.funcao(*copy.deepcopy(dados)), None))
        except BaseException as erro:  # inclui SystemExit: nada que ele faça derruba o agente
            saida.put((None, erro))

    # Numa thread, dá para desistir de esperar. Ela não é interrompida, mas não impede o programa de terminar.
    threading.Thread(target=rodar, daemon=True).start()
    try:
        texto, erro = saida.get(timeout=config.TEMPO_LIMITE_HOOK)
    except queue.Empty:
        raise RuntimeError(f"passou de {config.TEMPO_LIMITE_HOOK} segundos") from None
    if erro:
        raise RuntimeError(f"{type(erro).__name__}: {erro}")
    return texto


def rodar_antes(ferramenta: str, argumentos: dict) -> str | None:
    """Devolve o motivo para impedir a ação, ou None. Na dúvida, impede: um hook que falha também conta."""
    for hook in ANTES:
        if hook.ferramentas is None or ferramenta in hook.ferramentas:
            try:
                motivo = chamar(hook, ferramenta, argumentos)
            except RuntimeError as erro:
                motivo = f"o hook {hook.funcao.__name__} falhou ({erro})"
            if motivo:
                print(f"[hook {hook.funcao.__name__} impediu {ferramenta}: {visivel(motivo)}]")
                return motivo
    return None


def rodar_depois(ferramenta: str, argumentos: dict, resultado: str) -> str:
    """Devolve o resultado com os avisos dos hooks. A ação já aconteceu, então uma falha aqui só é mostrada."""
    avisos = []
    for hook in DEPOIS:
        if hook.ferramentas is None or ferramenta in hook.ferramentas:
            nome = hook.funcao.__name__
            try:
                if aviso := chamar(hook, ferramenta, argumentos, resultado):
                    print(f"[hook {nome}: {visivel(aviso)}]")
                    avisos.append(f"[aviso automático: {aviso}]")
            except RuntimeError as erro:
                print(f"[hook {nome} falhou: {visivel(str(erro))}]")
    return "\n".join([resultado, *avisos])

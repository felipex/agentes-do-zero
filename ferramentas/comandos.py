"""Os comandos que o agente pode rodar. Ele escolhe um pelo nome; não escreve comandos nem acrescenta argumentos.

Veja docs/08-apagar-e-rodar-comandos.md.
"""
import os
import shlex
import signal
import subprocess
from pathlib import Path
from typing import NamedTuple

import config
from extensoes import cliente_mcp
from ferramentas.escrita import registrar
from seguranca import pasta


class Comando(NamedTuple):
    descricao: str  # o modelo lê isto para escolher
    argumentos: list[str]  # lista, sem shell: nada aqui é interpretado como ; | > ou $


# Para liberar outro comando, acrescente uma linha. Evite os que apagam, publicam ou aceitam código.
COMANDOS = {
    "testes": Comando("Roda os testes automáticos com pytest", ["uv", "run", "pytest", "-q"]),
    "git_status": Comando("Mostra a branch e os arquivos alterados no git",
                          ["git", "--no-optional-locks", "status", "--short", "--branch"]),
}


def preparar_comando(nome: str) -> Comando:
    if nome not in COMANDOS:
        raise ValueError(f"comando desconhecido. Disponíveis: {', '.join(COMANDOS)}")
    return COMANDOS[nome]


def mostrar_comando(nome: str) -> str:
    comando = preparar_comando(nome)
    return f"comando: {shlex.join(comando.argumentos)}\nna pasta: {pasta.PASTA}\n{comando.descricao}"


def executar_comando(nome: str) -> str:
    comando = preparar_comando(nome)
    chaves = {"LLM_API_KEY", *(permitido.chave for permitido in cliente_mcp.SERVIDORES.values())}
    ambiente = {k: v for k, v in os.environ.items() if k not in chaves}  # sem elas: a saída vai para o modelo
    return rodar(f"executar_comando:{nome}", pasta.PASTA, comando.argumentos, ambiente)


def rodar(registro: str, alvo: Path, argumentos: list[str], ambiente: dict[str, str]) -> str:
    """Roda um programa na pasta, com log, tempo limite e saída limitada. Os scripts das skills também passam por aqui."""
    with registrar(registro, alvo):
        # Sessão própria: permite encerrar também os processos que o comando abrir.
        processo = subprocess.Popen(argumentos, cwd=pasta.PASTA, env=ambiente, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                                    errors="replace", start_new_session=True)
    try:
        saida, _ = processo.communicate(timeout=config.TEMPO_LIMITE_COMANDO)
    except BaseException as erro:  # tempo esgotado ou Ctrl+C: não deixa nada rodando
        os.killpg(processo.pid, signal.SIGKILL)
        processo.communicate()
        if isinstance(erro, subprocess.TimeoutExpired):
            raise TimeoutError(f"o comando passou de {config.TEMPO_LIMITE_COMANDO} segundos e foi encerrado") from erro
        raise
    limite = config.MAX_CARACTERES_SAIDA
    if len(saida) > limite:  # guarda o fim, onde costuma estar o resumo
        saida = f"[... início cortado; últimos {limite} caracteres]\n" + saida[-limite:]
    return f"código de saída: {processo.returncode}\n{saida.strip() or '(sem saída)'}"

"""A mesma tarefa como ferramenta, skill e MCP. Acompanha docs/17-tres-modos.md.

    uv run --env-file .env docs/exemplos/tres_modos/comparar.py               # os três, e o agente sem nenhum
    uv run --env-file .env docs/exemplos/tres_modos/comparar.py skill         # só um

Usa o agente do projeto e a API pública do SIORG. O modo skill pede confirmação: responda s.
A consulta é sempre a mesma função, consultar_unidade, de servidores_mcp/siorg.py. Só muda onde ela é chamada.
"""
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "servidores_mcp")]

import siorg
import siorg_mcp

import config
from extensoes import cliente_mcp
from ferramentas import registro
from nucleo.loop import agente
from nucleo.uso import Uso
from seguranca import pasta, permissoes

PERGUNTA = "Qual é o nome da unidade 122391 do SIORG?"
CERTA = "Universidade Federal do Cariri"


def ligar_nenhum() -> None:
    pass


def ligar_ferramenta() -> None:
    """Dentro do agente: a descrição, a função e a regra."""
    registro.FERRAMENTAS.append({"type": "function", "function": {
        "name": "consultar_unidade", "description": siorg_mcp.FERRAMENTAS["consultar_unidade"][1],
        "parameters": siorg_mcp.ESQUEMA}})
    registro.FUNCOES["consultar_unidade"] = siorg.consultar_unidade
    permissoes.REGRAS["consultar_unidade"] = permissoes.Regra.PERMITIR


def ligar_skill() -> None:
    """Em uma pasta: skills/consultar-orgao, com um SKILL.md e um script."""
    config.PASTA_SKILLS = AQUI / "skills"


def ligar_mcp() -> None:
    """Em outro programa: uma linha em SERVIDORES. É o servidor do capítulo 11, na versão local."""
    cliente_mcp.SERVIDORES["siorg"] = cliente_mcp.Permitido(
        [sys.executable, str(RAIZ / "servidores_mcp" / "siorg_mcp.py")], ("consultar_unidade",), confiavel=True)
    registro.conectar_mcp()


MODOS = {"nenhum": ligar_nenhum, "ferramenta": ligar_ferramenta, "skill": ligar_skill, "mcp": ligar_mcp}


@contextmanager
def preparar(modo: str):
    """Um agente sem skills nem servidores, só com o modo escolhido. No fim, tudo volta ao que era."""
    with (tempfile.TemporaryDirectory() as temporaria,
          patch.multiple(config, PASTA_SKILLS=Path(temporaria) / "skills", LOG=Path(temporaria) / "log",
                         MEMORIA=Path(temporaria) / "memoria.md"),
          patch.object(pasta, "PASTA", Path(temporaria).resolve() / "pasta"),
          patch.dict(cliente_mcp.SERVIDORES, clear=True), patch.dict(registro.FUNCOES), patch.dict(permissoes.REGRAS)):
        pasta.PASTA.mkdir()
        siorg.GUARDADAS.clear()
        antes = list(registro.FERRAMENTAS)
        try:
            MODOS[modo]()
            yield
        finally:
            registro.desconectar_mcp()
            registro.FERRAMENTAS[:] = antes


def medir(modo: str) -> dict:
    mensagens, uso, espera, confirmar = [], Uso(), [], permissoes.confirmar

    def cronometrar(*dados) -> bool:  # o tempo que a pessoa leva para responder não é do agente
        inicio = time.monotonic()
        try:
            return confirmar(*dados)
        finally:
            espera.append(time.monotonic() - inicio)

    print(f"\n===== {modo} =====")
    with preparar(modo), patch.object(permissoes, "confirmar", cronometrar):
        inicio = time.monotonic()
        resposta = agente(PERGUNTA, mensagens, uso)
        segundos = time.monotonic() - inicio - sum(espera)
    print(resposta)
    return {"modo": modo, "acertou": "sim" if CERTA in resposta else "não",
            "ferramentas": sum(len(m.get("tool_calls") or []) for m in mensagens),
            "confirmações": len(espera), "tokens de entrada": uso.total_entrada, "segundos": f"{segundos:.1f}",
            "US$": f"{uso.total_custo:.6f}"}


def main() -> None:
    escolhidos = sys.argv[1:] or list(MODOS)
    if errados := set(escolhidos) - set(MODOS):
        raise SystemExit(f"modo desconhecido: {', '.join(errados)}. Use: {', '.join(MODOS)}")
    medidas = [medir(modo) for modo in escolhidos]
    print("\n" + " | ".join(f"{campo:>12}" for campo in medidas[0]))
    for medida in medidas:
        print(" | ".join(f"{valor:>{max(12, len(campo))}}" for campo, valor in medida.items()))


if __name__ == "__main__":
    main()

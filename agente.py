"""O programa: a linha de comando e a conversa no terminal. O loop do agente fica em nucleo/loop.py.

Requer LLM_API_KEY no ambiente. O provedor e o modelo ficam em config.py.
Veja docs/05-conversa.md e docs/15-uso-diario.md.
"""
import argparse
import os
import readline  # noqa: F401 - só de importar, input() ganha setas e histórico
from pathlib import Path

from openai import APIError

from extensoes.instrucoes import montar_sistema
from ferramentas import registro
from nucleo import conversas
from nucleo.chave import consultar_chave
from nucleo.conversas import Conversa
from nucleo.loop import agente, explicar_erro
from nucleo.transmissao import Tela
from nucleo.uso import Uso
from seguranca import pasta
from seguranca.permissoes import visivel

INTERROMPIDO = "\n[interrompido; se havia uma resposta chegando, o custo dela não entrou na conta]"


def mostrar_gasto() -> None:
    try:
        print(consultar_chave())
    except APIError as erro:
        print(explicar_erro(erro))


def responder(pergunta: str, mensagens: list | None = None, uso: Uso | None = None) -> None:
    tela = Tela()
    tela.completar(agente(pergunta, mensagens, uso, tela))


def retomar(numero: str, atual: Conversa, uso: Uso) -> Conversa:
    """Troca a conversa atual por uma salva. O número é o da lista de /conversas; 1 é a mais recente."""
    salvas = conversas.listar()
    if not salvas and numero == "1":
        print("Nenhuma conversa salva nesta pasta.")
        return atual
    if numero not in [str(n) for n in range(1, len(salvas) + 1)]:
        print("[conversa não encontrada; veja os números em /conversas]")
        return atual
    conversa = salvas[int(numero) - 1]
    # O prompt de sistema é o de agora: as regras, skills e lembranças podem ter mudado.
    conversa.mensagens.insert(0, {"role": "system", "content": montar_sistema()})
    uso.contexto = conversa.contexto
    custo = f"US$ {conversa.custo:.6f}".replace(".", ",")
    print(f"[retomada: {visivel(' '.join(conversa.titulo.split()))[:70]} | já custou {custo}, "
          "fora do limite desta sessão]")
    return conversa


def conversar(continuar: bool = False) -> None:
    conversa, uso = Conversa(), Uso()
    print("Faça perguntas sobre os arquivos da pasta. /limpar começa outra conversa, /conversas mostra as salvas, "
          "/gasto mostra o gasto da chave, /sair termina.")
    if continuar:
        conversa = retomar("1", conversa, uso)
    while True:
        try:
            pergunta = input("\nvocê> ").strip()
        except (EOFError, KeyboardInterrupt):  # Ctrl+D ou Ctrl+C
            print()
            return
        if pergunta == "/sair":
            return
        if pergunta == "/limpar":
            conversa = Conversa()
            uso.contexto = 0
            print("[outra conversa; a anterior ficou salva, e o gasto da sessão continua contando]")
        elif pergunta == "/gasto":
            mostrar_gasto()
        elif pergunta == "/conversas":
            conversas.mostrar(conversas.listar())
        elif pergunta.split()[0:1] == ["/retomar"]:
            conversa = retomar(pergunta.removeprefix("/retomar").strip(), conversa, uso)
        elif pergunta:
            conversa.titulo = conversa.titulo or pergunta
            mensagens, gasto = conversa.mensagens, uso.total_custo
            try:
                responder(pergunta, mensagens, uso)
            except KeyboardInterrupt:
                print(INTERROMPIDO)
                # Sem isto, o modelo veria um pedido sem resposta e voltaria a atendê-lo na próxima pergunta.
                if mensagens and mensagens[-1]["role"] in ("user", "tool"):
                    mensagens.append({"role": "assistant", "content": "[resposta interrompida pelo usuário]"})
            finally:
                conversa.custo += uso.total_custo - gasto
                conversa.contexto = uso.contexto
                conversas.salvar(conversa)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Responde perguntas sobre os arquivos de uma pasta.")
    parser.add_argument("pergunta", nargs="*", help="sem pergunta, abre uma conversa")
    parser.add_argument("--pasta", type=Path, default=Path.cwd(), help="pasta que o agente pode ler (padrão: a atual)")
    parser.add_argument("--continuar", action="store_true", help="retoma a última conversa desta pasta")
    parser.add_argument("--gasto", action="store_true", help="mostra o gasto da chave da API e termina")
    args = parser.parse_args()
    if args.continuar and args.pergunta:
        parser.error("--continuar abre uma conversa; faça a pergunta dentro dela")
    if not args.pasta.is_dir():
        parser.error(f"a pasta não existe: {args.pasta}")
    if not os.environ.get("LLM_API_KEY"):
        parser.error("defina LLM_API_KEY no ambiente ou use: uv run --env-file .env agente.py")
    if args.gasto:
        mostrar_gasto()
        parser.exit()
    pasta.PASTA = args.pasta.resolve()
    try:
        registro.conectar_mcp()
        if args.pergunta:
            responder(" ".join(args.pergunta))
        else:
            conversar(args.continuar)
    except KeyboardInterrupt:
        print(INTERROMPIDO)
    finally:
        registro.desconectar_mcp()

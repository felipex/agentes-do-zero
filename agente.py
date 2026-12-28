"""Meu primeiro agente: um LLM, algumas ferramentas e um loop. Sem framework.

Fala com qualquer provedor compatível com a OpenAI (veja config.py). Requer LLM_API_KEY no ambiente.
"""
import argparse
import os
import readline  # noqa: F401 - só de importar, input() ganha setas e histórico
from pathlib import Path

from openai import APIConnectionError, APIError, APIStatusError, OpenAI

import config
import conversas
import ferramentas
import pasta
from chave import consultar_chave
from contexto import ajustar_contexto
from ferramentas import FERRAMENTAS, executar
from conversas import Conversa
from instrucoes import montar_sistema
from permissoes import visivel
from transmissao import Tela, receber
from uso import Uso, mostrar_painel, registrar_uso, verificar_orcamento


DICAS = {
    401: "confira a LLM_API_KEY",
    402: "confira os créditos no provedor",
    429: "limite de requisições; tente de novo em instantes ou troque o MODELO",
}


INTERROMPIDO = "\n[interrompido; se havia uma resposta chegando, o custo dela não entrou na conta]"


def explicar_erro(erro: APIError) -> str:
    if isinstance(erro, APIConnectionError):  # não houve resposta: rede, DNS ou tempo esgotado
        return f"[erro da API] {erro.message} Confira a internet e a BASE_URL."
    # Um erro no meio do streaming vem sem código HTTP, porque a resposta já tinha começado.
    dica = DICAS.get(erro.status_code) if isinstance(erro, APIStatusError) else None
    return f"[erro da API] {erro.message}" + (f" ({dica})" if dica else "")


# O loop: o modelo decide, o código executa, o resultado volta para o modelo.
def agente(pergunta: str, mensagens: list | None = None, uso: Uso | None = None, tela: Tela | None = None) -> str:
    """Responde uma pergunta. Para continuar uma conversa, passe sempre a mesma lista e o mesmo Uso.

    Com `tela`, o texto aparece enquanto o modelo escreve.
    """
    mensagens = [] if mensagens is None else mensagens
    uso = uso or Uso()
    if motivo := verificar_orcamento(uso):  # a sessão pode ter estourado o limite na pergunta anterior
        return motivo
    if not mensagens:
        mensagens.append({"role": "system", "content": montar_sistema()})
    cliente = OpenAI(base_url=config.BASE_URL, api_key=os.environ["LLM_API_KEY"],
                     max_retries=config.MAX_TENTATIVAS)
    ajustar_contexto(cliente, mensagens, uso)
    atual = {"role": "user", "content": pergunta}
    mensagens.append(atual)
    for passo in range(1, config.MAX_PASSOS + 1):
        if passo > 1:
            ajustar_contexto(cliente, mensagens, uso, atual)
        if motivo := verificar_orcamento(uso):  # o resumo também custa
            return motivo
        try:
            with cliente.chat.completions.create(
                    model=config.MODELO, max_tokens=config.MAX_TOKENS_SAIDA, tools=FERRAMENTAS, messages=mensagens,
                    stream=True, stream_options={"include_usage": True}) as pedacos:
                resposta = receber(pedacos, tela)
        except APIError as erro:
            return explicar_erro(erro)
        if not resposta.choices:  # o OpenRouter pode devolver um erro do provedor com HTTP 200
            return f"[erro do provedor] {getattr(resposta, 'error', resposta)}"
        registrar_uso(uso, resposta)
        mostrar_painel(uso, passo)
        escolha = resposta.choices[0]
        mensagem, fim = escolha.message, escolha.finish_reason
        # O pedido está em tool_calls; algumas APIs o enviam com fim "stop". Outro fim indica pedido incompleto.
        if not mensagem.tool_calls or fim not in ("tool_calls", "stop"):
            texto = mensagem.content or ""
            if texto:
                mensagens.append({"role": "assistant", "content": texto})
            return texto if fim == "stop" else f"[parou: {fim}] {texto}"
        if motivo := verificar_orcamento(uso):  # antes de executar a ferramenta e pagar outra chamada
            return motivo
        resultados = [executar(c) for c in mensagem.tool_calls]
        # Só entram juntos: um pedido sem resultado (Ctrl+C no meio) invalidaria o histórico.
        mensagens += [mensagem.model_dump(exclude_none=True), *resultados]  # preserva também o raciocínio
    return f"Parei no limite de {config.MAX_PASSOS} passos."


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
        ferramentas.conectar_mcp()
        if args.pergunta:
            responder(" ".join(args.pergunta))
        else:
            conversar(args.continuar)
    except KeyboardInterrupt:
        print(INTERROMPIDO)
    finally:
        ferramentas.desconectar_mcp()

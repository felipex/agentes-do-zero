"""Meu primeiro agente: um LLM, algumas ferramentas e um loop. Sem framework.

Fala com qualquer provedor compatível com a OpenAI (veja config.py). Requer LLM_API_KEY no ambiente.
"""
import argparse
import os
from pathlib import Path

from openai import APIError, APIStatusError, OpenAI

import config
import ferramentas
from ferramentas import FERRAMENTAS, executar
from uso import Uso, mostrar_painel, registrar_uso, verificar_orcamento


DICAS = {
    401: "confira a LLM_API_KEY",
    402: "confira os créditos no provedor",
    429: "limite de requisições; tente de novo em instantes ou troque o MODELO",
}


def explicar_erro(erro: APIError) -> str:
    if not isinstance(erro, APIStatusError):  # não houve resposta: rede, DNS ou tempo esgotado
        return f"[erro da API] {erro.message} Confira a internet e a BASE_URL."
    dica = DICAS.get(erro.status_code)
    return f"[erro da API] {erro.message}" + (f" ({dica})" if dica else "")


# O loop: o modelo decide, o código executa, o resultado volta para o modelo.
def agente(pergunta: str) -> str:
    cliente = OpenAI(base_url=config.BASE_URL, api_key=os.environ["LLM_API_KEY"],
                     max_retries=config.MAX_TENTATIVAS)
    mensagens = [{"role": "system", "content": config.SISTEMA}, {"role": "user", "content": pergunta}]
    uso = Uso()
    for passo in range(1, config.MAX_PASSOS + 1):
        try:
            resposta = cliente.chat.completions.create(
                model=config.MODELO, max_tokens=config.MAX_TOKENS_SAIDA, tools=FERRAMENTAS, messages=mensagens)
        except APIError as erro:
            return explicar_erro(erro)
        if not resposta.choices:  # o OpenRouter pode devolver um erro do provedor com HTTP 200
            return f"[erro do provedor] {getattr(resposta, 'error', resposta)}"
        registrar_uso(uso, resposta)
        mostrar_painel(uso, passo)
        escolha = resposta.choices[0]
        if escolha.finish_reason != "tool_calls":  # não pediu ferramenta: terminou (ou foi interrompido)
            texto = escolha.message.content or ""
            return texto if escolha.finish_reason == "stop" else f"[parou: {escolha.finish_reason}] {texto}"
        if motivo := verificar_orcamento(uso):  # antes de executar a ferramenta e pagar outra chamada
            return motivo
        mensagens.append(escolha.message.model_dump(exclude_none=True))  # preserva também o raciocínio
        mensagens.extend(executar(c) for c in escolha.message.tool_calls)
    return f"Parei no limite de {config.MAX_PASSOS} passos."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Responde perguntas sobre os arquivos de uma pasta.")
    parser.add_argument("pergunta", nargs="*")
    parser.add_argument("--pasta", type=Path, default=Path.cwd(), help="pasta que o agente pode ler (padrão: a atual)")
    args = parser.parse_args()
    if not args.pasta.is_dir():
        parser.error(f"a pasta não existe: {args.pasta}")
    if not os.environ.get("LLM_API_KEY"):
        parser.error("defina LLM_API_KEY no ambiente ou use: uv run --env-file .env agente.py")
    ferramentas.PASTA = args.pasta.resolve()
    print(agente(" ".join(args.pergunta) or "O que há nesta pasta e para que serve cada arquivo?"))

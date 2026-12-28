"""Escreva o seu primeiro agente: complete os quatro passos. Acompanha docs/01-o-loop.md.

    uv run docs/exemplos/meu_loop.py                         # modelo de mentira: sem chave e sem gasto
    uv run --env-file .env docs/exemplos/meu_loop.py --api   # modelo de verdade

Rode a cada passo: o programa diz qual é o próximo.
"""
import json
import os
import sys

from modelo_de_mentira import ModeloDeMentira
from openai import OpenAI

MODELO = "deepseek/deepseek-v4.1-flash-1214"
MAX_PASSOS = 5
PERGUNTA = "Quantas letras 'a' há em 'banana' e em 'abracadabra'?"


def contar_letra(palavra: str, letra: str) -> str:
    return str(palavra.count(letra))


# O que o modelo vê. Ele nunca vê o código da função, só esta descrição.
FERRAMENTAS = [{
    "type": "function",
    "function": {
        "name": "contar_letra",
        "description": "Conta quantas vezes uma letra aparece em uma palavra.",
        "parameters": {
            "type": "object",
            "properties": {"palavra": {"type": "string"}, "letra": {"type": "string"}},
            "required": ["palavra", "letra"],
        },
    },
}]


def falta(passo: int):
    raise SystemExit(f"Falta o passo {passo}.")


def agente(cliente, pergunta: str) -> str:
    mensagens = [{"role": "user", "content": pergunta}]
    for volta in range(1, MAX_PASSOS + 1):
        # PASSO 1. Envie ao modelo a conversa inteira e a lista de ferramentas.
        resposta = falta(1)

        mensagem = resposta.choices[0].message
        mensagens.append(mensagem.model_dump(exclude_none=True))  # o que o modelo disse também entra na conversa

        # PASSO 2. Se ele não pediu ferramenta, terminou: devolva o texto da resposta.
        falta(2)

        for pedido in mensagem.tool_calls:
            print(f"volta {volta}: o modelo pediu {pedido.function.name}({pedido.function.arguments})")
            # PASSO 3. Execute a ferramenta com os argumentos do pedido.
            resultado = falta(3)
            # PASSO 4. Acrescente o resultado à conversa, dizendo de qual pedido ele é.
            falta(4)
    return f"Parei no limite de {MAX_PASSOS} voltas."


if __name__ == "__main__":
    if "--api" in sys.argv:
        cliente = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["LLM_API_KEY"])
    else:
        cliente = ModeloDeMentira()
    print(agente(cliente, PERGUNTA))

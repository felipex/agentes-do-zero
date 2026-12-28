"""O menor agente possível: um modelo, uma ferramenta e um loop. Acompanha docs/01-o-loop.md.

    uv run --env-file .env docs/exemplos/loop_minimo.py

Não usa nada do resto do projeto, a não ser o modelo e o endereço, copiados do config.py.
"""
import json
import os

from openai import OpenAI

MODELO = "deepseek/deepseek-v4.1-flash-1214"
MAX_PASSOS = 5
PERGUNTA = "Quantas letras 'a' há em 'abracadabra' e em 'araraquara'?"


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


def agente(pergunta: str) -> list:
    cliente = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["LLM_API_KEY"])
    mensagens = [{"role": "user", "content": pergunta}]
    for _ in range(MAX_PASSOS):  # sem um limite, um modelo confuso gastaria para sempre
        resposta = cliente.chat.completions.create(model=MODELO, messages=mensagens, tools=FERRAMENTAS)
        mensagem = resposta.choices[0].message
        mensagens.append(mensagem.model_dump(exclude_none=True))
        if not mensagem.tool_calls:  # não pediu nada: é a resposta final
            break
        for pedido in mensagem.tool_calls:
            argumentos = json.loads(pedido.function.arguments)  # chegam como texto
            resultado = contar_letra(**argumentos)
            mensagens.append({"role": "tool", "tool_call_id": pedido.id, "content": resultado})
    return mensagens


def mostrar(mensagens: list) -> None:
    """Imprime o histórico: tudo o que o modelo recebeu na última chamada, mais a resposta dele."""
    for m in mensagens:
        pedidos = [f"pede {p['function']['name']}({p['function']['arguments']})" for p in m.get("tool_calls", [])]
        print(f"{m['role']:<10}", " | ".join(filter(None, [m.get("content"), *pedidos])))


if __name__ == "__main__":
    mostrar(agente(PERGUNTA))

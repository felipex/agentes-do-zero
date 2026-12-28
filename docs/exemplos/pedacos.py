"""O que chega quando a resposta vem em pedaços? Acompanha docs/15-uso-diario.md.

    uv run --env-file .env docs/exemplos/pedacos.py

Faz duas perguntas com streaming e mostra os primeiros pedaços de cada resposta, com a hora em que chegaram.
"""
import os
import time

from openai import OpenAI

MODELO = "deepseek/deepseek-v4.1-flash-1214"
MOSTRAR = 8  # pedaços de cada resposta

FERRAMENTAS = [{"type": "function", "function": {
    "name": "ler_caminho", "description": "Lê um arquivo",
    "parameters": {"type": "object", "properties": {"caminho": {"type": "string"}}, "required": ["caminho"]}}}]
PERGUNTAS = ["Explique em três parágrafos por que o céu é azul.", "Leia o arquivo relatorio_de_vendas_de_janeiro.txt"]


def descrever(pedaco) -> str:
    """Um pedaço pode trazer texto, parte de um pedido de ferramenta, o motivo do fim ou o custo."""
    partes = []
    for escolha in pedaco.choices or []:
        if escolha.delta.content:
            partes.append(f"texto {escolha.delta.content!r}")
        for pedido in escolha.delta.tool_calls or []:
            partes.append(f"pedido nome={pedido.function.name!r} argumentos={pedido.function.arguments!r}")
        if escolha.finish_reason:
            partes.append(f"fim {escolha.finish_reason!r}")
    if pedaco.usage:
        partes.append(f"uso {pedaco.usage.prompt_tokens} + {pedaco.usage.completion_tokens} tokens")
    return ", ".join(partes)


def main() -> None:
    cliente = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["LLM_API_KEY"])
    for pergunta in PERGUNTAS:
        print(f"\n>>> {pergunta}")
        inicio, vistos = time.monotonic(), []
        with cliente.chat.completions.create(
                model=MODELO, messages=[{"role": "user", "content": pergunta}], tools=FERRAMENTAS, stream=True,
                stream_options={"include_usage": True}) as pedacos:
            for pedaco in pedacos:
                if texto := descrever(pedaco):
                    vistos.append(f"{time.monotonic() - inicio:5.2f} s  {texto}")
                    if len(vistos) <= MOSTRAR:
                        print(vistos[-1])
        if len(vistos) > MOSTRAR:
            print(f"   ...    mais {len(vistos) - MOSTRAR}; o último:\n{vistos[-1]}")


if __name__ == "__main__":
    main()

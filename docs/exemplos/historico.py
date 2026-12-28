"""Quanto custa cada pergunta de uma conversa? Acompanha docs/rascunhos/contexto-e-custo.md.

    uv run --env-file .env docs/exemplos/historico.py

Faz cinco perguntas curtas sobre um texto longo. Mude HORA e compare as colunas "cache" e "custo".
"""
import os
from datetime import datetime
from pathlib import Path

from openai import OpenAI

MODELO = "deepseek/deepseek-v4.1-flash-1214"

HORA = ""  # "": não envia | "comeco": na primeira linha de tudo | "fim": junto da pergunta

# Um texto de mentira, com cerca de 5 mil tokens.
TEXTO = (Path(__file__).parent / "pasta_salas" / "salas.txt").read_text(encoding="utf-8").strip()
PERGUNTAS = ["Quantos lugares tem a sala 10?", "Em que bloco fica a sala 33?", "Onde está a chave da sala 120?",
             "Quantos lugares tem a sala 200?", "Em que bloco fica a sala 249?"]


def main() -> None:
    cliente = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["LLM_API_KEY"])
    sistema = f"Responda em uma frase curta.\n\n{TEXTO}"
    mensagens = [{"role": "system", "content": sistema}]
    soma_entrada, soma_custo = 0, 0.0
    print("pergunta  entrada   cache     custo  |  soma entrada  soma custo  provedor")
    for numero, pergunta in enumerate(PERGUNTAS, 1):
        agora = f"[agora: {datetime.now()}]"
        if HORA == "comeco":
            mensagens[0]["content"] = f"{agora}\n{sistema}"
        mensagens.append({"role": "user", "content": f"{pergunta} {agora}" if HORA == "fim" else pergunta})
        resposta = cliente.chat.completions.create(model=MODELO, messages=mensagens)
        mensagens.append({"role": "assistant", "content": resposta.choices[0].message.content})
        uso = resposta.usage
        cache = getattr(uso.prompt_tokens_details, "cached_tokens", 0) or 0
        custo = getattr(uso, "cost", 0) or 0  # em US$; é um campo do OpenRouter, assim como `provider`
        soma_entrada, soma_custo = soma_entrada + uso.prompt_tokens, soma_custo + custo
        print(f"{numero:>8}  {uso.prompt_tokens:>7}  {cache:>6}  {custo:>8.6f}  |  {soma_entrada:>12}  {soma_custo:>10.6f}"
              f"  {getattr(resposta, 'provider', '?')}")


if __name__ == "__main__":
    main()

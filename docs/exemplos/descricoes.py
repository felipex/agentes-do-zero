"""O que o modelo sabe de uma ferramenta é só o que você escreve. Acompanha docs/rascunhos/ferramentas.md.

    uv run --env-file .env docs/exemplos/descricoes.py

A conta é sempre a mesma. Mude DESCRICAO e CONFERIR e compare os pedidos e a resposta. O certo é R$ 30,00.
"""
import json
import os

from openai import OpenAI

MODELO = "deepseek/deepseek-v4.1-flash-1214"
MAX_PASSOS = 5
PERGUNTA = "Quanto custa o frete de um pacote de 2,5 kg?"

DESCRICAO = "clara"  # "clara" ou "vaga"
CONFERIR = False  # True: a função recusa pesos que não fazem sentido e explica o motivo


def calcular_frete(peso: float) -> str:
    if CONFERIR and peso < 50:
        raise ValueError(f"peso baixo demais: {peso}. Informe em gramas, ex.: 1500 para 1,5 kg")
    return f"R$ {5 + peso * 0.01:.2f}".replace(".", ",")  # R$ 5 fixos, mais 1 centavo por grama


FUNCOES = {"calcular_frete": calcular_frete}  # nome que o modelo usa -> função

FERRAMENTAS = [{
    "type": "function",
    "function": {
        "name": "calcular_frete",
        "description": "Calcula o preço do frete de um pacote.",
        "parameters": {
            "type": "object",
            "properties": {"peso": {
                "type": "number",
                "description": "Peso em gramas, ex.: 1500" if DESCRICAO == "clara" else "Peso do pacote"}},
            "required": ["peso"],
        },
    },
}]


def executar(pedido) -> str:
    try:
        return FUNCOES[pedido.function.name](**json.loads(pedido.function.arguments))
    except Exception as erro:  # o erro volta como texto, para o modelo tentar de outro jeito
        return f"Erro: {erro}"


def agente(pergunta: str) -> str:
    cliente = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["LLM_API_KEY"])
    mensagens = [{"role": "user", "content": pergunta}]
    for _ in range(MAX_PASSOS):
        resposta = cliente.chat.completions.create(model=MODELO, messages=mensagens, tools=FERRAMENTAS)
        mensagem = resposta.choices[0].message
        mensagens.append(mensagem.model_dump(exclude_none=True))
        if not mensagem.tool_calls:
            return mensagem.content or ""
        for pedido in mensagem.tool_calls:
            resultado = executar(pedido)
            print(f"{pedido.function.name}({pedido.function.arguments}) -> {resultado}")
            mensagens.append({"role": "tool", "tool_call_id": pedido.id, "content": resultado})
    return "Parei no limite de passos."


if __name__ == "__main__":
    print("\n" + agente(PERGUNTA))

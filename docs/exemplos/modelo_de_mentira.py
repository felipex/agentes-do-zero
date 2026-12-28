"""Um modelo de mentira, para testar o seu loop sem chave e sem gastar. É usado por meu_loop.py.

Responde no mesmo formato da API, mas segue um roteiro: pede as duas contagens, confere se recebeu os resultados e
responde. Você não precisa ler este arquivo para fazer o exercício.
"""
import json

from openai.types.chat import ChatCompletion

PEDIDOS = {"pedido_1": "banana", "pedido_2": "abracadabra"}


def montar(texto: str | None = None, pedidos: list | None = None) -> ChatCompletion:
    mensagem = {"role": "assistant", "content": texto, "tool_calls": pedidos}
    fim = "tool_calls" if pedidos else "stop"
    return ChatCompletion.model_validate({
        "id": "mentira", "object": "chat.completion", "created": 0, "model": "mentira",
        "choices": [{"index": 0, "finish_reason": fim, "message": mensagem}]})


class ModeloDeMentira:
    def __init__(self):
        self.chat = self.completions = self  # para aceitar cliente.chat.completions.create(...)

    def create(self, model: str, messages: list, tools: list | None = None) -> ChatCompletion:
        if not tools:
            return montar("Não recebi nenhuma ferramenta, então não tenho como contar.")
        if not any(m["role"] == "assistant" for m in messages):
            return montar(pedidos=[
                {"id": id_, "type": "function", "function": {
                    "name": "contar_letra", "arguments": json.dumps({"palavra": palavra, "letra": "a"})}}
                for id_, palavra in PEDIDOS.items()])
        resultados = {m.get("tool_call_id"): m.get("content") for m in messages if m["role"] == "tool"}
        for id_, palavra in PEDIDOS.items():
            if id_ not in resultados:
                raise SystemExit(f"[modelo de mentira] Pedi a contagem de {palavra!r} ({id_}), e o resultado não está na "
                                 "conversa. Confira o passo 4.")
            if not isinstance(resultados[id_], str):
                raise SystemExit(f"[modelo de mentira] O resultado de {id_} precisa ser um texto. Confira o passo 3.")
        return montar(" e ".join(f"{resultados[id_]} em '{palavra}'" for id_, palavra in PEDIDOS.items()) + ".")

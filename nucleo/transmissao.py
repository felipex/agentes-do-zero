"""Streaming: a resposta chega em pedaços. Mostra o texto na hora e monta a resposta completa para o loop.

O loop recebe o mesmo formato de uma resposta comum. O uso e o custo só vêm no último pedaço.
Veja docs/15-uso-diario.md.
"""
from types import SimpleNamespace

from openai.types.chat import ChatCompletion


class Tela:
    """Escreve o texto no terminal à medida que chega."""

    def __init__(self) -> None:
        self.texto = ""  # o que já foi mostrado da resposta atual

    def comecar(self) -> None:
        self.texto = ""

    def escrever(self, pedaco: str) -> None:
        if not self.texto:
            print()
        self.texto += pedaco
        # Sem caracteres de controle, que poderiam apagar ou disfarçar o que está no terminal.
        print("".join(c for c in pedaco if c in "\n\t" or not (c < " " or "\x7f" <= c <= "\x9f")), end="", flush=True)

    def terminar(self) -> None:
        if self.texto:
            print()

    def completar(self, resposta: str) -> None:
        """Mostra o que falta da resposta final: um aviso, um erro ou nada, se ela já apareceu inteira."""
        falta = resposta.removesuffix(self.texto) if self.texto else resposta
        if falta.strip():
            print(("" if self.texto else "\n") + falta.strip())


def juntar(mensagem: dict, delta: dict) -> None:
    """Acrescenta um pedaço à mensagem. Textos são emendados; itens de listas, juntados pelo `index`."""
    for campo, valor in delta.items():
        if valor is None or campo == "role":
            continue
        if campo == "tool_calls":
            for parte in valor:
                pedido = mensagem.setdefault("tool_calls", {}).setdefault(
                    parte["index"], {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                funcao = parte.get("function") or {}
                pedido["id"] = parte.get("id") or pedido["id"]
                pedido["function"]["name"] = funcao.get("name") or pedido["function"]["name"]
                pedido["function"]["arguments"] += funcao.get("arguments") or ""
        elif campo == "reasoning_details":  # o raciocínio, que o OpenRouter pede de volta na chamada seguinte
            for parte in valor:
                item = mensagem.setdefault(campo, {}).setdefault(parte.get("index", 0), {})
                for nome, conteudo in parte.items():
                    emendar = nome in ("text", "summary", "data") and isinstance(conteudo, str)
                    item[nome] = (item.get(nome) or "") + conteudo if emendar else conteudo
        elif isinstance(valor, str):
            mensagem[campo] = mensagem.get(campo, "") + valor
        else:
            mensagem[campo] = valor


def receber(pedacos, tela: Tela | None = None):
    """Lê todos os pedaços e devolve a resposta completa."""
    mensagem, fim, uso, erro, base = {}, None, None, None, None
    if tela:
        tela.comecar()
    try:
        for pedaco in pedacos:
            uso = getattr(pedaco, "usage", None) or uso
            erro = getattr(pedaco, "error", None) or erro
            for escolha in pedaco.choices or []:
                base = pedaco
                delta = escolha.delta.model_dump(exclude_none=True)
                juntar(mensagem, delta)
                if tela and delta.get("content"):
                    tela.escrever(delta["content"])
                fim = escolha.finish_reason or fim
    finally:
        if tela:
            tela.terminar()
    if base is None:
        return SimpleNamespace(choices=[], usage=uso, error=erro or "resposta vazia")
    for campo in ("tool_calls", "reasoning_details"):  # `juntar` os guarda por index; aqui viram listas, em ordem
        if campo in mensagem:
            mensagem[campo] = [mensagem[campo][indice] for indice in sorted(mensagem[campo])]
    # Sem o motivo do fim, a resposta foi interrompida: "length" faz o loop tratá-la como incompleta.
    return ChatCompletion.model_validate({
        "id": base.id, "object": "chat.completion", "created": base.created, "model": base.model,
        "choices": [{"index": 0, "finish_reason": fim or "length",
                     "message": {"content": None, **mensagem, "role": "assistant"}}],
        "usage": uso.model_dump() if uso else None})

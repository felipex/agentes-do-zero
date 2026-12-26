"""O tamanho do histórico: tudo o que está nele é reenviado, e cobrado, a cada chamada."""
REMOVIDO = "[resultado antigo removido para economizar contexto; chame a ferramenta de novo se precisar]"


def reduzir_contexto(mensagens: list[dict]) -> int:
    """Troca os resultados de ferramentas por um aviso curto e devolve quantos trocou.

    Perguntas e respostas ficam. As mensagens também ficam, porque a API exige um resultado para cada chamada.
    """
    trocados = 0
    for mensagem in mensagens:
        if mensagem["role"] == "tool" and len(mensagem["content"]) > len(REMOVIDO):
            mensagem["content"] = REMOVIDO
            trocados += 1
    return trocados

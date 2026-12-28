"""O gasto da chave da API, somando tudo o que a usa. O painel de cada resposta mostra só a sessão atual.

Veja docs/15-uso-diario.md.
"""
import os
from urllib.parse import urlsplit

from openai import OpenAI

import config


def consultar_chave() -> str:
    """Consulta o OpenRouter. Só mostra valores: a resposta traz também dados da conta e um trecho da chave."""
    if urlsplit(config.BASE_URL).hostname != "openrouter.ai":
        return "[a consulta de gasto só existe no OpenRouter; veja o gasto no site do seu provedor]"
    with OpenAI(base_url=config.BASE_URL, api_key=os.environ["LLM_API_KEY"], max_retries=config.MAX_TENTATIVAS,
                timeout=15) as cliente:
        resposta = cliente.get("/key", cast_to=object)

    def usd(campo: str) -> str:
        return f"US$ {float(dados[campo]):.4f}".replace(".", ",")

    try:
        dados = resposta["data"]
        limite = "sem limite definido" if dados["limit"] is None else f"{usd('limit_remaining')} de {usd('limit')}"
        return (f"Gasto da chave, em todos os usos (dia e mês no horário UTC):\n  hoje      {usd('usage_daily')}\n"
                f"  no mês    {usd('usage_monthly')}\n  restante  {limite}")
    except (KeyError, TypeError, ValueError):
        return "[o OpenRouter respondeu em um formato inesperado]"

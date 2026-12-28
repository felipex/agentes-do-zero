"""O medidor: quanto contexto foi enviado e quanto custou. Veja docs/02-custo.md."""
from dataclasses import dataclass

import config


@dataclass
class Uso:
    contexto: int = 0  # entrada da última chamada: o que ocupa a janela do modelo
    cache: int = 0
    saida: int = 0
    custo: float | None = 0.0  # None: não informado e sem preços para estimar
    total_entrada: int = 0  # soma de todas as chamadas: o que explica a cobrança
    total_saida: int = 0
    total_custo: float = 0.0
    estimado: bool = False  # alguma chamada da sessão teve o custo estimado


def estimar_custo(entrada: int, saida: int) -> float | None:
    """Usa os preços do config. Ignora o desconto de cache, então tende a errar para mais."""
    if config.PRECO_ENTRADA is None or config.PRECO_SAIDA is None:
        return None
    return (entrada * config.PRECO_ENTRADA + saida * config.PRECO_SAIDA) / 1_000_000


def registrar_uso(uso: Uso, resposta) -> None:
    dados = resposta.usage
    detalhes = getattr(dados, "prompt_tokens_details", None)
    uso.contexto = getattr(dados, "prompt_tokens", 0)
    uso.cache = getattr(detalhes, "cached_tokens", 0) or 0
    uso.saida = getattr(dados, "completion_tokens", 0)
    uso.custo = getattr(dados, "cost", None)  # campo do OpenRouter, fora do padrão da OpenAI
    if uso.custo is None and dados is not None:
        uso.custo = estimar_custo(uso.contexto, uso.saida)
        uso.estimado = uso.estimado or uso.custo is not None
    uso.total_entrada += uso.contexto
    uso.total_saida += uso.saida
    uso.total_custo += uso.custo or 0


def mostrar_painel(uso: Uso, passo: int) -> None:
    def n(valor: int) -> str:
        return f"{valor:,}".replace(",", ".")

    def usd(valor: float | None) -> str:
        return "não informado" if valor is None else f"US$ {valor:.6f}".replace(".", ",")

    ocupado = f"{uso.contexto / config.JANELA:.1%}".replace(".", ",")
    linhas = [
        f"contexto   {n(uso.contexto)} / {n(config.JANELA)} tokens ({ocupado})",
        f"chamada    entrada {n(uso.contexto)} (cache {n(uso.cache)}) | saída {n(uso.saida)}",
        f"sessão     entrada {n(uso.total_entrada)} | saída {n(uso.total_saida)}",
        f"custo      chamada {usd(uso.custo)} | sessão {usd(uso.total_custo)} de {usd(config.MAX_CUSTO)}{' (estimado)' if uso.estimado else ''}",
    ]
    titulo = f"┌─ passo {passo} · {config.MODELO} "
    largura = max(len(titulo) - 2, *map(len, linhas))
    print(titulo.ljust(largura + 3, "─") + "┐")
    for linha in linhas:
        print(f"│ {linha.ljust(largura)} │")
    print("└" + "─" * (largura + 2) + "┘")


def verificar_orcamento(uso: Uso) -> str | None:
    """Devolve o motivo para parar, ou None se o loop pode continuar."""
    if uso.custo is None:  # sem saber quanto custa, o limite não protegeria
        return "Parei: o provedor não informou o custo. Defina PRECO_ENTRADA e PRECO_SAIDA no config.py para estimá-lo."
    if uso.total_custo >= config.MAX_CUSTO:
        return f"Parei: a sessão atingiu o limite de gasto de US$ {config.MAX_CUSTO}."
    return None

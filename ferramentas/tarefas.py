"""A lista de tarefas que o modelo mantém em pedidos longos.

A lista inteira vem em cada chamada e fica no histórico, então nada é guardado aqui: a ferramenta só confere e mostra.
Veja docs/14-tarefas-e-hooks.md.
"""
from seguranca.permissoes import visivel

SINAIS = {"a fazer": "[ ]", "fazendo": "[>]", "feita": "[x]"}
MAX_TAREFAS = 20


def planejar(tarefas: list[dict]) -> str:
    if not 2 <= len(tarefas) <= MAX_TAREFAS:
        raise ValueError(f"a lista deve ter de 2 a {MAX_TAREFAS} tarefas; para um pedido simples, não use lista")
    for tarefa in tarefas:
        if tarefa["situacao"] not in SINAIS:
            raise ValueError(f"situação inválida. Use: {', '.join(SINAIS)}")
        if not tarefa["texto"].strip():
            raise ValueError("há uma tarefa sem texto")
    if sum(tarefa["situacao"] == "fazendo" for tarefa in tarefas) > 1:
        raise ValueError("só uma tarefa pode estar 'fazendo'")
    for tarefa in tarefas:
        print(f"  {SINAIS[tarefa['situacao']]} {visivel(' '.join(tarefa['texto'].split()))[:200]}")
    feitas = sum(tarefa["situacao"] == "feita" for tarefa in tarefas)
    if feitas == len(tarefas):
        return "Todas as tarefas estão feitas."
    return f"Lista atualizada: {feitas} de {len(tarefas)} feitas. Continue, ou explique ao usuário o que não dá para fazer."

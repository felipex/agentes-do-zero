# Rascunho: o resumo do contexto

O que sobrou do antigo capítulo sobre contexto e custo, para o capítulo 13 (resumo e memória). O resto foi para o [capítulo 2](../02-custo.md) e o [capítulo 5](../05-conversa.md).

**Código:** [`nucleo/contexto.py`](../../nucleo/contexto.py).

## O resumo

Acima de `MAX_CONTEXTO` (50 mil tokens), o projeto troca a parte antiga da conversa por um **resumo** escrito pelo próprio modelo. Isso é uma troca, não uma melhoria: um resumo guarda o que parecia importante quando foi feito.

Fiz um teste 3 vezes, com um limite bem baixo para forçar o resumo: contei meu nome, pedi para ler a lista de salas e perguntei sobre a sala 10. Depois do resumo:

| Pergunta | Resultado |
| --- | --- |
| Qual é o meu nome? | Lembrou, 3 de 3 |
| Onde está a chave da sala 120, sem ler de novo? | Não sabia, 3 de 3 |

O resumo guardou o nome e a sala 10, que tinham aparecido na conversa. As outras 249 salas sumiram. Nas três vezes, o modelo disse que não sabia, em vez de inventar, e se ofereceu para ler o arquivo de novo.

## Por que foi feito assim

**O prompt de sistema é montado uma vez por conversa.** Regras, skills e lembranças entram no começo e não mudam depois. Uma lembrança nova só aparece ali na próxima conversa.

**O resumo nunca separa um pedido do resultado dele.** `achar_corte` só corta entre grupos completos, pelo motivo do exercício 3 do capítulo 1.

**A pergunta em andamento nunca é resumida.** Senão, o modelo trabalharia a partir de uma versão aproximada do que você pediu.

**Se o resumo falhar, há um plano B.** Os resultados antigos são trocados por um aviso curto, e o modelo pode chamar a ferramenta de novo.

## Exercícios

### O que o resumo esquece

No `config.py`, mude três valores para forçar um resumo logo no começo:

```python
MAX_CONTEXTO = 5_000
MAX_CARACTERES_RECENTES = 500
MIN_CARACTERES_RESUMO = 1_000
```

Abra uma conversa na mesma pasta e envie, nesta ordem:

1. `Meu nome é Rosa. Leia salas.txt e diga quantos lugares tem a sala 10.`
2. `Obrigada!`
3. `Qual é o meu nome?`
4. `Sem ler o arquivo de novo: onde está a chave da sala 120?`

Depois, volte os valores ao que eram: `50_000`, `40_000` e `4_000`.

<details><summary>O que observar</summary>

Depois do "Obrigada!", aparece `[contexto acima de 5000 tokens: ... viraram um resumo ...]`. O nome sobrevive e a sala 120, não. O certo seria o armário 8.
</details>

### Pense em um caso ruim

Imagine que você passou uma hora trabalhando com o agente e, no começo, disse "nunca altere o arquivo contrato.txt". O contexto passa do limite e vira resumo. O que pode dar errado? Onde essa regra estaria mais segura?

<details><summary>Uma resposta</summary>

O pedido de resumo manda guardar o que o usuário "pediu e prefere", mas quem escolhe as palavras é o modelo, e a regra pode sumir ou ficar mais fraca. Lugares melhores: o `AGENTS.md` da pasta, que entra no prompt de sistema e nunca é resumido, ou um hook, que não depende do modelo (capítulo 3).
</details>

## Pergunta de revisão

Por que não resumir a conversa a cada pergunta, para manter tudo pequeno? Cada resumo é mais uma chamada paga, muda o começo da conversa, o que desperdiça o cache, e perde detalhes. Resumos de resumos perdem cada vez mais.

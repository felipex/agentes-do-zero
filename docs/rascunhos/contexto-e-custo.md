# 4. Contexto e custo

**No código:** [`docs/exemplos/historico.py`](../exemplos/historico.py) (exemplo), [`nucleo/uso.py`](../../nucleo/uso.py) (o medidor e o limite de gasto) e [`nucleo/contexto.py`](../../nucleo/contexto.py) (o resumo).

## A ideia

No [capítulo 1](../01-o-loop.md), vimos que o modelo não guarda nada: a cada chamada, o programa reenvia a conversa inteira. Três palavras ajudam a pensar nisso:

- **Token:** o pedaço de texto que o modelo lê e escreve, em geral um pouco menor que uma palavra. A cobrança é por token, e os de saída custam mais que os de entrada.
- **Contexto:** tudo o que é enviado em uma chamada: instruções, descrições das ferramentas, perguntas, respostas e resultados.
- **Janela:** o maior contexto que o modelo aceita. No modelo atual, cerca de 1 milhão de tokens.

A janela quase nunca é o problema. O custo e a qualidade aparecem bem antes.

## Quanto custa uma conversa

O `historico.py` faz cinco perguntas curtas sobre uma lista de 250 salas, com cerca de 5 mil tokens:

```bash
uv run --env-file .env docs/exemplos/historico.py
```

```
pergunta  entrada   cache     custo  |  soma entrada  soma custo  provedor
       1     5297    5248  0.000034  |          5297    0.000034  Together
       2     5321    5248  0.000032  |         10618    0.000066  Together
       3     5347    5248  0.000034  |         15965    0.000100  Together
       4     5374    5248  0.000033  |         21339    0.000133  Together
       5     5398    5248  0.000036  |         26737    0.000169  Together
```

Compare duas colunas:

- **`entrada`** quase não cresce. É o tamanho do contexto **agora**.
- **`soma entrada`** cresce 5 mil por pergunta. É o que foi **cobrado** até aqui.

A lista foi enviada cinco vezes, uma para cada pergunta. Se fosse o resultado de uma ferramenta, seria igual: um arquivo lido no começo é pago de novo em cada chamada até o fim da conversa.

## O cache

Reler o mesmo texto seria um desperdício, então os provedores guardam o trabalho já feito sobre o **começo** da entrada. Se a chamada seguinte começar exatamente igual, essa parte sai bem mais barata. É a coluna `cache`.

A palavra importante é *começo*. O cache vale até o primeiro caractere diferente. Para ver o efeito, o exemplo pode incluir a hora atual em dois lugares. Rodei cada versão 3 vezes, com 5 perguntas em cada (28/12/2026):

| Onde está a hora | Chamadas com cache | Custo das 5 perguntas |
| --- | --- | --- |
| Não vai | 15 de 15 | US$ 0,00015 a 0,00020 |
| No fim, junto da pergunta | 13 de 15 | US$ 0,00017 a 0,00087 |
| Na primeira linha | **0 de 15** | US$ 0,00218 a 0,00281 |

Uma linha no lugar errado deixou a conversa mais de dez vezes mais cara que a versão sem hora, e nada na resposta indica isso. Só dá para perceber medindo.

**O cache não é garantido.** O OpenRouter distribui os pedidos entre várias empresas que oferecem o mesmo modelo, cada uma com seu preço e seu cache. A coluna `provedor` mostra quem atendeu. Por isso a primeira pergunta costuma custar mais, e os seus números serão diferentes dos meus.

## Quando a conversa fica grande demais

Acima de `MAX_CONTEXTO` (50 mil tokens), o projeto troca a parte antiga da conversa por um **resumo** escrito pelo próprio modelo. Isso é uma troca, não uma melhoria: um resumo guarda o que parecia importante quando foi feito.

Fiz um teste 3 vezes, com um limite bem baixo para forçar o resumo: contei meu nome, pedi para ler a lista de salas e perguntei sobre a sala 10. Depois do resumo:

| Pergunta | Resultado |
| --- | --- |
| Qual é o meu nome? | Lembrou, 3 de 3 |
| Onde está a chave da sala 120, sem ler de novo? | Não sabia, 3 de 3 |

O resumo guardou o nome e a sala 10, que tinham aparecido na conversa. As outras 249 salas sumiram. Nas três vezes, o modelo disse que não sabia, em vez de inventar, e se ofereceu para ler o arquivo de novo.

## Por que foi feito assim

**O histórico só cresce pelo fim.** Mensagens antigas não são editadas, então o começo continua igual e o cache funciona. O resumo quebra isso uma vez, e é mais um motivo para não resumir a toda hora.

**O prompt de sistema é montado uma vez por conversa.** Regras, skills e lembranças entram no começo e não mudam depois. Uma lembrança nova só aparece ali na próxima conversa.

**`MAX_CONTEXTO` é muito menor que a janela.** Esperar chegar a 1 milhão de tokens significaria pagar por eles em cada chamada.

**O resumo nunca separa um pedido do resultado dele.** `achar_corte` só corta entre grupos completos, pelo motivo do exercício 3 do capítulo 1.

**A pergunta em andamento nunca é resumida.** Senão, o modelo trabalharia a partir de uma versão aproximada do que você pediu.

**Se o resumo falhar, há um plano B.** Os resultados antigos são trocados por um aviso curto, e o modelo pode chamar a ferramenta de novo.

**O limite de gasto é conferido antes de cada chamada.** O custo só é conhecido depois da resposta, então a última pode passar um pouco do limite. O que não acontece é continuar gastando depois disso.

**Sem saber o custo, o agente para.** Se o provedor não informar o valor e não houver preço para estimar, seguir seria gastar às cegas.

## Exercícios

Os exercícios 1 a 3 chamam a API. Todos juntos custam menos de um centavo de dólar.

### 1. Onde colocar a hora

Rode o `historico.py` com `HORA = ""`, `"comeco"` e `"fim"`. Em um agente de verdade, que outras informações mudam a cada chamada e deveriam ficar no fim?

<details><summary>O que observar</summary>

A coluna `cache` fica em zero só com `"comeco"`. Se aparecer um zero isolado nas outras, veja se foi a primeira pergunta ou se o provedor mudou.

Outros exemplos: a lista de arquivos da pasta, a situação do git, o saldo restante e a localização do usuário.
</details>

### 2. Leia o painel

Abra uma conversa na pasta das salas e faça três perguntas, a primeira delas sobre uma sala:

```bash
uv run --env-file .env agente.py --pasta docs/exemplos/pasta_salas
```

No painel, compare `contexto` e `sessão`. Quando você usa `/limpar`, qual dos dois volta a cair na pergunta seguinte?

<details><summary>O que observar</summary>

O `contexto`, porque a lista de salas saiu do histórico. A `sessão` continua somando: o que já foi gasto não volta.

Repare também que a primeira pergunta tem pelo menos dois passos. Se o modelo ler o arquivo inteiro, o contexto dá um salto de uns 5 mil tokens. Se ele usar só a busca, o salto é bem menor.
</details>

### 3. O que o resumo esquece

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

### 4. Pense em um caso ruim

Imagine que você passou uma hora trabalhando com o agente e, no começo, disse "nunca altere o arquivo contrato.txt". O contexto passa do limite e vira resumo. O que pode dar errado? Onde essa regra estaria mais segura?

<details><summary>Uma resposta</summary>

O pedido de resumo manda guardar o que o usuário "pediu e prefere", mas quem escolhe as palavras é o modelo, e a regra pode sumir ou ficar mais fraca. Lugares melhores: o `AGENTS.md` da pasta, que entra no prompt de sistema e nunca é resumido, ou um hook, que não depende do modelo (capítulo 3).
</details>

## Para conferir se entendeu

1. Uma pergunta de cinco palavras, no fim de uma conversa longa, custa quase o mesmo que uma de cem palavras. Por quê?
2. Qual é a diferença entre o contexto atual e o total de entrada da sessão?
3. Você acrescentou a data de hoje na primeira linha do prompt de sistema. Quanto isso atrapalha o cache? E se fosse a hora com segundos?
4. Por que não resumir a conversa a cada pergunta, para manter tudo pequeno?

<details><summary>Respostas</summary>

1. Porque o que pesa é a conversa inteira, reenviada nas duas. A pergunta nova é uma parte mínima.
2. O contexto é o tamanho da última chamada. O total é a soma de todas, e é ele que explica a cobrança.
3. A data muda uma vez por dia, então quase não atrapalha. A hora com segundos muda em toda chamada e impede o cache.
4. Cada resumo é mais uma chamada paga, muda o começo da conversa, o que desperdiça o cache, e perde detalhes. Resumos de resumos perdem cada vez mais.
</details>

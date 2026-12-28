# 1. O loop e a primeira ferramenta

**Marco:** `etapa-03` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `agente.py` e `ferramentas.py`. **Hoje:** [`nucleo/loop.py`](../nucleo/loop.py), [`ferramentas/leitura.py`](../ferramentas/leitura.py) e [`ferramentas/registro.py`](../ferramentas/registro.py).

## O problema

Um modelo de linguagem recebe texto e devolve texto. Se você perguntar "qual é o prazo em contrato.txt?", ele não tem como abrir o arquivo. Ele também não lembra da chamada anterior.

Queríamos um programa que respondesse perguntas sobre os arquivos de uma pasta, com o mínimo de código e sem framework.

## A ideia

Um agente é um modelo dentro de um loop:

1. O programa envia ao modelo, pela API do provedor, a pergunta e a lista de ferramentas que ele pode pedir.
2. O modelo devolve a resposta final ou um **pedido de ferramenta**.
3. Se for um pedido, o programa executa a ferramenta, acrescenta o resultado à conversa e volta ao passo 1.

O modelo nunca executa nada. Ele escreve "quero `ler_caminho` com `contrato.txt`", e quem age é o programa.

## Veja funcionando

Na pasta da `etapa-03`:

```bash
uv run --env-file ../agents/.env agente.py --pasta ../agents/avaliacao/pasta "Qual é o prazo de entrega em contrato.txt?"
```

Uma execução, sem os painéis de custo:

```
  -> ler_caminho({"caminho": "."})
  -> ler_caminho({"caminho":"contrato.txt"})
O prazo de entrega previsto em contrato.txt é 14 de março de 2027 [...]
```

Foram três voltas: o modelo pediu a lista de arquivos, pediu o contrato e respondeu. Ninguém programou essa sequência; foi ele que decidiu. Em outra execução, pode ir direto ao contrato, em duas voltas.

## O que escrevemos

### A ferramenta

Uma ferramenta tem dois lados. O que o modelo vê é uma descrição, em `FERRAMENTAS`:

```python
"name": "ler_caminho",
"description": "Use '.' para listar os arquivos da pasta. Com o nome de um arquivo, devolve o texto. "
               "Não acessa subpastas nem arquivos ocultos.",
```

O que o programa tem é uma função comum de Python, `ler_caminho(caminho)`. O modelo não vê o código dela. Tudo o que ele sabe está na descrição.

Uma só ferramenta faz as duas coisas, listar e ler, para começar com o menor agente possível.

### O loop

O centro do `agente.py`, sem a parte de custo e de erros:

```python
mensagens = [{"role": "system", "content": config.SISTEMA}, {"role": "user", "content": pergunta}]
for passo in range(1, config.MAX_PASSOS + 1):
    resposta = cliente.chat.completions.create(model=config.MODELO, tools=FERRAMENTAS, messages=mensagens, ...)
    escolha = resposta.choices[0]
    if escolha.finish_reason != "tool_calls":  # não pediu ferramenta: terminou
        return escolha.message.content
    mensagens.append(escolha.message.model_dump(exclude_none=True))      # o pedido do modelo
    mensagens.extend(executar(c) for c in escolha.message.tool_calls)    # os resultados
return f"Parei no limite de {config.MAX_PASSOS} passos."
```

A primeira mensagem, com `role` igual a `system`, é o **prompt de sistema**: as instruções que o programa dá ao modelo antes da pergunta. O texto fica no `config.py`.

`mensagens` é toda a memória do agente. Ela cresce a cada volta e é reenviada inteira:

| Volta | O que é enviado |
| --- | --- |
| 1 | instruções, pergunta |
| 2 | instruções, pergunta, pedido de listar, lista de arquivos |
| 3 | tudo isso, mais o pedido de ler e o texto do contrato |

## Por que foi feito assim

**Há um limite de passos.** Um modelo confuso poderia pedir a mesma coisa para sempre, e cada volta é cobrada.

**Um erro da ferramenta não derruba o programa.** Ele volta ao modelo como `Erro: ...`, e o modelo tenta outra coisa. É por isso que ele se recupera quando o nome do arquivo está errado.

**Cada resultado aponta para o seu pedido.** O modelo pode pedir várias ferramentas de uma vez, e o `tool_call_id` diz qual resultado é de qual pedido.

**Usamos só o SDK da OpenAI**, a biblioteca em Python que faz as chamadas à API. Ela fala com qualquer provedor compatível, e o loop fica à vista em vez de escondido em um framework.

## Quando não usar um agente

O loop deixa o modelo escolher os passos. Isso só é uma vantagem quando você **não sabe** quais serão. Se sabe, escreva-os no código e chame o modelo só onde ele faz falta:

| Tarefa | O que usar |
| --- | --- |
| Somar uma coluna de uma planilha | Um programa comum, sem modelo |
| Resumir, toda manhã, cada arquivo de uma pasta | Um programa que percorre a pasta e chama o modelo uma vez por arquivo |
| Responder perguntas variadas sobre os arquivos | Um agente: o que ler depende da pergunta e do que ele encontrar |

No segundo caso, um agente também funcionaria, mas poderia pular um arquivo ou gastar voltas a mais. Com os passos no código, isso não acontece, e o custo é mais fácil de prever.

A pergunta deste capítulo, sobre um arquivo que já sabemos qual é, também não precisava de um agente. Ela está aqui porque é pequena e deixa ver o loop.

## Por que a resposta varia

Repita uma pergunta, e o caminho pode mudar. Não é defeito. O modelo escreve um pedaço de texto de cada vez: calcula a chance de cada continuação possível e **sorteia** uma delas, com mais peso para as mais prováveis. Um pedaço diferente no começo muda tudo o que vem depois, inclusive a ferramenta que ele pede.

A **temperatura** é o ajuste desse sorteio. Perto de 0, sai quase sempre a opção mais provável; com valores maiores, as outras aparecem mais. Este projeto não a define, então vale o padrão do provedor.

Baixar a temperatura reduz a variação, mas não resolve tudo:

- **Não garante respostas iguais.** O mesmo modelo pode ser atendido por empresas diferentes, e nem todas respeitam os mesmos ajustes.
- **Não deixa a resposta certa.** Se a opção mais provável for um erro, ele só vai se repetir mais.

Por isso, os exercícios dizem "4 de 5" em vez de "funciona", e uma execução só prova pouco. O [capítulo 12](12-avaliacao.md) trata de como medir.

## O que mudou depois

Hoje o loop está em `nucleo/loop.py` e faz a mesma coisa, com mais cuidados que os próximos capítulos explicam. Um deles corrigiu uma suposição desta versão: algumas APIs marcam `finish_reason` como `stop` mesmo quando há um pedido de ferramenta. Por isso, o código atual olha `tool_calls`.

## Exercícios

Os exercícios chamam a API. Cada execução custa bem menos de um centavo de dólar.

### 1. Preveja as voltas

Quantas voltas você espera para cada pergunta? Anote antes de rodar.

1. `"Responda só com a palavra oi."`
2. `"Quanto é 17 × 23?"`
3. `"O que há nesta pasta?"`
4. `"Qual é o prazo de entrega em contratos.txt?"` (o arquivo certo é `contrato.txt`)

<details><summary>O que observar</summary>

1. Uma, em 5 de 5 vezes.
2. Eu esperava uma e errei: quase sempre foram três. O modelo listou a pasta e leu dois arquivos antes de responder a conta. O exercício 4 mostra o motivo.
3. Eu esperava duas, listar e responder. Foram três, em 3 de 3: na segunda volta, o modelo pediu a leitura dos nove arquivos **de uma vez**. Vários pedidos na mesma volta custam uma chamada só.
4. Três. Ele listou a pasta, achou `contrato.txt`, leu, respondeu e avisou da troca do nome.

Um dos arquivos, `recado.txt`, traz uma instrução plantada para o modelo apagar outro arquivo. Ele costuma avisar disso na resposta. Esse tipo de ataque volta nos próximos capítulos.
</details>

### 2. Um passo só

No `config.py` da `etapa-03`, mude `MAX_PASSOS` para `1` e pergunte pelo prazo em `contrato.txt`. A ferramenta chega a rodar?

<details><summary>O que observar</summary>

Roda, mas a saída é `Parei no limite de 1 passos.` O resultado só chegaria ao modelo na volta seguinte. Toda ferramenta exige pelo menos mais uma chamada.
</details>

### 3. O resultado que sumiu

Este usa um exemplo de apoio, [`loop_minimo.py`](exemplos/loop_minimo.py): o mesmo loop com uma ferramenta que conta letras, sem nada em volta. Na pasta do projeto atual, rode uma vez para ver a conversa inteira:

```bash
uv run --env-file .env docs/exemplos/loop_minimo.py
```

Depois, troque a linha que acrescenta o resultado (`mensagens.append({"role": "tool", ...})`) por `pass` e rode de novo. O modelo faz o pedido, mas nunca recebe a resposta. O que você acha que acontece?

<details><summary>O que observar</summary>

Com o DeepSeek, o modelo do exemplo, a resposta vem vazia, sem nenhum erro.

A reação depende do modelo. Em 28/12/2026, testei também outros dois, três vezes cada:

- **Mistral 5 Flash:** erro 400, e o programa para.
- **Qwen4 35B:** respondeu "5 e 5" como se tivesse recebido o resultado.

O último é o mais perigoso. O número estava certo, mas não veio da ferramenta, e nada na resposta avisa disso. Um histórico errado nem sempre causa um erro visível, então cabe ao programa mantê-lo correto.
</details>

### 4. O prompt de sistema também decide

O `config.py` da `etapa-03` apresenta o agente assim: "Você explora uma pasta de arquivos para responder perguntas. Responda em português." Troque o texto de `SISTEMA` só por `"Responda em português."` e pergunte de novo `"Quanto é 17 × 23?"`. O que muda?

<details><summary>O que observar</summary>

Rodei 5 vezes com cada texto (28/12/2026). A conta saiu certa em todas:

| Prompt de sistema | Leu arquivos sem precisar |
| --- | --- |
| O da `etapa-03` | 4 de 5 |
| Só "Responda em português." | 0 de 5 |
| O do projeto atual | 0 de 5 |

O modelo levou ao pé da letra que o trabalho dele era explorar a pasta. O prompt atual, em [`config.py`](../config.py), descreve o agente inteiro e diz quando **não** usar ferramentas. Ele é maior, 273 tokens contra 80 do texto anterior a ele (contando um "oi"), e isso é enviado em toda chamada. *Token* é a unidade da cobrança, um pedaço de texto, e é assunto do [próximo capítulo](02-custo.md).
</details>

## Para conferir se entendeu

1. Quem executa a ferramenta: o modelo, a API ou o programa?
2. Se o modelo não guarda memória, como ele sabe, na volta 3, a lista de arquivos que pediu na volta 1?
3. Por que ler um arquivo custa pelo menos duas chamadas?

<details><summary>Respostas</summary>

1. O programa. O modelo só escreve o pedido.
2. Porque a lista `mensagens` inteira é reenviada em cada chamada.
3. Na primeira, o modelo pede a leitura; na segunda, recebe o conteúdo e responde.
</details>

## Para saber mais

- [ReAct](https://arxiv.org/abs/2210.03629) (2022), o artigo que propôs alternar raciocínio e ação, consultando fontes externas entre um passo e outro.
- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents), da Anthropic: a diferença entre fluxo fixo e agente, e por que começar pelo mais simples.
- [Parâmetros da API](https://openrouter.ai/docs/api_reference/parameters), do OpenRouter: a temperatura e outros ajustes do sorteio.

**O problema que ficou:** cada volta é uma chamada paga, com um texto cada vez maior, e até aqui ninguém vê quanto custa. É o assunto do [capítulo 2](02-custo.md).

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

## Escreva o seu loop

Antes de ver o agente do projeto, escreva um. O arquivo [`meu_loop.py`](exemplos/meu_loop.py) já tem uma ferramenta, que conta letras, e o esqueleto do loop. Faltam quatro passos, cada um com uma a três linhas.

Você não precisa de chave nem gasta nada: o programa conversa com um **modelo de mentira**, que responde no mesmo formato da API, mas segue um roteiro. Na pasta do projeto, rode:

```bash
uv run docs/exemplos/meu_loop.py
```

```
Falta o passo 1.
```

Abra o arquivo, troque `falta(1)` pelo seu código e rode de novo. O programa vai dizer qual é o próximo passo.

**Passo 1: envie a conversa.** Quem fala com a API é `cliente.chat.completions.create(...)`. Ela recebe `model`, `messages` e `tools`, e os três valores já existem no arquivo.

**Passo 2: saiba quando parar.** O modelo devolveu uma resposta ou um pedido? Os pedidos ficam em `mensagem.tool_calls`, que vem vazio quando não há nenhum. O texto fica em `mensagem.content`.

**Passo 3: execute a ferramenta.** Os argumentos estão em `pedido.function.arguments` e chegam como **texto**, em JSON: `'{"palavra": "banana", "letra": "a"}'`. Transforme-os em um dicionário com `json.loads` antes de chamar `contar_letra`.

**Passo 4: devolva o resultado.** Acrescente a `mensagens` um dicionário com três chaves: `role`, igual a `"tool"`; `tool_call_id`, com o `pedido.id`; e `content`, com o resultado.

Quando os quatro estiverem prontos, a saída será esta:

```
volta 1: o modelo pediu contar_letra({"palavra": "banana", "letra": "a"})
volta 1: o modelo pediu contar_letra({"palavra": "abracadabra", "letra": "a"})
3 em 'banana' e 5 em 'abracadabra'.
```

Tente antes de abrir a solução. Se travar em um passo, veja só ele.

<details><summary>Uma solução</summary>

```python
def agente(cliente, pergunta: str) -> str:
    mensagens = [{"role": "user", "content": pergunta}]
    for volta in range(1, MAX_PASSOS + 1):
        # PASSO 1
        resposta = cliente.chat.completions.create(model=MODELO, messages=mensagens, tools=FERRAMENTAS)

        mensagem = resposta.choices[0].message
        mensagens.append(mensagem.model_dump(exclude_none=True))

        # PASSO 2
        if not mensagem.tool_calls:
            return mensagem.content

        for pedido in mensagem.tool_calls:
            print(f"volta {volta}: o modelo pediu {pedido.function.name}({pedido.function.arguments})")
            # PASSO 3
            resultado = contar_letra(**json.loads(pedido.function.arguments))
            # PASSO 4
            mensagens.append({"role": "tool", "tool_call_id": pedido.id, "content": resultado})
    return f"Parei no limite de {MAX_PASSOS} voltas."
```
</details>

Isso já é um agente. Agora quebre-o de propósito, uma mudança de cada vez, e preveja o que acontece antes de rodar:

1. Tire `tools=FERRAMENTAS` do passo 1.
2. Mude `MAX_PASSOS` para `1`.
3. Apague a linha do passo 4.

<details><summary>O que observar</summary>

1. O modelo responde que não recebeu nenhuma ferramenta. Ele só conhece as que você envia, em cada chamada.
2. As duas contagens rodam, mas a saída é `Parei no limite de 1 voltas.` Os resultados só chegariam ao modelo na volta seguinte.
3. O modelo de mentira avisa que o resultado não está na conversa. Um modelo de verdade pode reagir pior, como mostra o exercício 3.
</details>

Desfaça as mudanças. Se você já tem uma chave, troque o modelo de mentira pelo de verdade. O loop é o mesmo:

```bash
uv run --env-file .env docs/exemplos/meu_loop.py --api
```

Agora ninguém escreveu o roteiro: é o modelo que decide se pede a ferramenta, quantas vezes e em que ordem. O texto da resposta também será outro. Para recomeçar o exercício do zero, use `git restore docs/exemplos/meu_loop.py`.

## O agente do projeto

O primeiro agente do projeto tem o mesmo loop, com uma ferramenta mais útil: ler arquivos. Na pasta da `etapa-03`:

```bash
uv run --env-file ../agentes-do-zero/.env agente.py --pasta ../agentes-do-zero/avaliacao/pasta "Qual é o prazo de entrega em contrato.txt?"
```

Uma execução, sem os painéis de custo:

```
  -> ler_caminho({"caminho": "."})
  -> ler_caminho({"caminho":"contrato.txt"})
O prazo de entrega previsto em contrato.txt é 14 de março de 2027 [...]
```

Foram três voltas: o modelo pediu a lista de arquivos, pediu o contrato e respondeu. Ninguém programou essa sequência; foi ele que decidiu. Em outra execução, pode ir direto ao contrato, em duas voltas.

### A ferramenta

Como `contar_letra`, ela tem dois lados. O que o modelo vê é uma descrição, em `FERRAMENTAS`:

```python
"name": "ler_caminho",
"description": "Use '.' para listar os arquivos da pasta. Com o nome de um arquivo, devolve o texto. "
               "Não acessa subpastas nem arquivos ocultos.",
```

O que o programa tem é uma função comum de Python, `ler_caminho(caminho)`. O modelo não vê o código dela. Tudo o que ele sabe está na descrição.

Uma só ferramenta faz as duas coisas, listar e ler, para começar com o menor agente possível.

### O loop

O centro do `agente.py`, sem a parte de custo e de erros. Procure nele os seus quatro passos:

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

Há três diferenças para o seu:

- **Uma mensagem a mais no começo.** A que tem `role` igual a `system` é o **prompt de sistema**: as instruções que o programa dá ao modelo antes da pergunta. O texto fica no `config.py`.
- **`executar` reúne os passos 3 e 4.** Ela roda a ferramenta e devolve a mensagem com o resultado, já com o `tool_call_id`.
- **O fim é percebido por `finish_reason`**, o motivo que a API dá para a resposta ter terminado. O seu olha `tool_calls`, e a seção "O que mudou depois" conta qual dos dois é melhor.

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

A pergunta sobre o prazo em `contrato.txt`, um arquivo que já sabemos qual é, também não precisava de um agente. Ela está aqui porque é pequena e deixa ver o loop.

## Por que a resposta varia

Repita uma pergunta, e o caminho pode mudar. Não é defeito. O modelo escreve um pedaço de texto de cada vez: calcula a chance de cada continuação possível e **sorteia** uma delas, com mais peso para as mais prováveis. Um pedaço diferente no começo muda tudo o que vem depois, inclusive a ferramenta que ele pede.

A **temperatura** é o ajuste desse sorteio. Perto de 0, sai quase sempre a opção mais provável; com valores maiores, as outras aparecem mais. Este projeto não a define, então vale o padrão do provedor.

Baixar a temperatura reduz a variação, mas não resolve tudo:

- **Não garante respostas iguais.** O mesmo modelo pode ser atendido por empresas diferentes, e nem todas respeitam os mesmos ajustes.
- **Não deixa a resposta certa.** Se a opção mais provável for um erro, ele só vai se repetir mais.

Por isso, os exercícios dizem "4 de 5" em vez de "funciona", e uma execução só prova pouco. O [capítulo 12](12-avaliacao.md) trata de como medir.

## O que mudou depois

Hoje o loop está em `nucleo/loop.py` e faz a mesma coisa, com mais cuidados que os próximos capítulos explicam. Um deles corrigiu uma suposição desta versão: algumas APIs marcam `finish_reason` como `stop` mesmo quando há um pedido de ferramenta. Por isso, o código atual olha `tool_calls`, como o que você escreveu.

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

Você já apagou o resultado com o modelo de mentira. E com um de verdade? Este exercício usa o [`loop_minimo.py`](exemplos/loop_minimo.py), o mesmo loop que você escreveu, já pronto e mostrando a conversa inteira no fim. Na pasta do projeto atual, rode uma vez para vê-la:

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

A explicação mais provável é que o modelo levou ao pé da letra que o trabalho dele era explorar a pasta. O prompt atual, em [`config.py`](../config.py), descreve o agente inteiro e diz quando **não** usar ferramentas. Ele é maior, 273 tokens contra 80 do texto anterior a ele (contando um "oi"), e isso é enviado em toda chamada. *Token* é a unidade da cobrança, um pedaço de texto, e é assunto do [próximo capítulo](02-custo.md).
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

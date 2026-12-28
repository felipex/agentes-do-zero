# 1. O loop

**No código:** [`docs/exemplos/loop_minimo.py`](exemplos/loop_minimo.py) (versão mínima) e [`nucleo/loop.py`](../nucleo/loop.py) (a do projeto).

## A ideia

Um modelo de linguagem só faz uma coisa: recebe texto e devolve texto. Ele não abre arquivos, não acessa a internet e não lembra da chamada anterior.

Um agente é esse modelo dentro de um loop:

1. O programa envia a pergunta e uma lista de ferramentas que o modelo pode pedir.
2. O modelo responde de um de dois jeitos: com a resposta final ou com um **pedido de ferramenta**.
3. Se for um pedido, o programa executa a ferramenta, acrescenta o resultado à conversa e volta ao passo 1.

O modelo nunca executa nada. Ele escreve algo como "quero `contar_letra` com estes argumentos", e quem decide se isso vai acontecer é o programa. Toda a segurança do projeto se apoia nessa separação.

## O menor agente possível

O `loop_minimo.py` cabe em uma tela e não depende do resto do projeto. O centro dele é este:

```python
for _ in range(MAX_PASSOS):
    resposta = cliente.chat.completions.create(model=MODELO, messages=mensagens, tools=FERRAMENTAS)
    mensagem = resposta.choices[0].message
    mensagens.append(mensagem.model_dump(exclude_none=True))
    if not mensagem.tool_calls:  # não pediu nada: é a resposta final
        break
    for pedido in mensagem.tool_calls:
        argumentos = json.loads(pedido.function.arguments)  # chegam como texto
        resultado = contar_letra(**argumentos)
        mensagens.append({"role": "tool", "tool_call_id": pedido.id, "content": resultado})
```

Rode e veja a conversa inteira:

```bash
uv run --env-file .env docs/exemplos/loop_minimo.py
```

```
user       Quantas letras 'a' há em 'abracadabra' e em 'araraquara'?
assistant  pede contar_letra({"letra": "a", "palavra": "abracadabra"}) | pede contar_letra({"letra": "a", "palavra": "araraquara"})
tool       5
tool       5
assistant  Em “abracadabra” há 5 letras “a”. Em “araraquara” também há 5 letras “a”.
```

Três coisas para notar:

- **O modelo pode pedir várias ferramentas de uma vez.** Por isso há um `for` dentro do loop.
- **Cada resultado aponta para o pedido** pelo `tool_call_id`. Sem isso, não daria para saber de qual palavra é cada `5`.
- **`mensagens` é toda a memória do agente.** A lista inteira é reenviada a cada volta, porque o modelo não guarda nada. É também por isso que conversas longas custam mais.

## Da versão mínima à do projeto

O `nucleo/loop.py` faz a mesma coisa. O que ele tem a mais responde a problemas que a versão mínima ignora:

| Problema | O que o projeto faz |
| --- | --- |
| O custo pode crescer sem ninguém ver | `mostrar_painel` a cada chamada e `verificar_orcamento` antes de gastar mais |
| A conversa pode ficar grande demais | `ajustar_contexto` resume a parte antiga |
| O modelo pode pedir algo perigoso ou inválido | `executar` consulta as permissões, e um erro volta ao modelo como texto |
| A internet ou o provedor pode falhar | `explicar_erro` mostra uma linha em vez de um traceback |
| A resposta pode vir cortada | Se `finish_reason` indicar corte, o pedido de ferramenta não é executado |
| Esperar a resposta inteira é ruim | `receber` mostra o texto enquanto ele chega |
| O usuário quer fazer outra pergunta | `mensagens` e `uso` vêm de fora, e a mesma lista continua |

## Por que foi feito assim

**O loop para em `MAX_PASSOS`.** Um modelo confuso pode pedir a mesma ferramenta para sempre, e cada volta é cobrada.

**Um erro de ferramenta não interrompe o loop.** Ele volta como `Erro: ...`, e o modelo pode corrigir o pedido, por exemplo depois de errar o nome de um arquivo.

**Pedido e resultado entram juntos no histórico.** O projeto só acrescenta os dois depois de executar tudo. Se fosse em dois momentos, um Ctrl+C entre eles deixaria um pedido sem resultado. O exercício 3 mostra o que isso causa.

**O fim é detectado por `tool_calls`, não só por `finish_reason`.** Algumas APIs marcam `stop` mesmo quando há um pedido de ferramenta.

## Exercícios

Os exercícios chamam a API de verdade. Cada execução custa bem menos de um centavo de dólar.

### 1. Sem ferramenta

No `loop_minimo.py`, troque `PERGUNTA` por `"Quanto é 17 × 23?"`. Quantas linhas `tool` você espera ver?

<details><summary>O que observar</summary>

O esperado é nenhuma. O modelo decide se precisa da ferramenta, e aqui a única disponível não ajuda. O loop dá uma volta só.
</details>

### 2. Um passo só

No `config.py`, mude `MAX_PASSOS` para `1` e rode:

```bash
uv run --env-file .env agente.py --pasta avaliacao/pasta "Qual é o prazo de entrega em contrato.txt?"
```

O arquivo chega a ser lido? Você recebe a resposta? Depois, volte o valor para `10`.

<details><summary>O que observar</summary>

O arquivo é lido, mas a saída é `Parei no limite de 1 passos.` Ler foi o primeiro passo; responder com base na leitura seria o segundo. Toda ferramenta exige pelo menos mais uma chamada ao modelo.
</details>

### 3. O resultado que sumiu

No `loop_minimo.py`, troque a linha que acrescenta o resultado (`mensagens.append({"role": "tool", ...})`) por `pass`. O modelo faz o pedido, mas nunca recebe a resposta. Rode com cada um destes valores em `MODELO`:

- `deepseek/deepseek-v4.1-flash-1214`
- `qwen/qwen4-35b-a3b`
- `mistralai/mistral-5-flash`

<details><summary>O que observar</summary>

Em 28/12/2026, três tentativas com cada um deram sempre o mesmo:

- **DeepSeek:** resposta vazia, sem nenhum erro.
- **Mistral:** erro 400, e o programa para.
- **Qwen:** respondeu "5 e 5" como se tivesse recebido o resultado.

O terceiro é o mais perigoso. O número estava certo, mas não veio da ferramenta, e nada na resposta avisa disso. Um histórico errado nem sempre causa um erro visível, então cabe ao programa mantê-lo correto.
</details>

### 4. Outra ferramenta

Acrescente ao `loop_minimo.py` uma função `inverter(texto)` e peça ao modelo para inverter uma palavra e contar as letras dela. Você vai precisar de duas mudanças além da função. Quais?

<details><summary>O que observar</summary>

A descrição dela em `FERRAMENTAS`, para o modelo saber que existe, e uma forma de escolher a função por `pedido.function.name`, porque o loop hoje chama sempre `contar_letra`. No projeto, essa escolha é o dicionário `FUNCOES`, em `ferramentas/registro.py`.
</details>

## Para conferir se entendeu

1. Quem executa a ferramenta: o modelo, a API ou o programa?
2. Se o modelo não guarda memória, como ele sabe o que a ferramenta devolveu duas voltas atrás?
3. Por que ler um arquivo custa pelo menos duas chamadas?

<details><summary>Respostas</summary>

1. O programa. O modelo só escreve o pedido.
2. Porque a lista `mensagens` inteira é reenviada em cada chamada.
3. Na primeira, o modelo pede a leitura; na segunda, recebe o conteúdo e responde.
</details>

# 2. Custo

**Marco:** `etapa-03` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `uso.py` e `config.py`. **Hoje:** [`nucleo/uso.py`](../nucleo/uso.py).

## O problema

No [capítulo 1](01-o-loop.md), o loop decide sozinho quantas chamadas fazer. Cada uma reenvia a conversa inteira e é cobrada. Sem medir, você só descobriria o gasto na fatura, e um loop descontrolado gastaria até acabar o crédito.

Precisávamos de duas coisas: **ver** o custo de cada volta e **parar** antes de passar de um limite.

## A ideia

A cobrança é por **token**, um pedaço de texto em geral um pouco menor que uma palavra. A resposta da API já traz a contagem no campo `usage`, e o OpenRouter inclui o preço:

| Campo | O que é |
| --- | --- |
| `prompt_tokens` | Tokens de entrada: tudo o que foi enviado |
| `completion_tokens` | Tokens de saída: o que o modelo escreveu. Custam mais que os de entrada |
| `prompt_tokens_details.cached_tokens` | A parte da entrada que o provedor já conhecia e cobrou mais barato |
| `cost` | O valor da chamada, em dólares. É um campo do OpenRouter |

## Veja funcionando

A mesma pergunta do [capítulo 1](01-o-loop.md), agora com os painéis:

```
┌─ passo 1 · deepseek/deepseek-v4.1-flash-1214 ─────────────────────────┐
│ contexto   380 / 1.048.576 tokens (0,0%)                              │
│ chamada    entrada 380 (cache 0) | saída 53                           │
│ sessão     entrada 380 | saída 53                                     │
│ custo      chamada US$ 0,000053 | sessão US$ 0,000053 de US$ 0,050000 │
└───────────────────────────────────────────────────────────────────────┘
  -> ler_caminho({"caminho": "."})
┌─ passo 2 [...]
│ contexto   483 / 1.048.576 tokens (0,0%)                              │
│ sessão     entrada 863 | saída 98                                     │
  -> ler_caminho({"caminho":"contrato.txt"})
┌─ passo 3 [...]
│ contexto   626 / 1.048.576 tokens (0,1%)                              │
│ sessão     entrada 1.489 | saída 160                                  │
│ custo      chamada US$ 0,000092 | sessão US$ 0,000215 de US$ 0,050000 │
└───────────────────────────────────────────────────────────────────────┘
```

Compare duas linhas no passo 3:

- **`contexto`, 626:** o tamanho da conversa **agora**.
- **`sessão`, 1.489:** a soma do que foi enviado nos três passos, 380 + 483 + 626. É o que explica a cobrança.

O mesmo texto foi enviado, e contado, várias vezes.

## O que escrevemos

O `uso.py` tem um lugar para guardar os números, `Uso`, e três funções, que o loop chama nesta ordem:

```python
registrar_uso(uso, resposta)                # lê `usage` e soma aos totais
mostrar_painel(uso, passo)                  # imprime o quadro
...
if motivo := verificar_orcamento(uso):      # antes de executar a ferramenta e pagar outra chamada
    return motivo
```

`verificar_orcamento` devolve um motivo para parar, ou `None`:

```python
if uso.custo is None:
    return "Parei: o provedor não informou o custo. [...]"
if uso.total_custo >= config.MAX_CUSTO:
    return f"Parei: a sessão atingiu o limite de gasto de US$ {config.MAX_CUSTO}."
```

## Por que foi feito assim

**O limite fica no código, não no prompt.** Pedir ao modelo "gaste pouco" não limita nada. Ele nem sabe quanto custa.

**A resposta final é sempre entregue.** O limite só é conferido quando o modelo quer continuar. Se a chamada que passou do limite já trouxe a resposta, ela foi paga, e escondê-la seria desperdício.

**O limite pode ser ultrapassado por uma chamada.** O custo só é conhecido depois que ela termina. O que não acontece é fazer a próxima.

**Sem saber o custo, o agente para.** Outro provedor pode não informar `cost`. Nesse caso, ou você define os preços no `config.py`, para ele estimar, ou ele não continua. Seguir seria gastar às cegas.

**Mostramos o tamanho da janela, mas ela não é o problema.** A janela é o máximo que o modelo aceita em uma chamada, neste caso cerca de 1 milhão de tokens. O custo aparece muito antes de a janela encher.

## O que mudou depois

O painel e o limite são praticamente os mesmos até hoje. Quando o agente passou a manter uma conversa ([capítulo 5](05-conversa.md)), o limite passou a valer para todas as perguntas da sessão. No [capítulo 15](15-uso-diario.md), surgiu o comando `/gasto`, que mostra o total da chave.

## Exercícios

### 1. Leia o painel

Sem rodar nada, olhe a saída acima. Quantos tokens a lista de arquivos e o pedido dela acrescentaram à conversa? E o contrato, com o pedido dele?

<details><summary>Resposta</summary>

483 − 380 = 103 tokens, e 626 − 483 = 143 tokens. Cada valor junta o pedido do modelo e o resultado da ferramenta.
</details>

### 2. Bata no limite

No `config.py` da `etapa-03`, mude `MAX_CUSTO` para `0.00001` e pergunte pelo prazo em `contrato.txt`. Você recebe a resposta? E se o pedido for `"Responda só com a palavra oi."`, que não usa ferramenta?

<details><summary>O que observar</summary>

Na primeira, o agente para depois da primeira chamada, com `Parei: a sessão atingiu o limite de gasto`. O valor do limite aparece como `1e-05`, que é como o Python escreve 0,00001.

Na segunda, a resposta aparece, mesmo com o limite ultrapassado: ela já estava paga, e não havia mais nada a fazer.
</details>

### 3. Um arquivo maior

Volte o limite para `0.05`. O arquivo `salas.txt` tem 250 linhas, e a pergunta é sobre uma só:

```bash
uv run --env-file ../agentes-do-zero/.env agente.py --pasta ../agentes-do-zero/docs/exemplos/pasta_salas "Onde está a chave da sala 120?"
```

Compare o `contexto` antes e depois da leitura.

<details><summary>O que observar</summary>

Na minha execução, foi de 445 para 5.757 tokens. O último passo custou US$ 0,000503, contra US$ 0,000030 do anterior. A resposta estava em uma linha, mas o agente enviou as 250.
</details>

## Para conferir se entendeu

1. Qual é a diferença entre o contexto e o total de entrada da sessão?
2. Por que o último passo costuma ser o mais caro, mesmo com uma resposta curta?
3. Por que não basta limitar o número de passos?

<details><summary>Respostas</summary>

1. O contexto é o tamanho da última chamada. O total é a soma de todas.
2. Porque ele envia tudo o que se acumulou nos anteriores. O cache pode reduzir esse custo, e o [capítulo 5](05-conversa.md) trata disso.
3. Porque os passos têm custos muito diferentes. Dez passos com arquivos pequenos podem sair mais baratos que dois com um arquivo enorme.
</details>

## Para saber mais

- [Contabilização de uso](https://openrouter.ai/docs/cookbook/administration/usage-accounting), do OpenRouter: os campos de `usage`, um por um.

**Os problemas que ficaram:** ler o arquivo inteiro para achar uma linha é caro, e o [capítulo 4](04-mais-ferramentas.md) trata disso. Antes, havia algo mais urgente: o agente lê qualquer arquivo que o modelo pedir? É o assunto do [capítulo 3](03-primeiros-guardrails.md).

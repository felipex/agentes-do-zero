# 15. Uso diário

**Marco:** `etapa-15` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `transmissao.py`, `conversas.py`, `chave.py` e `agente.py`. **Hoje:** [`nucleo/transmissao.py`](../nucleo/transmissao.py), [`nucleo/conversas.py`](../nucleo/conversas.py), [`nucleo/chave.py`](../nucleo/chave.py) e [`agente.py`](../agente.py).

## O problema

O agente fazia tudo o que queríamos, mas usá-lo todo dia incomodava:

- Você pergunta e olha para uma tela parada até a resposta ficar pronta, inteira.
- Você fecha o programa, e a conversa se perde. A memória do [capítulo 13](13-resumo-e-memoria.md) guarda fatos soltos, não o trabalho em andamento.
- O painel mostra o gasto da sessão. E o do mês?

Nada disso deixa o agente mais inteligente. É o que separa uma demonstração de algo que se usa.

## A ideia

- **Streaming:** pedir a resposta em pedaços e mostrar cada um quando chega.
- **Conversas salvas:** o histórico já é uma lista. Basta gravá-la em um arquivo e lê-la depois.
- **Gasto da chave:** perguntar ao provedor, que já faz essa conta.

## O que chega, pedaço por pedaço

```bash
uv run --env-file .env docs/exemplos/pedacos.py
```

Um pedaço de texto é fácil de entender. O pedido de ferramenta também vem picado:

```
 1.32 s  texto 'O'
 1.32 s  texto ' Sol'
 1.35 s  texto ' em'
 1.35 s  texto 'ite luz bran'

 0.48 s  pedido nome='ler_caminho' argumentos=''
 0.52 s  pedido nome=None argumentos='{"caminho": "'
 0.52 s  pedido nome=None argumentos='relatorio_de_vendas'
 0.53 s  pedido nome=None argumentos='_de_janeiro.txt'
 0.53 s  pedido nome=None argumentos='"'
 0.55 s  pedido nome=None argumentos='}'
```

Nenhum desses pedaços de argumento é um JSON válido. Só dá para executar a ferramenta depois de juntar todos.

Para um texto de três parágrafos, em 5 execuções (28/12/2026):

| | Média |
| --- | --- |
| Primeira palavra na tela | 1,7 s |
| Resposta completa | 3,9 s |

O streaming **não** deixa a resposta mais rápida. Ela termina na mesma hora. O que diminui é a espera sem nada na tela.

## O que escrevemos

### Streaming

`receber` lê os pedaços, mostra o texto e devolve uma resposta comum, montada:

```python
with cliente.chat.completions.create(..., stream=True, stream_options={"include_usage": True}) as pedacos:
    resposta = receber(pedacos, tela)
```

Dali para baixo, o loop é o mesmo de antes. Ele não sabe que a resposta veio picada, e o medidor de custo também não.

### Conversas salvas

Depois de cada pergunta, o histórico vai para um arquivo JSON em `.conversas/`. Para continuar:

```
uv run --env-file .env agente.py --continuar     # a última desta pasta
```

Ou `/conversas` e `/retomar N`, dentro do agente. Em uma execução, eu disse "Meu nome é Rosa" e saí. Na outra, com `--continuar`, perguntei o nome, e ele respondeu "Rosa". Em outra pasta, a lista aparece vazia.

### Gasto da chave

`/gasto` mostra o dia, o mês e o que resta do limite, somando tudo o que usa a mesma chave. A resposta do provedor traz também dados da conta, e só os valores vão para a tela. Não é uma ferramenta: o modelo não pode chamá-la.

## Um detalhe que decide tudo: o Ctrl+C

Com a resposta aparecendo aos poucos, você percebe cedo que não era aquilo e interrompe. O que fica no histórico? A sua pergunta, sem resposta.

Simulei isso: "Escreva um texto de cinco parágrafos sobre a história do café no Brasil", interrompido, e depois "Quanto é 17 × 23?".

| O histórico | Escreveu o texto do café mesmo assim |
| --- | --- |
| Só a pergunta, sem resposta | **6 de 6** |
| Com a mensagem "[resposta interrompida pelo usuário]" | 0 de 6 |

Sem o registro, o modelo vê dois pedidos e atende os dois. Não é teimosia: para ele, o primeiro ainda está esperando. Uma linha no histórico resolve:

```python
mensagens.append({"role": "assistant", "content": "[resposta interrompida pelo usuário]"})
```

É a lição do [capítulo 5](05-conversa.md) outra vez: o modelo só sabe o que está escrito ali.

## Por que foi feito assim

**O prompt de sistema não é salvo.** Ao retomar, ele é montado de novo, porque as regras, as skills e as lembranças podem ter mudado. E um arquivo alterado por alguém não consegue trazer um prompt de sistema próprio.

**Só aparecem as conversas da mesma pasta.** O histórico cita arquivos de lá, e misturar pastas confundiria o modelo e exporia conteúdo de uma na outra.

**O arquivo só pode ser lido por você.** Ele contém o que o agente leu. Também fica fora do git.

**A gravação é feita ao lado, e depois trocada.** Se o computador desligar no meio, a versão anterior continua inteira.

**O limite de gasto recomeça a cada execução.** O agente mostra quanto a conversa já custou, mas não soma ao novo limite. Lembre que o histórico inteiro é reenviado: continuar uma conversa longa custa mais que começar outra.

**Uma resposta sem o motivo do fim é tratada como cortada.** Se a conexão cair no meio de um pedido de ferramenta, ele pode estar incompleto, e não é executado.

**O custo só chega no último pedaço.** Por isso, o de uma resposta interrompida não entra na conta, embora o provedor possa cobrar. É uma falha conhecida do medidor, e o `/gasto` mostra o valor real.

## O que mudou depois

O código foi agrupado em pastas (`nucleo/`, `ferramentas/`, `seguranca/` e `extensoes/`), e o loop foi separado da conversa: ele está em [`nucleo/loop.py`](../nucleo/loop.py). O funcionamento é o mesmo.

## Exercícios

Cada execução custa bem menos de um centavo de dólar.

### 1. Mais ou menos pedaços?

Rode `docs/exemplos/pedacos.py` três vezes. Os textos são cortados nos mesmos lugares? O que há no último pedaço que não há nos outros?

<details><summary>O que observar</summary>

Os cortes mudam de uma vez para outra, no meio de palavras, e não querem dizer nada. O código não pode depender deles. No último vêm o motivo do fim e o uso de tokens, de onde sai o custo.

Pode aparecer texto antes do pedido de ferramenta. Aconteceu comigo em 1 de 5 vezes, e por isso `juntar` trata cada campo separadamente.
</details>

### 2. Interrompa de verdade

Na `etapa-15`, abra uma conversa, peça um texto longo e aperte Ctrl+C no meio. Depois pergunte `Quanto é 17 × 23?`.

Então apague, em `agente.py`, o `if` que acrescenta "[resposta interrompida pelo usuário]" e repita, em uma conversa nova.

<details><summary>O que observar</summary>

Com aquelas linhas, recebi só a conta em 4 de 4 vezes, às vezes com a oferta de escrever o texto depois. Sem elas, em 4 de 4 o texto inteiro do café veio antes. Desfaça com `git restore agente.py`.
</details>

### 3. Leia uma conversa salva

Converse um pouco, peça para ler um arquivo, saia e abra o JSON mais recente em `.conversas/`. Encontre a sua pergunta, o pedido de ferramenta, o resultado e a resposta. O que **não** está lá?

<details><summary>O que observar</summary>

Falta o prompt de sistema. O conteúdo do arquivo que o agente leu está inteiro, e é por isso que essa pasta merece o mesmo cuidado que os seus arquivos.

Repare no formato: é a mesma lista do [capítulo 1](01-o-loop.md).
</details>

## Para conferir se entendeu

1. O streaming deixa a resposta mais rápida?
2. Por que não executar a ferramenta assim que o nome dela chega?
3. Por que refazer o prompt de sistema ao retomar uma conversa?
4. Qual é a diferença entre conversa salva, resumo e memória?

<details><summary>Respostas</summary>

1. Não. Ela termina na mesma hora, mas começa a aparecer antes.
2. Porque os argumentos ainda estão chegando, e uma parte deles não é um JSON válido.
3. Porque o que o compõe pode ter mudado, e para não aceitar um prompt vindo de um arquivo.
4. A conversa salva é o histórico, palavra por palavra. O resumo é uma versão curta de parte dele. A memória são fatos escolhidos, que valem para qualquer conversa.
</details>

## O caminho até aqui

O agente começou com um loop e uma ferramenta. O loop de hoje ainda faz a mesma coisa: chama o modelo, executa o que ele pede, devolve o resultado e repete. Tudo o que veio nos outros capítulos ficou em volta dele.

Quatro ideias apareceram várias vezes:

- **O modelo só sabe o que está no histórico.** Quase todo comportamento estranho se explica lendo o que foi enviado.
- **Texto influencia, código garante.** Prompt, regras e descrições funcionam quase sempre. Para o "sempre", é preciso código.
- **Tudo que entra no prompt custa**, em toda chamada: ferramentas, skills, lembranças.
- **Meça antes de afirmar.** Várias previsões deste guia estavam erradas, e só apareceram porque foram testadas mais de uma vez.

Para continuar, escolha algo que incomoda **você** no agente e percorra o mesmo caminho: qual é o problema, qual é a menor mudança que resolve, e como saber se resolveu. O [capítulo 16](16-skills-com-scripts.md) faz isso com as skills, que ganharam programas próprios.

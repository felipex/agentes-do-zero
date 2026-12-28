# 5. Conversa

**Marco:** `etapa-05` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `agente.py` e `contexto.py`. **Hoje:** [`agente.py`](../agente.py), [`nucleo/loop.py`](../nucleo/loop.py) e [`nucleo/contexto.py`](../nucleo/contexto.py).

## O problema

Até a etapa 4, cada pergunta era uma execução nova do programa. Fiz duas perguntas ao agente dessa etapa, 3 vezes cada (28/12/2026):

- **"E a da sala 121?"**, logo depois de perguntar pela chave da sala 120. O agente não tinha como saber que "a" era a chave. Leu o arquivo inteiro de novo e devolveu tudo o que havia sobre a sala.
- **"Qual é o meu nome?"**, sem ter como saber. Ele procurou o meu nome **dentro dos arquivos**, com buscas por "nome" e "usuário", e no fim disse que não encontrou.

O modelo não lembra de nada entre as chamadas. Se queremos uma conversa, quem precisa lembrar é o programa.

## A ideia

Já temos o que é preciso. No [capítulo 1](01-o-loop.md), a lista `mensagens` era a memória do agente **dentro** de uma pergunta. Basta não jogá-la fora quando a pergunta termina.

A conversa é a mesma lista, que continua crescendo.

## O que escrevemos

### A lista sobrevive à pergunta

`agente` passou a receber a lista e o medidor, em vez de criá-los:

```python
def agente(pergunta: str, mensagens: list | None = None, uso: Uso | None = None) -> str:
```

E a nova função `conversar` passa sempre os mesmos. Sem os detalhes:

```python
mensagens, uso = [], Uso()
while True:
    pergunta = input("\nvocê> ").strip()
    if pergunta == "/limpar":
        mensagens.clear()
    else:
        print(agente(pergunta, mensagens, uso))
```

Não há outro mecanismo. "Lembrar" é reenviar, e "esquecer" é esvaziar a lista.

### Veja funcionando

Na `etapa-05`, sem pergunta no comando, o agente abre a conversa:

```bash
uv run --env-file ../agentes-do-zero/.env agente.py --pasta ../agentes-do-zero/docs/exemplos/pasta_salas
```

Uma das minhas execuções:

| Pergunta | Ferramentas | Contexto | Soma da entrada |
| --- | --- | --- | --- |
| Meu nome é Rosa. Onde está a chave da sala 120? | listar, ler | 5.868 | 6.918 |
| E a da sala 121? | nenhuma | 5.915 | 12.833 |
| Qual é o meu nome? | nenhuma | 5.958 | 18.791 |

As duas últimas foram respondidas só com o histórico. Mas repare na última coluna: a lista de salas, lida uma vez, foi paga de novo em cada pergunta.

### Um limite para o histórico

O `contexto.py`, novo nesta etapa, tem 15 linhas. Quando a conversa passa de `MAX_CONTEXTO` (50 mil tokens), ele troca os resultados antigos das ferramentas por um aviso:

```
[resultado antigo removido para economizar contexto; chame a ferramenta de novo se precisar]
```

As perguntas e as respostas ficam. O que sai é o mais pesado e o mais fácil de recuperar, porque o arquivo continua na pasta.

Testei com um limite de 5 mil tokens, 3 vezes. Depois do corte, o contexto caiu de quase 6 mil para menos de 900 tokens, e aconteceu isto:

| Pergunta | Resultado |
| --- | --- |
| Qual é o meu nome? | Lembrou, 3 de 3 |
| Sem ler o arquivo de novo: onde está a chave da sala 121? | Disse que não tinha mais o conteúdo, 3 de 3 |
| Quantos lugares tem a sala 33? | Buscou no arquivo e acertou, 3 de 3 |

O aviso trabalha por nós: diz ao modelo que algo saiu e como conseguir de volta.

## O cache

Reenviar tudo parece um desperdício enorme, e seria, sem o **cache**. Os provedores guardam o trabalho já feito sobre o **começo** da entrada. Se a próxima chamada começar exatamente igual, essa parte sai bem mais barata.

Ele vale até o primeiro caractere diferente. O exemplo de apoio [`historico.py`](exemplos/historico.py) faz cinco perguntas sobre a lista de salas e pode incluir a hora atual em dois lugares. Rodei cada versão 3 vezes:

| Onde está a hora | Chamadas com cache | Custo das 5 perguntas |
| --- | --- | --- |
| Não vai | 15 de 15 | US$ 0,00015 a 0,00020 |
| No fim, junto da pergunta | 13 de 15 | US$ 0,00017 a 0,00087 |
| Na primeira linha | **0 de 15** | US$ 0,00218 a 0,00281 |

Uma linha no lugar errado deixou a conversa mais de dez vezes mais cara, e nada na resposta indica isso.

**O cache não é garantido.** O OpenRouter distribui os pedidos entre várias empresas que oferecem o mesmo modelo, cada uma com seu preço e seu cache. Por isso, seus números serão diferentes dos meus.

## Por que foi feito assim

**O histórico só cresce pelo fim.** Assim, o começo continua igual, e o cache funciona. A remoção de resultados quebra isso, e é um motivo para só acontecer acima do limite.

**O limite é muito menor que a janela.** O modelo aceita cerca de 1 milhão de tokens, mas esperar chegar lá significaria pagar por eles em cada chamada.

**O resultado é trocado, nunca apagado.** Todo pedido de ferramenta precisa do seu resultado no histórico. O exercício 3 do [capítulo 1](01-o-loop.md) mostrou o que acontece sem ele.

**Pedido e resultado entram juntos.** Antes, o pedido entrava na lista e só depois a ferramenta rodava. Em uma conversa, um Ctrl+C entre os dois deixaria um pedido sem resultado, e estragaria todas as perguntas seguintes.

**`/limpar` não zera o gasto.** O limite de custo vale para a sessão inteira. O dinheiro já foi gasto, mesmo que a conversa tenha sido esquecida.

## O que mudou depois

A remoção só era feita entre perguntas, então uma pergunta que lesse muitos arquivos ainda podia crescer demais. Hoje o tamanho é conferido antes de cada chamada, e a parte antiga vira um **resumo** escrito pelo modelo; a remoção ficou como plano B ([capítulo 13](13-resumo-e-memoria.md)). As conversas também passaram a ser salvas ([capítulo 15](15-uso-diario.md)).

## Exercícios

Os exercícios chamam a API. Todos juntos custam cerca de um centavo de dólar.

### 1. O que ele lembra

Na `etapa-05`, abra a conversa e envie, nesta ordem:

1. `Meu nome é Rosa. Onde está a chave da sala 120?`
2. `E a da sala 121?`
3. `Qual é o meu nome?`
4. `/limpar`
5. `Qual é o meu nome?`

Antes de cada uma, preveja se ele vai usar uma ferramenta. No painel, acompanhe `contexto` e `sessão`.

<details><summary>O que observar</summary>

Na 2, ele costuma responder sem ferramenta, se tiver lido o arquivo inteiro na 1. Em uma das minhas 3 execuções, ele só tinha buscado a sala 120, e precisou buscar de novo.

Na 5, ele volta a procurar o seu nome nos arquivos. O `contexto` recomeça pequeno, e a `sessão` continua somando.
</details>

### 2. Mude o começo

Na pasta do projeto atual, rode o exemplo com `HORA = ""`, `"comeco"` e `"fim"`:

```bash
uv run --env-file .env docs/exemplos/historico.py
```

Em um agente de verdade, que outras informações mudam a toda hora e deveriam ficar no fim?

<details><summary>O que observar</summary>

A coluna `cache` fica em zero em todas as linhas só com `"comeco"`. Se aparecer um zero isolado nas outras, veja se foi a primeira pergunta ou se o provedor mudou.

Outros exemplos: a lista de arquivos da pasta, a situação do git e o saldo restante.
</details>

### 3. Force o esquecimento

No `config.py` da `etapa-05`, mude `MAX_CONTEXTO` para `5_000`. Abra a conversa e envie:

1. `Meu nome é Rosa. Leia salas.txt inteiro e diga quantos lugares tem a sala 10.`
2. `Qual é o meu nome?`
3. `Sem ler o arquivo de novo: onde está a chave da sala 121?`
4. `Quantos lugares tem a sala 33?`

Depois, tire o aviso: em `contexto.py`, troque o texto de `REMOVIDO` por `"..."` e compare a resposta da pergunta 3.

<details><summary>O que observar</summary>

Com o aviso, é a tabela do capítulo.

Sem ele, rodei 6 vezes. O modelo continuou sem inventar a sala 121, mas o histórico agora dizia que a leitura do arquivo tinha devolvido só "...". Em 4 das 6 conversas, ele pôs em dúvida a própria resposta sobre a sala 10, que estava **certa**. Em uma delas: "minha resposta anterior sobre a sala 10 foi um palpite". Com o aviso, isso não aconteceu em nenhuma das 3. São poucas conversas para ter certeza, mas a pista combina com o que o modelo lê.

Para o modelo, o histórico é o que aconteceu. Se o programa o altera, precisa dizer que alterou.
</details>

## Para conferir se entendeu

1. Onde fica guardada a memória da conversa?
2. Uma pergunta de cinco palavras no fim de uma conversa longa custa quase o mesmo que uma de cem. Por quê?
3. Você pôs a data de hoje na primeira linha do prompt de sistema. Isso atrapalha o cache? E a hora com segundos?
4. Por que remover os resultados das ferramentas, e não as perguntas do usuário?

<details><summary>Respostas</summary>

1. Na lista `mensagens`, dentro do programa. O modelo recebe a lista inteira a cada chamada.
2. Porque o que pesa é a conversa inteira, reenviada nas duas.
3. A data muda uma vez por dia, então quase não atrapalha. A hora com segundos muda em toda chamada e impede o cache.
4. Porque são os maiores e podem ser obtidos de novo com a ferramenta. O que o usuário disse não está em outro lugar.
</details>

## Para saber mais

- [Prompt caching](https://openrouter.ai/docs/guides/best-practices/prompt-caching), do OpenRouter: como o cache funciona em cada provedor, e como o OpenRouter tenta manter a conversa na mesma empresa para aproveitá-lo.

**O problema que ficou:** o agente conversa e consulta, mas não faz nada. Se você pedir "corrija esse arquivo", ele só pode explicar como. É o assunto do [capítulo 6](06-criar-e-editar.md).

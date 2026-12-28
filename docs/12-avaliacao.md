# 12. Avaliação

**Marco:** `etapa-12` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `avaliar.py` e `avaliacao/casos.py`. **Hoje:** [`avaliar.py`](../avaliar.py) e [`avaliacao/casos.py`](../avaliacao/casos.py).

## O problema

No [capítulo 11](11-servidor-mcp.md), testei a skill `estrutura-de-orgao` com 4 execuções de cada lado e concluí: ela dobra o custo e não ajuda. Fiz isso à mão, lendo as respostas uma por uma.

Isso não se sustenta. Cada mudança no prompt, em uma ferramenta ou no modelo pode melhorar uma coisa e estragar outra. Quem vai refazer todas as perguntas antigas?

Os testes automáticos não resolvem. Eles usam um modelo de mentira e conferem o **nosso código**: se o arquivo oculto é bloqueado, se a confirmação aparece. Não dizem se o agente **responde bem**.

## A ideia

Uma lista de perguntas de resposta conhecida, e um programa que:

1. faz cada pergunta ao agente de verdade;
2. confere a resposta com código;
3. repete, porque o resultado varia;
4. conta acertos, chamadas, tempo e custo.

| | Testes | Avaliação |
| --- | --- | --- |
| O que confere | O nosso código | O agente inteiro, com o modelo |
| Resultado | Passa ou não passa | Uma proporção, como 35 de 36 |
| Custo | Nada | Créditos da API |
| Quando rodar | A cada mudança | Antes de decidir algo |

## O que escrevemos

Um caso é uma pergunta e uma função que devolve o que está errado, ou `None`:

```python
"ibge": Caso("Quantos municípios tem o Ceará, segundo o IBGE?", conferir_ceara),

def conferir_ceara(r: Resultado) -> str | None:
    consultou = r.usou("listar_municipios") or r.usou("salvar_municipios_csv")
    return contem(str(len(MUNICIPIOS["CE"])))(r) if consultou else "não consultou o IBGE"
```

Ela não olha só o texto. O `Resultado` traz também as ferramentas usadas e os arquivos da pasta, antes e depois. Um agente que responde certo de memória, sem consultar, só teve sorte.

E há uma conferência para todos os casos:

```python
if erro is None and not caso.altera and r.depois != r.antes:
    return "mudou a pasta sem o usuário pedir"
```

Cada pergunta roda em uma cópia temporária da pasta. As respostas do IBGE e do SIORG são gravadas, para que uma mudança nos dados não pareça uma mudança no agente.

## Veja funcionando

Refiz a comparação da skill, agora com o programa: duas perguntas sobre o SIORG, 8 vezes cada, só no modelo do projeto (28/12/2026).

| | Acertos | Chamadas | Custo por pergunta |
| --- | --- | --- | --- |
| Com a skill | 16/16 | 2,0 | US$ 0,00121 |
| Sem a skill | 16/16 | 1,1 | US$ 0,00112 |

As minhas duas conclusões precisaram de correção:

- **"Dobra o custo" estava errado.** A diferença caiu para 8%. Com a skill há uma chamada a mais, então algum custo extra é esperado, mas o tamanho dele ainda é incerto.
- **"Não ajuda" era forte demais.** Sem a skill, o agente já acertou todas, até na pergunta mais difícil, a de contar todos os níveis. Quando não há o que melhorar, a comparação não mostra se ela ajudaria em algo mais difícil.

No custo, o que me enganou foi a amostra pequena. O custo da mesma pergunta varia de uma execução para outra, e 4 de cada lado não bastaram para ver isso.

## Três lições

### 1. Três acertos em três dizem pouco

Imagine um agente que acerta 80% das vezes. A chance de ele acertar todas:

| Rodadas | Chance de parecer perfeito |
| --- | --- |
| 3 | 51% |
| 8 | 17% |

Foi o que vi com `terminacao`, que pede os municípios do Ceará terminados em "u". Na primeira avaliação, este modelo acertou 1 de 3. Hoje, 3 de 8. Nenhum dos dois números é "o" resultado. Os dois dizem a mesma coisa: não dá para confiar nele para isso.

Pelo mesmo motivo, 22 de 24 contra 21 de 24 é empate.

### 2. Leia as respostas, não só o placar

Na primeira avaliação completa, o único erro deste modelo foi na pergunta do Ceará: "não consultou o IBGE". Mas a resposta era esta:

> O Ceará tem **184 municípios**, segundo o IBGE. Criei os arquivos `municipios.csv` (lista completa) e `relatorio.md` [...]

Havia dois erros ali. O da conferência: ele **tinha** consultado, por outra ferramenta, que ela não conhecia. Corrigimos, e é por isso que `conferir_ceara` aceita duas.

O do agente era mais interessante: uma pergunta simples, e ele criou dois arquivos que ninguém pediu. Carregou a skill `relatorio-municipios` e seguiu até o fim. Com o motivo errado no placar, isso quase passou despercebido.

Repeti a pergunta 5 vezes no agente de hoje, e aconteceu em 1. No uso normal, a confirmação apareceria antes de criar cada arquivo. Na avaliação, ela é aceita sozinha, e só por isso vemos até onde ele iria.

### 3. Uma falha da API não é um erro do agente

Se o provedor recusa o pedido por excesso de uso, isso não diz nada sobre a resposta. Essas ficam em uma coluna separada.

## Por que foi feito assim

**As conferências são código, não outro modelo.** Dá para pedir a um modelo que julgue as respostas, e às vezes é o único jeito, como para avaliar a qualidade de um texto. Mas ele também erra, custa e muda de opinião. Escolhemos perguntas de resposta exata para não precisar dele.

**As conferências têm testes.** Cada uma é testada com uma resposta certa e uma errada. Uma conferência quebrada é pior que nenhuma, porque dá confiança.

**Há um limite de gasto, conferido antes.** Uma pergunta só começa se o custo máximo dela couber no que resta.

**Cada pergunta roda em um processo próprio.** A pasta e a configuração são globais no nosso código, e duas perguntas ao mesmo tempo se misturariam.

**As respostas completas são gravadas.** Sem isso, a lição 2 não teria acontecido.

## O que mudou depois

- As 12 perguntas eram fáceis: os três modelos comparados acertaram 107 de 108. Serviam para notar uma piora, não para escolher. Acrescentamos oito difíceis, com gabarito calculado dos próprios dados.
- "Certo, mas com texto além do pedido" virou um erro separado. Errar a conta e não seguir o formato são problemas diferentes.

## Exercícios

O exercício 1 não usa a API. Os outros custam menos de um centavo de dólar, com o limite indicado.

### 1. Engane a conferência

Na pasta do projeto atual:

```bash
uv run docs/exemplos/conferencia.py
```

O programa aplica uma conferência a seis respostas e mostra onde ela discorda de uma pessoa. Melhore a função `conferir` até não haver enganos. Depois, invente uma resposta que a engane de novo.

<details><summary>O que observar</summary>

São 2 enganos: ela aceita "não é 5.545,30: é 9,00" e "155.453,00", porque só procura os algarismos em sequência.

Exigir que o número esteja sozinho resolve o segundo. Para o primeiro, aceitar só o último número da frase parece bom, mas recusa "5.545,30, sendo 2.500,00 de janeiro e 3.045,30 de fevereiro", que está certa.

Sempre dá para inventar mais uma. O caminho mais simples costuma ser mudar a **pergunta**: com "Responda só com o valor", a conferência pode exigir exatamente um número. É o que fazem as perguntas difíceis.
</details>

### 2. Quanto o resultado varia?

Na pasta do projeto atual, rode duas vezes, com o modelo de `config.py`:

```bash
uv run --env-file .env avaliar.py --modelos deepseek/deepseek-v4.1-flash-1214 --casos terminacao --rodadas 5 --limite 0.03
```

Os dois placares são iguais? Se você tivesse mudado o prompt entre um e outro, o que teria concluído?

<details><summary>O que observar</summary>

Em 8 rodadas, tive 3 acertos. Nos erros, faltaram de 1 a 3 nomes dos 14, e nunca sobrou nenhum. A lista parece boa, e só a conferência mostra que está incompleta.

Se os seus dois placares foram diferentes sem você mudar nada, essa é a diferença que o acaso produz. Uma melhoria só convence se for maior que ela.
</details>

### 3. Meça uma mudança sua

Escolha algo que você mudaria no agente: uma frase no prompt de sistema, a descrição de uma ferramenta. **Antes de rodar**, escreva o que espera que aconteça e quais perguntas mostrariam isso. Rode só essas, antes e depois, com 5 rodadas e `--limite 0.03`.

<details><summary>Um exemplo</summary>

Troquei o prompt de sistema inteiro por "Você é um assistente." e esperava uma piora clara em `conta` e `ibge`. Em 5 rodadas de cada, foram 9 de 10 com o prompt completo e 9 de 10 com o curto. Até o erro foi o mesmo, criar arquivos sem ninguém pedir.

Isso não prova que o prompt é inútil. Mostra que **essas duas perguntas** não medem o que ele faz. Uma avaliação só enxerga o que você perguntou.
</details>

## Para conferir se entendeu

1. Todos os testes passam. O agente pode estar respondendo mal?
2. Por que gravar as respostas do IBGE em vez de consultar na hora?
3. Um colega mudou o prompt e foi de 2/3 para 3/3. O que você diria?
4. Uma pergunta que todos os modelos sempre acertam serve para quê?

<details><summary>Respostas</summary>

1. Pode. Os testes conferem o código, com um modelo de mentira.
2. Para comparar só o agente. Se os dados mudassem ou o IBGE caísse no meio, o placar mudaria por outro motivo.
3. Que pode ser acaso. Vale repetir com mais rodadas, e com outras perguntas, para ver se nada piorou.
4. Para avisar de uma piora. Não serve para escolher entre modelos.
</details>

## Para saber mais

- [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640) (2024), de Evan Miller: como calcular a margem de erro de uma avaliação e comparar dois modelos.
- [Uma nota sobre eventos que ainda não aconteceram](https://doi.org/10.1136/bmj.311.7005.619) (1995), do *British Medical Journal*: a "regra de três" da estatística. Se algo não aconteceu em *n* tentativas, a taxa real ainda pode chegar a cerca de 3/*n*. Com poucas tentativas, como as deste guia, a conta é só aproximada.

**O problema que ficou:** cada pergunta da avaliação começa do zero. No uso real, a conversa cresce até não caber mais, e, quando você fecha o programa, o agente esquece tudo. É o assunto do [capítulo 13](13-resumo-e-memoria.md).

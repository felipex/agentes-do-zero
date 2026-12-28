# 16. Skills com scripts

**Marco:** `etapa-16` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos:** [`extensoes/skills.py`](../extensoes/skills.py), [`ferramentas/comandos.py`](../ferramentas/comandos.py) e [`skills/conferir-planilha/`](../skills/conferir-planilha/SKILL.md).

## O problema

As skills do [capítulo 9](09-rules-e-skills.md) são só texto: ensinam o modelo a usar ferramentas que ele já tem. Mas há trabalhos em que saber os passos não basta. Conferir uma planilha de 1.500 linhas é um deles: nenhuma instrução faz caber na leitura o que não cabe.

## A ideia

Uma skill pode ser uma pasta com mais do que o `SKILL.md`:

```
skills/conferir-planilha/
  SKILL.md                os passos
  scripts/conferir.py     o que tem resposta certa
  referencias/regras.md   regras longas, lidas só se houver problemas
  modelos/relatorio.md    o formato da resposta
```

A divisão do trabalho é a mesma em qualquer skill assim. O **script** faz o que tem uma resposta certa: percorrer linhas, comparar, contar. O **modelo** faz o que pede julgamento: explicar, dizer o que é grave, sugerir por onde começar.

## O que escrevemos

Duas ferramentas novas.

`ler_arquivo_da_skill` lê o que está em `referencias/` e `modelos/`. O código do script não é oferecido: para usá-lo, o modelo não precisa ler.

`executar_script` recebe o nome da skill, o do script e um arquivo da pasta. Nada mais. Os nomes são comparados com o que existe e nunca viram caminho, e o arquivo passa por `resolver`, como sempre.

O script usa só a biblioteca padrão, recebe um arquivo e imprime texto. Você pode rodá-lo sem o agente:

```bash
python3 skills/conferir-planilha/scripts/conferir.py docs/exemplos/pasta_planilha/pedidos.csv
```

```
pedidos.csv: 151 linhas de dados, 12 problema(s)
...
linha | identificador | coluna | problema | valor
13 | '3012' | data | data inválida | '2026-02-30'
29 | '3028' | valor | campo vazio | ''
40 | '3039' | valor | valor negativo | '-215.40'
```

## O script roda fora dos bloqueios

> **Atenção.** `resolver` limita as ferramentas do agente. O script **não** é uma delas: é um programa, e o que ele abre não passa por lá. Ele pode ler o seu `.env`, outras pastas, a internet, tudo o que você pode.

Veja acontecer, com um segredo de mentira e sem usar a API:

```bash
uv run docs/exemplos/fora_dos_bloqueios.py
```

O agente não consegue ler `../segredo.txt`. O script, que recebeu só `notas.txt`, consegue, e o que ele imprime vai para o modelo.

É o mesmo risco de um servidor MCP local ([capítulo 10](10-cliente-mcp.md)). Compare o que nos protege e o que não protege:

| Proteção | O que garante | O que **não** garante |
| --- | --- | --- |
| Só rodam scripts de `skills/` | O modelo não inventa um programa | Que o script seja bom |
| Os nomes vêm de uma lista | O modelo não escolhe outro caminho | |
| Confirmação, com este aviso na tela | Nada roda sem você saber | Que você tenha lido o código |
| Ambiente sem chaves | O script não recebe a `LLM_API_KEY` | Que ele não abra o `.env` por conta própria |
| Tempo limite e log | Ele não trava o agente, e fica registrado | Que ele não faça nada ruim nesse tempo |

Nenhuma linha dessa tabela torna seguro um script ruim. Por isso, a regra é simples: **leia o script inteiro antes de colocar uma skill de outra pessoa no projeto**. Se não entender, não coloque. Para impedir de verdade, seria preciso isolar o programa em um contêiner, o que ficou para outro projeto.

## Vale a pena?

Plantei erros em três planilhas (datas que não existem, campos vazios, números repetidos, letras no lugar de algarismos) e pedi ao agente para conferi-las (28/12/2026):

| Planilha | Sem a skill | Com a skill e o script |
| --- | --- | --- |
| 151 linhas | achou tudo, 8 de 8 | achou tudo, 8 de 8 |
| 481 linhas | achou tudo, 6 de 6 | achou tudo, 6 de 6 |
| 1.501 linhas | **0 de 6** | achou tudo, 6 de 6 |

Eu esperava que o modelo sozinho falhasse já na primeira. Errei: enquanto a planilha cabe em uma leitura, ele achou tudo em todas as vezes, e o script não fez falta.

Não estenda isso a qualquer lista. No [capítulo 12](12-avaliacao.md), este mesmo modelo acertou só 3 de 8 vezes ao separar, entre 184 municípios, os terminados em "u". A minha hipótese, que não testei: um campo vazio ou uma data que não existe chama a atenção no texto, e a última letra de cada nome, não.

A virada é o limite de 20 mil caracteres por arquivo. Repare que o limite é **nosso**. Aumentá-lo empurraria a virada para a frente, e cada leitura custaria mais. O script não tem esse problema: a planilha nunca entra no contexto, só os problemas.

| 1.501 linhas | Sem a skill | Com a skill |
| --- | --- | --- |
| Custo médio | US$ 0,0042 | US$ 0,0006 |

### O erro mais perigoso

Das seis tentativas sem a skill na planilha grande, quatro pararam no limite de 10 passos, e uma eu interrompi por demora. Essas falhas são visíveis. A sexta foi pior. Ela terminou, com uma tabela bem-feita, e dizia:

> Encontrei 6 linhas com problema em `pedidos.csv` (999 pedidos, de 3001 a 3999; numeração contínua, sem duplicatas)

A planilha tem 1.501 linhas, 14 problemas e um número repetido. O modelo leu uma parte, procurou o resto com `buscar_texto` e concluiu sobre o todo. Nada na resposta final avisa disso.

### E a skill sem o script?

Testei também a skill só com texto, mandando ler com atenção, na planilha de 151 linhas. Achou tudo, 8 de 8, custando o dobro da versão com script. Instruções não faltavam ao modelo.

## Por que foi feito assim

**O `SKILL.md` manda parar se o script for recusado.** Sem isso, o modelo poderia conferir de cabeça e entregar um resultado com a mesma aparência. Respondi `n` em 4 execuções, e nas 4 ele explicou que não tinha conferido nada.

**As regras ficam em outro arquivo.** Elas só entram no contexto se houver problemas para explicar.

**O script separa erro de suspeita.** "2026-02-30" é um erro. Um valor negativo pode ser um estorno. O código aponta os dois, e `regras.md` diz ao modelo como falar de cada um.

**O script não corrige nada.** Só lê. Uma correção errada em 1.500 linhas seria difícil de perceber.

**`python -I`.** Por padrão, `import csv` procura primeiro na pasta do script. Um `csv.py` escondido ali rodaria no lugar do verdadeiro, e quem lesse só o `conferir.py` não veria nada estranho. Com `-I`, essa pasta é ignorada.

**O script não roda se a pasta do agente for a dos scripts.** O agente pode editar arquivos na pasta dele, e assim poderia mudar o programa antes de rodá-lo.

**O modelo de relatório também precisou de teste.** A primeira versão começava com `**ARQUIVO**: N linhas`, e em 5 de 8 respostas o modelo copiou a palavra "ARQUIVO". Com `(nome do arquivo)`, foram 0 de 12.

**O preço de existir.** As duas ferramentas e a descrição da skill somam 274 tokens em toda chamada, mesmo em um "oi".

## O que mudou depois

`executar_script` também aceita um código, só de algarismos, no lugar do arquivo. O motivo está no [capítulo 17](17-tres-modos.md).

## Exercícios

Os exercícios 1 e 2 não usam a API. O 3 custa bem menos de um centavo de dólar.

### 1. Leia antes de confiar

Rode `docs/exemplos/fora_dos_bloqueios.py` e leia o texto de `SCRIPT`. Depois, abra `skills/conferir-planilha/scripts/conferir.py` como se outra pessoa o tivesse mandado. O que você procuraria para decidir se confia?

<details><summary>O que observar</summary>

Tudo o que sai do arquivo recebido: `open`, `read_text` ou `read_bytes` em outro caminho, `subprocess`, `os.environ`, `urllib`, `socket`, `eval`, `exec` e qualquer escrita. No `conferir.py`, só há uma leitura, a de `sys.argv[1]`.

Uma busca ajuda, mas não basta: um script malicioso pode esconder o que faz. Se o código for difícil de ler de propósito, essa já é a resposta.
</details>

### 2. Uma regra nova

Faça o script apontar datas no futuro. Que outro arquivo da skill precisa mudar, e o que acontece se você esquecer?

<details><summary>Uma solução</summary>

Em `conferir_coluna`, troque o trecho das datas por:

```python
if sum(parece_data(valor) for _, valor in cheios) >= MAIORIA * len(cheios):
    problemas += [(linha, "data inválida", valor) for linha, valor in cheios if ler_data(valor) is None]
    problemas += [(linha, "data no futuro", valor) for linha, valor in cheios
                  if (data := ler_data(valor)) and data > datetime.now()]
    return "data", problemas
```

E, em `referencias/regras.md`, acrescente a linha com a gravidade e a sugestão. Sem ela, o script aponta o problema, mas o modelo decide sozinho se é grave, e cada resposta pode dizer uma coisa.
</details>

### 3. Com e sem

```bash
uv run --env-file .env agente.py --pasta docs/exemplos/pasta_planilha "Confira pedidos_grande.csv e cite o número do pedido de cada linha com problema."
```

Autorize o script. Depois, tire a pasta `skills/conferir-planilha` do lugar e repita. Compare as respostas e o custo.

<details><summary>O que observar</summary>

Com a skill, são 14 problemas em 1.501 linhas. Sem ela, veja **como** falha: para no limite de passos ou entrega uma resposta segura e errada? Na segunda hipótese, o que na tela permitiria desconfiar? Devolva a pasta ao lugar no fim.
</details>

## Para conferir se entendeu

1. O arquivo passado ao script foi validado por `resolver`. Por que isso não limita o script?
2. O que deixar com o script e o que deixar com o modelo?
3. Quando uma skill só de texto é suficiente?
4. Um colega manda uma skill ótima, com um script de 800 linhas. O que fazer?

<details><summary>Respostas</summary>

1. Porque a validação é do **argumento**. O programa, depois de iniciado, abre o que quiser.
2. Com o script, o que tem uma resposta certa. Com o modelo, o que pede julgamento e explicação.
3. Quando o modelo já tem as ferramentas e consegue fazer o trabalho. Nas planilhas pequenas que testamos, nem o texto fez falta.
4. Ler as 800 linhas ou não usar. A confirmação na tela não substitui a leitura.
</details>

## Para saber mais

- [Scripts em skills](https://agentskills.io/skill-creation/using-scripts): as recomendações do formato para escrever e citar scripts.
- [Opções de linha de comando do Python](https://docs.python.org/3/using/cmdline.html): o que o `-I` isola, além da pasta do script.

**O problema que ficou:** uma skill agora também traz código, como uma ferramenta e um servidor MCP. Se os três conseguem fazer a mesma coisa, como escolher? É o assunto do [capítulo 17](17-tres-modos.md).

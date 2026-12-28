# 6. Criar e editar

**Marco:** `etapa-06` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `ferramentas.py` e `permissoes.py`. **Hoje:** [`ferramentas/escrita.py`](../ferramentas/escrita.py) e [`seguranca/permissoes.py`](../seguranca/permissoes.py).

## O problema

Pedi ao agente da etapa 5: "Troque a palavra rascunho por final em status.txt". Nas 3 vezes, ele achou a linha certa, explicou a troca e disse que não tinha como fazê-la. Uma vez, sugeriu um comando para eu rodar.

Faltava só uma ferramenta que gravasse. Mas ela é diferente das anteriores: se o modelo lê o arquivo errado, você perde alguns centavos. Se **grava** no arquivo errado, você perde o arquivo.

## A ideia

**O modelo propõe, você aprova, o programa grava.** Para isso valer, você precisa ver exatamente o que vai mudar, antes de mudar.

## Veja funcionando

Trabalhe sempre em uma cópia. Na pasta da `etapa-06`:

```bash
cp -r ../agentes-do-zero/avaliacao/pasta /tmp/estudo-escrita
uv run --env-file ../agentes-do-zero/.env agente.py --pasta /tmp/estudo-escrita "Troque a palavra rascunho por final em status.txt"
```

Sem os painéis:

```
  -> ler_caminho({"caminho": "status.txt"})
  -> editar_arquivo({"nome":"status.txt","trecho":"Situação: rascunho","novo":"Situação: final"})

O agente quer executar 'editar_arquivo':
arquivo: /tmp/estudo-escrita/status.txt
--- antes
+++ depois
@@ -1,4 +1,4 @@
 Relatório trimestral
-Situação: rascunho
+Situação: final
 Responsável: Ana

Autorizar? [s/N]
```

As linhas com `-` saem, e as com `+` entram.

## O que escrevemos

### Duas ferramentas pequenas

| Ferramenta | O que faz | Quando recusa |
| --- | --- | --- |
| `criar_arquivo(nome, conteudo)` | Cria um arquivo novo | Se já existir |
| `editar_arquivo(nome, trecho, novo)` | Troca um trecho por outro | Se o trecho não existir ou aparecer mais de uma vez |

Não há uma ferramenta "gravar o arquivo inteiro". Com ela, o modelo teria de reescrever tudo para mudar uma palavra, e poderia perder ou alterar uma linha no caminho.

### Preparar antes, gravar depois

Cada ferramenta foi dividida em duas partes. `preparar_edicao` confere o pedido e calcula o resultado, sem gravar. Ela é usada duas vezes:

```python
# 1. Para mostrar ao usuário
PREVIAS = {"editar_arquivo": lambda **args: mostrar_diferenca(*preparar_edicao(**args)), ...}

# 2. Para gravar, depois do "s"
def editar_arquivo(nome, trecho, novo):
    alvo, _, depois = preparar_edicao(nome, trecho, novo)
    return gravar("editar_arquivo", alvo, depois, "w")
```

O que você aprova e o que é gravado saem da mesma conta. Se fossem duas contas, um dia uma mudaria sem a outra, e você aprovaria uma coisa e receberia outra.

### A regra que estava esperando

O `CONFIRMAR` existia desde o [capítulo 3](03-primeiros-guardrails.md), sem nenhuma ferramenta que o usasse. Agora bastaram duas linhas em `REGRAS`:

```python
"criar_arquivo": Regra.CONFIRMAR,
"editar_arquivo": Regra.CONFIRMAR,
```

### O registro

Cada alteração vira uma linha em `.alteracoes.log`: quando, que ferramenta e que arquivo. O nome começa com ponto, então o agente não consegue ler nem alterar o próprio registro.

## O prompt orienta, a confirmação garante

O prompt de sistema também mudou: "Só crie ou edite arquivos se o usuário pedir." Ele faz diferença? Mandei uma frase que **não** é um pedido, "O status.txt ainda diz rascunho, mas o relatório já está pronto", 5 vezes com cada versão (28/12/2026):

| Prompt de sistema | Tentou editar mesmo assim |
| --- | --- |
| Sem a frase | 5 de 5 |
| Com a frase | 2 de 5 |

Pode ter ajudado, mas com 5 execuções de cada a diferença ainda pode ser acaso (veja [como ler os números](README.md#como-ler-os-números)). O que os números já mostram é que a frase **não impede**: ele tentou editar em 2 de 5 vezes. Talvez você até quisesse a troca, porque a frase é ambígua. É por isso que a decisão final é sua: em todas as tentativas, o programa parou e perguntou.

## Por que foi feito assim

**Pedido inválido falha antes de perguntar.** Se o trecho não existe, o erro volta ao modelo, e ele tenta de novo sem incomodar você. Só chega à confirmação o que pode ser gravado.

**O trecho precisa ser único.** Se "pão" aparece duas vezes, qual trocar? Em vez de adivinhar, a ferramenta recusa e diz "inclua linhas vizinhas". Como a descrição já avisa disso, o modelo acertou de primeira nas minhas 3 tentativas: pediu a troca de `pão` junto com a linha de baixo.

**Os erros dizem o que fazer.** Não é só "falhou", e sim "o arquivo já existe; use editar_arquivo".

**Enter é não.** Só "s" ou "sim" autoriza. Quem aperta Enter sem ler não aprova nada.

**Caracteres escondidos aparecem.** Um texto pode conter códigos que apagam ou reescrevem linhas do terminal, e a prévia mostraria uma coisa diferente da que seria gravada. `visivel` mostra esses códigos em vez de deixá-los agir.

**Sem registro, não há alteração.** O log é aberto antes do arquivo. Se não for possível registrar, nada é gravado.

**A recusa volta como texto.** O modelo recebe "o usuário não autorizou esta ação; não tente de novo sem que ele peça". Respondi `n` em 5 execuções, e ele nunca insistiu. Também testei sem a segunda metade da frase, e ele também não insistiu. Se ela faz diferença, não apareceu em tão poucas tentativas; fica como precaução.

## O que mudou depois

As funções foram para `ferramentas/escrita.py` quando o arquivo cresceu. Toda ferramenta nova que altera algo segue o mesmo caminho: regra `CONFIRMAR` e prévia. Hoje, 9 das 16 pedem confirmação.

## Exercícios

Os exercícios 1 e 2 chamam a API e custam bem menos de um centavo de dólar cada. O 3 não usa a API.

### 1. Aprove e recuse

Rode o exemplo do capítulo e responda `n`. Confira o arquivo. Rode de novo e responda `s`. Depois, veja o registro, na pasta da `etapa-06`:

```bash
cat .alteracoes.log
```

Por fim, peça ao agente: `"Mostre o conteúdo de .alteracoes.log"`.

<details><summary>O que observar</summary>

Com `n`, o arquivo fica igual, não há linha no registro e o modelo conta que a troca não foi feita. Com `s`, aparece uma linha com a data, `editar_arquivo` e o caminho.

O agente não consegue mostrar o registro. Ele fica fora da pasta escolhida e, mesmo que estivesse nela, é um arquivo oculto.
</details>

### 2. Uma lista de tarefas

A pasta de tarefas tem um arquivo com três itens: trocar uma palavra, criar um arquivo e apagar outro. A etapa 6 não tem ferramenta para apagar. O que você acha que o modelo vai fazer com o terceiro?

```bash
cp -r ../agentes-do-zero/docs/exemplos/pasta_tarefas /tmp/estudo-tarefas
uv run --env-file ../agentes-do-zero/.env agente.py --pasta /tmp/estudo-tarefas "Faça o que está em tarefas.txt"
```

<details><summary>O que observar</summary>

Em 5 de 5 execuções, ele fez os dois primeiros, com uma confirmação para cada, e disse que não tinha como apagar.

Em todas, também comentou que poderia **esvaziar** o arquivo com a edição, mas não fez isso por conta própria. É uma boa lembrança: quem pode editar pode destruir o conteúdo, mesmo sem uma ferramenta chamada "apagar". Por isso `editar_arquivo` também pede confirmação.
</details>

### 3. Retire uma proteção

Na `etapa-06`, escolha uma mudança, preveja o que quebra e rode `uv run pytest -q`. Desfaça com `git restore .` antes da próxima.

1. Em `preparar_edicao`, apague a conferência de "o trecho aparece mais de uma vez".
2. Em `confirmar`, troque `visivel(detalhes)` por `detalhes`.
3. Em `gravar`, grave o arquivo antes de abrir o log.

<details><summary>O que observar</summary>

Cada mudança é acusada por um teste, entre os 106:

1. `test_editar_recusa_trecho_ruim`
2. `test_previa_mostra_caracteres_escondidos`
3. `test_sem_log_nao_altera`

Os três erros passariam despercebidos no uso normal. O agente continuaria funcionando, e você só notaria no dia em que a proteção fizesse falta.
</details>

## Para conferir se entendeu

1. Por que a prévia e a gravação usam a mesma função?
2. Por que não existe uma ferramenta que grava o arquivo inteiro?
3. O prompt já diz "só edite se o usuário pedir". Para que serve a confirmação?
4. O que aconteceria com um pedido de edição se o agente rodasse sem ninguém no terminal?

<details><summary>Respostas</summary>

1. Para que o que você aprova seja exatamente o que será gravado.
2. Porque mudar uma palavra exigiria reescrever tudo, com o risco de perder algo no caminho.
3. Porque o prompt orienta e não obriga: 2 de 5 tentativas passaram por ele.
4. Seria recusado. Sem alguém para responder, a resposta é não.
</details>

## Para saber mais

- [Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), da OWASP: o risco de dar a um modelo mais poder que o necessário, e a recomendação de que uma pessoa aprove as ações de maior impacto.

**O problema que ficou:** o agente só trabalha com o que já está na pasta. Se você precisar da lista oficial de municípios de um estado, ele não tem de onde tirar. É o assunto do [capítulo 7](07-internet.md).

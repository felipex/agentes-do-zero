# 17. A mesma tarefa em três modos

**Marco:** `etapa-17` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos:** [`docs/exemplos/tres_modos/`](exemplos/tres_modos/comparar.py) e [`servidores_mcp/siorg.py`](../servidores_mcp/siorg.py).

## O problema

O [capítulo 10](10-cliente-mcp.md#ferramenta-skill-ou-mcp-local) compara ferramenta, skill e MCP em uma tabela. Mas, se os três conseguem fazer a mesma coisa, a tabela não convence: falta ver a diferença.

## A ideia

Fazer a **mesma tarefa** dos três jeitos, com a **mesma função**, e mudar só o lugar de onde ela é chamada. A tarefa é achar o nome de um órgão pelo código, na API pública do SIORG:

```python
consultar_unidade("122391")   # "UFCA - Universidade Federal do Cariri"
```

## O que escrevemos

A função já existia, em `siorg.py`. Cada modo é uma forma de levá-la até o agente.

**Ferramenta: dentro do agente.** Descrição, função e regra:

```python
registro.FERRAMENTAS.append({...})
registro.FUNCOES["consultar_unidade"] = siorg.consultar_unidade
permissoes.REGRAS["consultar_unidade"] = permissoes.Regra.PERMITIR
```

**Skill: em uma pasta.** Um [`SKILL.md`](exemplos/tres_modos/skills/consultar-orgao/SKILL.md) com os passos e um [script](exemplos/tres_modos/skills/consultar-orgao/scripts/consultar.py), que em essência é:

```python
print(consultar_unidade(sys.argv[1]))
```

**MCP: em outro programa.** O [`siorg_mcp.py`](../servidores_mcp/siorg_mcp.py), do [capítulo 11](11-servidor-mcp.md), e uma entrada em `SERVIDORES`:

```python
Permitido([sys.executable, ".../siorg_mcp.py"], ("consultar_unidade",), confiavel=True)
```

Os três modos ficam em um exemplo, e não no agente do dia a dia: três caminhos para a mesma coisa confundiriam o modelo e custariam tokens em toda chamada.

## Veja acontecer

```bash
uv run --env-file .env docs/exemplos/tres_modos/comparar.py
```

O programa faz a mesma pergunta quatro vezes: uma ao agente sem nenhum dos modos e uma com cada modo. No modo skill, responda `s`. Estes são os pedidos do modelo:

```
===== ferramenta =====
  -> consultar_unidade({"codigo": "122391"})

===== skill =====
  -> carregar_skill({"nome": "consultar-orgao"})
  -> executar_script({"codigo": "122391", "script": "consultar.py", "skill": "consultar-orgao"})

===== mcp =====
  -> mcp__siorg__consultar_unidade({"codigo":"122391"})
```

A resposta é a mesma: "UFCA – Universidade Federal do Cariri". Para o modelo, a ferramenta e o MCP são quase idênticos, e só o nome muda. A skill tem um passo a mais, porque ele lê as instruções antes de agir.

## O que medimos

Seis execuções de cada modo (28/12/2026):

| | Nenhum | Ferramenta | Skill com script | MCP local |
| --- | --- | --- | --- | --- |
| Acertou | 0 de 6 | 6 de 6 | 6 de 6 | 6 de 6 |
| Pedidos do modelo | 1 a 3 | 1 | 2 | 1 |
| Confirmações | 0 | 0 | 1 | 0 |
| Tokens de entrada, em média | 5.589 | 5.206 | **8.090** | 5.258 |
| Tokens a mais na primeira chamada | | 96 | 69 | 107 |

Sem nenhum modo, o agente procurou na pasta e disse que não sabia. Não inventou.

**A skill gasta mais quando é usada e menos quando não é.** Só a descrição dela fica no contexto, mas usá-la exige uma chamada a mais ao modelo, e cada chamada reenvia tudo.

**Tempo e custo em dólares não separam os modos.** O tempo foi de 1,3 a 7,9 segundos, com muita variação dentro do mesmo modo. O custo muda com o desconto de cache do provedor, que varia de uma execução para outra. Com seis execuções, qualquer conclusão seria sorte. O tempo de abrir o servidor MCP também não entrou na conta.

## Quando algo falha

**A API fora do ar.** Troquei o endereço por um que não responde, com 3 execuções. Nos três modos, o agente avisou que não conseguiu e não inventou um nome. Com a ferramenta e com o MCP, ele tentou duas vezes. Com a skill, parou na primeira, e o `SKILL.md` diz o que fazer em caso de erro.

**O servidor MCP não abre.** Esta falha só existe no MCP. O agente avisa na tela e continua sem a ferramenta:

```
[MCP siorg não conectou: o servidor siorg encerrou sem responder ...]
```

Nas 3 execuções, o modelo respondeu que não tinha como consultar o SIORG. É o restaurante fechado da analogia do capítulo 10.

## Então, qual escolher?

Para esta tarefa, **neste agente**, a ferramenta: é a que tem menos peças. Mas repare no que faria a resposta mudar:

| Se... | Escolha |
| --- | --- |
| Só este agente precisa da consulta | Ferramenta |
| O importante são os passos em volta: o que perguntar, como apresentar | Skill |
| Outros agentes também vão consultar | MCP |
| Outra pessoa mantém a consulta | MCP |

O resultado não decide, porque é igual nos três. Decidem **onde mora o código e quem cuida dele**.

## Por que foi feito assim

**`executar_script` passou a aceitar um código.** No capítulo 16, ele só recebia um arquivo da pasta. Agora recebe um arquivo **ou** um código de 1 a 20 algarismos. Texto livre continua proibido: poderia virar um caminho, uma opção do programa ou uma forma de mandar o conteúdo dos seus arquivos para fora.

**A confirmação da skill é escolha nossa, não da técnica.** O script roda fora dos bloqueios de pasta, e o agente não sabe o que ele faz. O servidor MCP também roda fora deles, e só dispensa a pergunta porque está marcado como `confiavel`, por ser nosso.

**O script da skill importa o `siorg.py` do projeto.** É o que garante a comparação justa, mas prende a skill a este projeto. Para emprestá-la a outro agente, seria preciso copiar o `siorg.py` para junto dela, e a partir daí haveria duas cópias para corrigir. Com o MCP, haveria uma só.

## Para apresentar a outras pessoas

1. Faça a pergunta ao agente sem nenhum modo: `comparar.py nenhum`. Ele não sabe.
2. Mostre `consultar_unidade`, a função que resolve.
3. Rode um modo de cada vez (`comparar.py ferramenta`, depois `skill` e `mcp`) e mostre onde a função foi colocada.
4. Pergunte: "a resposta foi a mesma; então, o que mudou?".
5. Só então mostre a tabela do capítulo 10.

## Exercícios

Cada um custa bem menos de um centavo de dólar.

### 1. Feche o restaurante

Em `ligar_mcp`, troque `siorg_mcp.py` por um nome que não existe e rode `comparar.py mcp`. Por que essa falha não acontece com a ferramenta?

<details><summary>O que observar</summary>

O aviso de que o servidor não conectou aparece antes da pergunta, e o modelo diz que não consegue consultar o SIORG. A ferramenta faz parte do agente: se ele abriu, ela está lá.
</details>

### 2. Um servidor de outra pessoa

Ainda em `ligar_mcp`, desfaça a troca anterior, retire `confiavel=True` e rode de novo. O que muda?

<details><summary>O que observar</summary>

O agente passa a pedir confirmação antes da consulta, como na skill. É assim que todo servidor de terceiros deve ficar.
</details>

### 3. Outra unidade, outra tarefa

Escolha uma tarefa sua que dependa de uma consulta. Antes de escrever código, responda: quem mais vai usar? Quem vai corrigir quando a API mudar? Os passos em volta importam?

<details><summary>Como conferir</summary>

Se as respostas forem "só eu", "eu" e "não", é uma ferramenta. Se a terceira for "sim", junte uma skill. Se houver outros agentes ou outra pessoa cuidando, pense em um MCP.
</details>

## Para conferir se entendeu

1. Se os três dão a mesma resposta, o que decide a escolha?
2. Por que a skill gastou mais tokens, se a descrição dela é a menor?
3. Por que o código passado ao script só pode ter algarismos?
4. Dez agentes diferentes precisam da consulta, e a API muda de endereço. O que acontece em cada modo?

<details><summary>Respostas</summary>

1. Onde mora o código e quem cuida dele.
2. Porque usá-la exige uma chamada a mais ao modelo, e cada chamada reenvia o contexto inteiro.
3. Porque texto livre poderia ser um caminho, uma opção do programa ou uma forma de enviar dados para fora.
4. Com ferramenta ou skill copiada, são dez correções. Com um servidor MCP que todos usem, uma.
</details>

# 17. A mesma tarefa em três modos

**Marco:** `etapa-17` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos:** [`docs/exemplos/tres_modos/`](exemplos/tres_modos/comparar.py) e [`servidores_mcp/siorg.py`](../servidores_mcp/siorg.py).

## O problema

O agente aprende coisas novas por três caminhos: uma ferramenta ([capítulo 4](04-mais-ferramentas.md)), uma skill ([capítulos 9](09-rules-e-skills.md) e [16](16-skills-com-scripts.md)) ou um servidor MCP ([capítulos 10](10-cliente-mcp.md) e [11](11-servidor-mcp.md)). Dizer o que cada um **consegue** fazer não ajuda a escolher, porque, para muitas tarefas, os três conseguem.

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

Nas 3 execuções, o modelo respondeu que não tinha como consultar o SIORG.

## Então, qual é a diferença?

O resultado foi igual nos três. O que mudou é **onde mora o código, e quem cuida dele**.

Pense em uma cozinha:

- A **ferramenta** é o forno instalado nela: sempre à mão, mas só ali.
- A **skill** é a receita, que pode vir com um utensílio próprio. Dá para emprestá-la a outra cozinha.
- O **MCP** é o restaurante ao lado: você pede, e o prato chega. Várias casas podem pedir, mas ele precisa estar aberto.

Os três servem o jantar. A ferramenta é o que o agente sabe fazer, a skill é como você quer que ele faça, e o MCP é o que outros fazem por ele.

| | Ferramenta do agente | Skill só de texto | Skill com script | MCP local |
| --- | --- | --- | --- | --- |
| O que é | Uma função no nosso código | Instruções | Instruções e um programa, que roda e termina | Outro programa, que fica rodando |
| O que dá ao agente | Capacidade: fazer algo novo | Conhecimento: passos, regras, formato | Os dois | Capacidade, vinda de fora |
| Para acrescentar | Função, descrição e regra | Uma pasta com um `SKILL.md` | A pasta, com o script dentro | Uma entrada em `SERVIDORES` |
| Quem mais pode usar | Só este agente | Outros agentes, se o formato for aceito | Os mesmos, se puderem rodar o script | Qualquer agente com um cliente MCP |
| Bloqueios de pasta | Valem, se a função usar `resolver` | Valem: ela só usa as ferramentas | **Não valem** para o script | **Não valem** |
| Custo em tokens | A descrição, sempre | A descrição, sempre; o texto, quando carregado | O mesmo, mais o que o script escrever | A descrição de cada ferramenta aceita, sempre |
| No projeto | `ler_caminho` | `relatorio-municipios` | `conferir-planilha` | `git` |

A ferramenta é a base de tudo. A skill só de texto diz como usar as ferramentas, a com script precisa de uma, `executar_script`, para rodá-lo, e o que um servidor MCP oferece são ferramentas, escritas e executadas fora do agente.

## Qual escolher?

| Se... | Escolha |
| --- | --- |
| O agente já consegue, mas não sabe como você quer | Skill só de texto |
| Ele não consegue, e só este agente precisa | Ferramenta |
| O trabalho tem passos próprios e uma parte que pede um programa | Skill com script |
| Outros agentes também precisam, ou outra pessoa já fez e mantém | MCP |

Para a consulta deste capítulo, **neste agente**, eu ficaria com a ferramenta: é a que tem menos peças. E os caminhos se combinam: o relatório de municípios usa uma skill para os passos e uma ferramenta para buscar os dados no IBGE.

## Por que foi feito assim

**`executar_script` passou a aceitar um código.** No capítulo 16, ele só recebia um arquivo da pasta. Agora recebe um arquivo **ou** um código de 1 a 20 algarismos. Texto livre continua proibido: poderia virar um caminho, uma opção do programa ou uma forma de mandar o conteúdo dos seus arquivos para fora.

**A confirmação da skill é escolha nossa, não da técnica.** O script roda fora dos bloqueios de pasta, e o agente não sabe o que ele faz. O servidor MCP também roda fora deles, e só dispensa a pergunta porque está marcado como `confiavel`, por ser nosso.

**O script da skill importa o `siorg.py` do projeto.** É o que garante a comparação justa, mas prende a skill a este projeto. Para emprestá-la a outro agente, seria preciso copiar o `siorg.py` para junto dela, e a partir daí haveria duas cópias para corrigir. Com o MCP, haveria uma só.

## Para apresentar a outras pessoas

1. Faça a pergunta ao agente sem nenhum modo: `comparar.py nenhum`. Ele não sabe.
2. Mostre `consultar_unidade`, a função que resolve.
3. Rode um modo de cada vez (`comparar.py ferramenta`, depois `skill` e `mcp`) e mostre onde a função foi colocada.
4. Pergunte: "a resposta foi a mesma; então, o que mudou?".
5. Só então mostre a analogia da cozinha e a tabela.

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

## Para saber mais

- [Agentes que aceitam skills](https://agentskills.io/clients): para saber a quem você pode emprestar a sua.

## Fim do guia

O agente começou com um loop e uma ferramenta. O loop de hoje ainda faz a mesma coisa: chama o modelo, executa o que ele pede, devolve o resultado e repete. Tudo o que veio nos outros capítulos ficou em volta dele.

Quatro ideias apareceram várias vezes:

- **O modelo só sabe o que está no histórico.** Quase todo comportamento estranho se explica lendo o que foi enviado.
- **Texto influencia, código garante.** Prompt, regras e descrições funcionam quase sempre. Para o "sempre", é preciso código.
- **Tudo que entra no prompt custa**, em toda chamada: ferramentas, skills, lembranças.
- **Meça antes de afirmar.** Várias previsões deste guia estavam erradas, e só apareceram porque foram testadas mais de uma vez.

Para continuar, escolha algo que incomoda **você** no agente e percorra o mesmo caminho: qual é o problema, qual é a menor mudança que resolve, e como saber se resolveu.

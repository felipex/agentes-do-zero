# 11. Servidor MCP

**Marco:** `etapa-11` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época e de hoje:** [`servidores_mcp/siorg.py`](../servidores_mcp/siorg.py), [`servidores_mcp/siorg_mcp.py`](../servidores_mcp/siorg_mcp.py) e [`servidores_mcp/siorg_web.py`](../servidores_mcp/siorg_web.py). O lado do cliente está em [`extensoes/cliente_mcp.py`](../extensoes/cliente_mcp.py).

## O problema

O SIORG é o cadastro da estrutura do governo federal: que unidades existem e qual está ligada a qual. Perguntei ao agente da etapa 10 "Qual é o nome da unidade 122391 do SIORG?". Em 5 de 5 vezes, ele procurou na pasta e disse que não tinha como saber.

Poderia ser mais uma ferramenta dentro do agente, como a do IBGE. Mas essa consulta é útil também para outros agentes e programas. Em vez de copiar o código em cada um, fizemos um servidor que qualquer cliente MCP pode usar.

## A ideia

Separar três perguntas, uma em cada arquivo:

| Arquivo | Pergunta | O que ele **não** sabe |
| --- | --- | --- |
| `siorg.py` | Como consultar o SIORG? | Que o MCP existe |
| `siorg_mcp.py` | Como responder a um pedido MCP? | Como o pedido chegou |
| `siorg_web.py` | Como receber pedidos pela web? | O que as ferramentas fazem |

A função central é `responder(mensagem)`: recebe um texto JSON e devolve outro. Ela serve às duas entradas, a local e a web, sem nenhuma mudança.

## Uma camada de cada vez

Na pasta da `etapa-11`, a lógica pura, sem MCP:

```bash
python3 servidores_mcp/siorg.py consultar_unidade 122391
```

```
UFCA - Universidade Federal do Cariri
```

Agora o mesmo, pelo protocolo, como no [capítulo 10](10-cliente-mcp.md):

```bash
M='"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}'
echo "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":{\"name\":\"consultar_unidade\",\"arguments\":{\"codigo\":\"122391\"},$M}}" | python3 servidores_mcp/siorg_mcp.py
```

A resposta é o mesmo texto, dentro do envelope do MCP. Quando algo der errado, você sabe em que camada procurar.

## Da sua máquina para a web

O servidor local é iniciado pelo agente, atende só a ele e termina junto. Um servidor web fica sempre no ar e atende vários. Isso trouxe quatro perguntas que antes não existiam.

### Quem pode usar?

Só quem envia a chave, em cada pedido:

```
Authorization: Bearer <chave>
```

Sem ela, a resposta é `HTTP 401`, e o servidor nem lê o resto do pedido. Se você esquecer de definir a chave, ele não abre. É melhor que abrir para todos por engano.

### Quanto cada um pode usar?

São 60 pedidos por minuto. Acima disso, vem `HTTP 429`, com o tempo de espera.

A ordem importa: a chave é conferida **antes** do limite. Se fosse o contrário, um estranho poderia gastar os 60 pedidos com chaves erradas e deixar você sem acesso.

### E se dois pedirem ao mesmo tempo?

A API do SIORG só aceita uma consulta por vez. Com um cliente só, isso não aparecia. Agora, os pedidos esperam em uma fila, por até 10 segundos.

### E se todos pedirem a mesma coisa?

As respostas ficam guardadas na memória por uma hora. A primeira consulta levou 0,4 segundo, e a segunda, igual, 0,001. Os erros não são guardados, porque podem ser passageiros.

## O que o agente vê

Para ele, mudou uma linha em `SERVIDORES`: no lugar de um comando, um endereço.

```python
"siorg_mcp": Permitido("http://127.0.0.1:8765/mcp", None, limite=100_000,
                       confiavel=True, chave="SIORG_MCP_CHAVE"),
```

`chave` é o **nome** da variável de ambiente, e não a chave. Assim, ela não vai para o git nem aparece em mensagens de erro.

Com o servidor aberto, a pergunta do começo foi respondida em 5 de 5 vezes: UFCA, Universidade Federal do Cariri.

### Uma ferramenta que devolve muito

`listar_unidades` traz o órgão inteiro. Para a UFCA, são 363 linhas e 24 mil caracteres. Contraria o que vimos no [capítulo 7](07-internet.md), de devolver só o necessário? Foi uma escolha: com a lista inteira, uma única chamada responde a quase toda pergunta sobre a hierarquia.

Cada linha traz o código da unidade e o da superior, que é o suficiente para reconstruir a hierarquia. A primeira versão só tinha os nomes, e o modelo não tinha como saber quem estava ligado a quem.

### A skill ajudou?

Escrevemos também uma skill, `estrutura-de-orgao`, que explica como ler essa lista. Testei com "Na UFCA (órgão 122391 do SIORG), quais unidades estão ligadas diretamente à PROGRAD?", 4 vezes em cada versão (28/12/2026):

| | Achou as 10 unidades | Custo médio |
| --- | --- | --- |
| Sem a skill | 4 de 4 | US$ 0,00077 |
| Com a skill | 4 de 4 | US$ 0,00151 |

Não deu para ver: sem a skill, ele já acertava todas, e não havia o que melhorar. O custo dobrou nestas poucas execuções, mas não confie nesse número: no [capítulo 12](12-avaliacao.md), com mais repetições, a diferença foi de só 8%. O modelo já entendia a lista, porque a própria ferramenta explica as colunas. A skill trata também de casos mais difíceis, como contar todos os níveis, também medidos no [capítulo 12](12-avaliacao.md).

E ela foi carregada em 4 das 5 perguntas sobre o nome da unidade, em que não servia para nada. É o problema da descrição, do [capítulo 9](09-rules-e-skills.md), agora em uma skill de verdade do projeto.

## Por que foi feito assim

**Só atende este computador.** O endereço `127.0.0.1` não é visível na rede. Para publicar, faltaria pelo menos HTTPS: sem ele, a chave viajaria aberta.

**O código da unidade só aceita algarismos.** Ele vai para dentro de um endereço, e um texto livre poderia levar o servidor a consultar outra página.

**Páginas web são recusadas.** Um site aberto no seu navegador poderia tentar falar com um servidor no seu computador. Navegadores enviam o cabeçalho `Origin`, e o servidor recusa quem o envia.

**A comparação da chave leva sempre o mesmo tempo.** Com `==`, uma chave que acerta a primeira letra demora um pouco mais para ser recusada, e isso dá pistas.

**Quem chamou recebe um erro curto, e o detalhe fica no servidor.** Mensagens internas podem revelar caminhos e endereços.

**O servidor não importa nada do agente.** Ele pode ir para outro computador, ou outro projeto, levando só a sua pasta.

**A chave do servidor fica em um arquivo separado, `.env.siorg`.** Assim, o servidor não recebe também a chave do modelo, de que não precisa.

## O que mudou depois

Nada: os três arquivos são os mesmos até hoje. Só o cliente mudou de pasta.

## Exercícios

O exercício 1 e o 3 não usam a API do modelo. O 2 custa bem menos de um centavo de dólar.

### 1. Bata na porta

Abra o servidor em um terminal, na pasta da `etapa-11`. Se você ainda não criou o `.env.siorg`, veja como no `README.md` do projeto. Feche antes o servidor do projeto atual, se estiver aberto, porque os dois usam a mesma porta.

```bash
uv run --env-file ../agentes-do-zero/.env.siorg servidores_mcp/siorg_web.py
```

Em outro terminal, também na `etapa-11`:

```bash
source ../agentes-do-zero/.env.siorg
pedir() {
  curl -s -w "\nHTTP %{http_code}, %{time_total} s\n" http://127.0.0.1:8765/mcp \
    -H "Authorization: Bearer $1" -H 'Content-Type: application/json' \
    -H 'MCP-Protocol-Version: 2026-07-28' -H 'Mcp-Method: tools/call' -H 'Mcp-Name: consultar_unidade' \
    -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"consultar_unidade","arguments":{"codigo":"122391"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}'
}
pedir errada
pedir "$SIORG_MCP_CHAVE"
pedir "$SIORG_MCP_CHAVE"
```

Compare os tempos. Depois, descubra quantos pedidos cabem em um minuto:

```bash
for i in $(seq 1 62); do pedir "$SIORG_MCP_CHAVE" | tail -1 | cut -d, -f1; done | sort | uniq -c
```

<details><summary>O que observar</summary>

A chave errada recebe 401. As duas certas recebem 200, e a segunda é bem mais rápida.

Na repetição, 58 receberam 200, e 4, 429. Somando os 2 pedidos anteriores com a chave certa, são 60. O pedido com a chave errada não contou.

No terminal do servidor, cada pedido atendido vira uma linha.
</details>

### 2. O servidor fechado

Feche o servidor com Ctrl+C e pergunte ao agente, na `etapa-11`: `"Qual é o nome da unidade 122391 do SIORG?"`

<details><summary>O que observar</summary>

O agente avisa ao abrir, `[MCP siorg_mcp não conectou: ... não está no ar ...]`, e segue sem ele. Um servidor parado não impede o resto.

Em 3 de 3 execuções, ele disse que não podia responder e pediu para abrir o servidor, sem inventar um nome, como a skill manda. Mas repare em como ele soube do servidor: carregou a skill `estrutura-de-orgao`, que continua na lista mesmo sem a ferramenta de que depende. Por seguir a skill, em 3 de 3 ele também pediu o código do órgão, que não era necessário: existe `consultar_unidade`, que ele não podia ver.
</details>

### 3. O que falta para publicar?

Imagine que colegas queiram usar o seu servidor, cada um no próprio computador. Que mudanças seriam necessárias? Pense no que cada proteção atual supõe.

<details><summary>Uma resposta</summary>

- **HTTPS**, para que a chave não viaje aberta.
- **Uma chave por pessoa.** Com uma só, você não sabe quem fez o quê, e tirar o acesso de alguém obriga todos a trocar.
- **Um limite por chave.** Hoje os 60 pedidos são de todos juntos, e um colega apressado pararia os outros.
- **Um registro guardado em arquivo.** Hoje, ele só aparece na tela.
- **Alguém para cuidar.** Um servidor no ar precisa de atualizações e de quem perceba quando ele cai.
</details>

## Para conferir se entendeu

1. Por que `responder` não sabe se o pedido veio da web ou do próprio computador?
2. Por que conferir a chave antes do limite de pedidos?
3. O servidor é nosso e está marcado como `confiavel`. O que isso muda?
4. Quando vale fazer um servidor MCP em vez de uma ferramenta dentro do agente?

<details><summary>Respostas</summary>

1. Para que a mesma lógica sirva às duas entradas. Um erro corrigido ali fica corrigido nas duas.
2. Para que quem não tem acesso não consiga gastar o limite de quem tem.
3. As ferramentas dele rodam sem pedir confirmação. Só faz sentido porque você escreveu o código.
4. Quando mais de um agente ou programa vai usar. Para um só, a ferramenta interna é mais simples: não há protocolo, processo separado nem chave.
</details>

## Para saber mais

- [Transportes do MCP](https://modelcontextprotocol.io/specification/2025-03-26/basic/transports), em uma versão anterior da especificação: por que conferir o `Origin` e atender só em `127.0.0.1` quando o servidor é local.
- [Autorização no MCP](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/authorization), na versão que usamos: o caminho para quem vai publicar um servidor.

**Fim da Parte 3.** O agente ganhou conhecimentos e ferramentas sem que o loop mudasse. Mas repare em quantas vezes este guia testou uma ideia e descobriu que ela não funcionava como o esperado. Fazer isso à mão, a cada mudança, não se sustenta. A Parte 4 começa por aí, no [capítulo 12](12-avaliacao.md).

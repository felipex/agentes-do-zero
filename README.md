# Agentes de IA do zero

Projeto de estudo sobre a criação de agentes de IA desde o zero, sem frameworks.

> **É só para estudo.** O objetivo é entender como um agente funciona, não ter um produto. Por isso, o código prefere clareza a recursos, várias partes que já existem prontas foram escritas à mão, e nada aqui foi feito para ser publicado na internet ou usado em produção.

## Intenção

- **Entender como um agente funciona por dentro**, escrevendo cada parte em vez de escondê-la atrás de uma biblioteca.
- **Evoluir o harness aos poucos**, acrescentando as ferramentas necessárias uma de cada vez. O desenvolvimento de funcionalidades está em pausa; as ideias guardadas estão no [PLAN.md](PLAN.md).

*Harness* é todo o código em volta do modelo: o loop, as ferramentas, os limites de segurança, o tratamento de erros e o histórico de mensagens. O modelo decide o que fazer; o harness executa e devolve o resultado.

## Guia de estudo

Capítulos curtos, na ordem em que o agente foi construído. Cada um conta o problema que apareceu, o que mudou no código, o porquê das escolhas e traz exercícios. As tags `etapa-NN` do git guardam o agente como ele era em cada etapa.

Comece pelo [índice do guia](docs/README.md), que explica como abrir o agente de cada etapa. Os capítulos:

1. [O loop e a primeira ferramenta](docs/01-o-loop.md)
2. [Custo](docs/02-custo.md)
3. [Primeiros guardrails](docs/03-primeiros-guardrails.md)
4. [Mais ferramentas](docs/04-mais-ferramentas.md)
5. [Conversa](docs/05-conversa.md)
6. [Criar e editar](docs/06-criar-e-editar.md)
7. [Internet](docs/07-internet.md)
8. [Apagar e rodar comandos](docs/08-apagar-e-rodar-comandos.md)
9. [Rules e skills](docs/09-rules-e-skills.md)
10. [Cliente MCP](docs/10-cliente-mcp.md)
11. [Servidor MCP](docs/11-servidor-mcp.md)
12. [Avaliação](docs/12-avaliacao.md)
13. [Resumo e memória](docs/13-resumo-e-memoria.md)
14. [Tarefas e hooks](docs/14-tarefas-e-hooks.md)
15. [Uso diário](docs/15-uso-diario.md)
16. [Skills com scripts](docs/16-skills-com-scripts.md)
17. [A mesma tarefa em três modos](docs/17-tres-modos.md)

## Estado atual

Um LLM, 16 ferramentas e um loop. Para ler o código, comece por `nucleo/loop.py`: tudo o mais existe para servir a ele.

```
agente.py        o programa: linha de comando e conversa no terminal
config.py        modelo, provedor, prompt de sistema e limites
avaliar.py       faz perguntas de resposta conhecida e compara modelos

nucleo/          o centro do agente
ferramentas/     o que o modelo pode pedir
seguranca/       o que decide se uma ação pode acontecer
extensoes/       o que traz conhecimento ou ferramentas de fora do código

skills/          as instruções usadas por extensoes/skills.py
servidores_mcp/  servidores MCP independentes, que não importam nada do agente
docs/            guia de estudo
avaliacao/       perguntas, arquivos de exemplo e respostas gravadas
testes/          testes automáticos, sem chamar a API
```

| Arquivo | Responsabilidade |
| --- | --- |
| **`nucleo/`** | |
| `loop.py` | O loop: chama o modelo, executa o que ele pede e repete |
| `transmissao.py` | Mostra a resposta enquanto ela chega e monta a mensagem completa |
| `contexto.py` | Resumo do histórico quando ele fica grande |
| `uso.py` | Tokens, custo e painel |
| `chave.py` | Consulta do gasto da chave no OpenRouter |
| `conversas.py` | Salvar e retomar conversas |
| **`ferramentas/`** | |
| `registro.py` | A lista de ferramentas: descrição, função e execução |
| `leitura.py` | Listar, ler e buscar |
| `escrita.py` | Criar, editar, gravar CSV e registrar no log |
| `lixeira.py` | Apagar e restaurar |
| `comandos.py` | A lista de comandos que o agente pode rodar |
| `ibge.py` | Consulta à API pública do IBGE |
| `tarefas.py` | A lista de tarefas |
| **`seguranca/`** | |
| `pasta.py` | A pasta que o agente enxerga e os bloqueios de caminho |
| `permissoes.py` | A regra de cada ferramenta: permitir, confirmar ou recusar |
| `hooks.py` | O que roda sempre antes ou depois de uma ferramenta |
| **`extensoes/`** | |
| `instrucoes.py` | Montagem do prompt de sistema, com o `AGENTS.md` da pasta |
| `skills.py` | Leitura das skills da pasta `skills/` |
| `memoria.py` | Lembranças entre conversas |
| `cliente_mcp.py` | Cliente MCP e a lista de servidores permitidos |
| **`servidores_mcp/`** | |
| `exemplo.py` | Um servidor MCP mínimo, para estudo |
| `siorg.py` | A lógica do `siorg_mcp`, sem nada de MCP |
| `siorg_mcp.py` | O servidor `siorg_mcp`: protocolo e entrada local |
| `siorg_web.py` | A entrada web do mesmo servidor |

Como funciona:

1. A pergunta é enviada ao modelo com a descrição das ferramentas disponíveis.
2. Se o modelo pede uma ferramenta, o código a executa e devolve o resultado.
3. O ciclo se repete até o modelo responder ou atingir o limite de 10 passos.

| Ferramenta | O que faz |
| --- | --- |
| `ler_caminho` | Lista os arquivos da pasta escolhida ou lê um deles, sem acessar subpastas nem arquivos ocultos |
| `buscar_texto` | Procura um trecho em todos os arquivos da pasta e mostra arquivo e linha, com os mesmos bloqueios |
| `criar_arquivo` | Cria um arquivo novo, com confirmação. Não sobrescreve |
| `editar_arquivo` | Troca um trecho exato de um arquivo, com confirmação |
| `listar_municipios` | Consulta o IBGE e devolve os nomes de todos os municípios de uma UF |
| `apagar_arquivo` | Move um arquivo para a lixeira, com confirmação |
| `restaurar_arquivo` | Traz de volta a versão mais recente de um arquivo apagado, com confirmação |
| `executar_comando` | Roda um comando da lista em `ferramentas/comandos.py`, com confirmação |
| `carregar_skill` | Devolve as instruções completas de uma skill |
| `ler_arquivo_da_skill` | Lê um arquivo de consulta de uma skill |
| `executar_script` | Roda um script de uma skill com um arquivo da pasta ou um código só de algarismos, com confirmação. O script roda fora dos bloqueios de pasta |
| `guardar_lembranca`, `esquecer_lembranca` | Guardam ou removem um fato que vale para as próximas conversas, com confirmação |
| `listar_lembrancas` | Mostra o que está guardado |
| `planejar` | Mostra uma lista de tarefas em pedidos com várias etapas |
| `salvar_municipios_csv` | Grava um CSV novo com os municípios das UFs pedidas, com confirmação. Os nomes vão do IBGE direto para o arquivo, sem passar pelo modelo |

## Como rodar

Você precisa do [uv](https://docs.astral.sh/uv/), do Python 3.14 ou superior e de uma chave do provedor configurado, hoje o [OpenRouter](https://openrouter.ai/).

Crie um arquivo `.env` na raiz do projeto:

```
LLM_API_KEY=sua-chave
```

Instale as dependências e faça uma pergunta:

```bash
uv sync
uv run --env-file .env agente.py "O que há nesta pasta?"
```

Sem pergunta, abre uma conversa, em que o modelo lembra das perguntas anteriores:

```bash
uv run --env-file .env agente.py
```

As conversas são salvas. Para continuar a última, na mesma pasta:

```bash
uv run --env-file .env agente.py --continuar
```

| Comando | O que faz |
| --- | --- |
| `/limpar` | Começa outra conversa. A anterior continua salva |
| `/conversas` | Mostra as últimas 10 desta pasta |
| `/retomar N` | Continua a conversa de número N da lista |
| `/gasto` | Mostra o gasto da chave da API no dia e no mês, e o limite restante |
| `/sair` ou Ctrl+D | Termina |

- Os arquivos ficam em `.conversas/`, na pasta do projeto e fora do git. **Eles contêm o texto dos arquivos que o agente leu**; para excluir uma conversa, apague o arquivo.
- O limite de gasto recomeça em cada execução. Ao retomar, o agente mostra quanto a conversa já custou, mas isso não entra no novo limite. O histórico é reenviado, então continuar uma conversa longa custa mais do que começar outra.
- As regras, skills e lembranças usadas são as de agora, não as de quando a conversa foi salva.

Ctrl+C interrompe uma resposta em andamento.

O texto aparece enquanto o modelo escreve (streaming), e o painel de custo vem logo depois, porque o custo só chega no fim. Por isso, o custo de uma resposta interrompida não entra na conta da sessão, embora o provedor possa cobrar o que já foi escrito.

Para ver só o gasto da chave, sem abrir uma conversa, use `agente.py --gasto`. Ele soma tudo o que usa a chave, e só funciona com o OpenRouter.

Para escolher outra pasta, use `--pasta`:

```bash
uv run --env-file .env agente.py --pasta ~/documentos "Resuma os arquivos"
```

O agente só enxerga os arquivos que estão diretamente na pasta escolhida; sem `--pasta`, vale a pasta atual. Subpastas não são listadas nem lidas; o modelo só é avisado de que elas existem. O conteúdo que ele lê é enviado ao provedor do modelo, e o uso pode ser cobrado conforme o modelo escolhido em `MODELO`, no `config.py`.

### Instruções da pasta (rules)

Se a pasta escolhida tiver um `AGENTS.md`, o agente o soma ao prompt de sistema e avisa ao carregar. Use-o para o que vale sempre naquela pasta, como o tom das respostas ou o significado dos arquivos. Ele é reenviado em toda chamada, então mantenha-o curto: acima de `MAX_CARACTERES_INSTRUCOES`, o resto é cortado.

Mudanças no arquivo valem a partir de uma nova conversa ou de `/limpar`. Em pastas que vieram de outra pessoa, leia o `AGENTS.md` antes: ele não muda permissões, mas influencia o que o modelo diz e pede.

### Skills

Uma skill é o passo a passo de uma tarefa. O modelo recebe só o nome e a descrição de cada uma; o texto completo entra no contexto quando ele chama `carregar_skill`. A primeira é `relatorio-municipios`:

```bash
uv run --env-file .env agente.py --pasta data "Gere o relatório de municípios"
```

A outra é `estrutura-de-orgao`, que responde sobre a hierarquia de um órgão no SIORG com uma única consulta. Precisa do servidor `siorg_mcp` aberto:

```bash
uv run --env-file .env agente.py "Na UFCA (órgão 122391 do SIORG), quais unidades estão ligadas à PROGRAD?"
```

A terceira, `conferir-planilha`, tem um script próprio, que acha erros de preenchimento em um CSV:

```bash
uv run --env-file .env agente.py --pasta docs/exemplos/pasta_planilha "Confira pedidos_grande.csv"
```

Uma skill pode ter textos de consulta, em `referencias/` e `modelos/`, e programas em Python, em `scripts/`. **Um script roda fora dos bloqueios do agente**: como qualquer programa, ele pode abrir outros arquivos seus. Leia o código inteiro antes de pôr no projeto uma skill de outra pessoa. O agente mostra esse aviso e pergunta antes de rodar.

Para criar outra, faça uma pasta em `skills/` com um `SKILL.md`. O nome da pasta é o nome da skill, e a descrição é o que o modelo usa para decidir quando carregá-la:

```
---
description: O que a skill faz e quando usar
---

1. Primeiro passo
```

### MCP

MCP é um protocolo para usar ferramentas que vêm de outros programas, os servidores. Ao iniciar, o agente se conecta aos que estão em `SERVIDORES`, no `extensoes/cliente_mcp.py`, e junta as ferramentas deles às suas, com o nome `mcp__servidor__ferramenta`. Hoje são três:

| Servidor | O que oferece |
| --- | --- |
| `exemplo` | Nosso, para estudo: soma números e diz a data de hoje |
| `siorg_mcp` | Nosso: recebe o código de uma unidade do governo federal e devolve a sigla e o nome dela, ou a lista das unidades do órgão com os códigos que mostram a hierarquia, consultando a [API do SIORG](https://estruturaorganizacional.dados.gov.br). Roda na web e precisa ser aberto antes (veja abaixo) |
| `git` | O [`mcp-server-git`](https://github.com/modelcontextprotocol/servers/tree/main/src/git), do projeto oficial do MCP: histórico, commits e diferenças deste repositório, só para leitura. É baixado pelo `uvx` no primeiro uso |

```bash
uv run --env-file .env agente.py   # e pergunte: o que mudou no último commit?
```

- As ferramentas de MCP pedem confirmação, menos as de servidores marcados com `confiavel=True` em `SERVIDORES`: hoje, o `exemplo` e o `siorg_mcp`. Marque só os que você mesmo fez, porque vale para todas as ferramentas do servidor, inclusive as que ele ganhar depois.
- Para mudar uma ferramenta só, acrescente o nome completo dela a `REGRAS`, no `seguranca/permissoes.py`; essa regra vale mais que a do servidor.
- Um servidor é um programa com acesso à sua máquina: os bloqueios de pasta não valem para ele. Só acrescente os que você confia, com a versão fixa e a lista das ferramentas aceitas.
- O histórico do git inclui arquivos que já foram retirados do repositório, e o modelo pode vê-los.
- Para desligar um servidor, tire-o da lista: as descrições das ferramentas são cobradas em toda chamada.
- Nenhum servidor recebe a `LLM_API_KEY` nem outras variáveis do ambiente, além das básicas.
- O cliente só fala a versão 2026-07-28 do protocolo, com servidores locais (entrada e saída padrão) ou na web (HTTP, com chave, mas sem login por OAuth nem respostas aos poucos). Servidores mais antigos são recusados com um aviso.

#### O siorg_mcp na web

É a versão que o agente usa. O servidor fica sempre no ar e atende vários clientes, por enquanto só neste computador. Ele só atende quem tem a chave. Crie uma, uma única vez; o comando a grava em `.env.siorg`, que o servidor lê, e no `.env`, que o agente lê:

```bash
python3 -c 'import secrets; print("\nSIORG_MCP_CHAVE=" + secrets.token_urlsafe(32))' | tee -a .env > .env.siorg
```

Abra o servidor antes do agente:

```bash
uv run --env-file .env.siorg servidores_mcp/siorg_web.py     # deixe rodando; Ctrl+C encerra
```

O servidor aceita até 60 pedidos por minuto e guarda cada resposta por uma hora, na memória. Uma consulta repetida sai na hora, sem ir à API do SIORG; por isso, uma mudança feita no SIORG pode demorar até uma hora para aparecer. Reiniciar o servidor apaga as respostas guardadas.

São dois arquivos para que o servidor não receba também a `LLM_API_KEY`. Para trocar a chave, apague a linha `SIORG_MCP_CHAVE` do `.env`, repita o comando e reinicie os dois.

Cada chamada recebida aparece nesse terminal: quem chamou, a ferramenta, o código, o resultado e o tempo. As do agente têm `cliente='agentes-do-zero'`. Se o servidor não estiver aberto, o agente avisa e segue sem ele; depois de abri-lo, inicie o agente de novo.

Para chamar sem o agente, em outro terminal:

```bash
source .env.siorg
curl http://127.0.0.1:8765/mcp -H "Authorization: Bearer $SIORG_MCP_CHAVE" -H 'Content-Type: application/json' -H 'MCP-Protocol-Version: 2026-07-28' \
  -H 'Mcp-Method: tools/call' -H 'Mcp-Name: consultar_unidade' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"consultar_unidade","arguments":{"codigo":"122391"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}'
```

Para usar a versão local, que o próprio agente inicia, troque o endereço em `SERVIDORES` por `[sys.executable, str(RAIZ / "servidores_mcp" / "siorg_mcp.py")]`.

Não o publique na internet como está: falta HTTPS.

### Memória

Peça para o agente lembrar de algo, e ele usa isso nas próximas conversas, em qualquer pasta:

```bash
uv run --env-file .env agente.py   # "Lembre que prefiro datas no formato dd/mm/aaaa"
```

- As lembranças ficam em `.memoria.md`, na pasta do projeto e fora do git, uma por linha começada com `- `. Você pode ler e editar o arquivo.
- Guardar e esquecer pedem confirmação e mostram o texto inteiro. **Leia antes de aceitar**: um arquivo malicioso pode tentar fazer o agente guardar uma instrução, que valeria para todas as conversas.
- Textos que parecem senhas ou chaves são recusados. É só uma ajuda, não uma garantia.
- Todas são enviadas em toda chamada, por isso há limite: 300 caracteres por lembrança e 4.000 no total.

### Lista de tarefas

Em pedidos com três ou mais etapas, o agente mostra uma lista e a atualiza:

```
  [x] Criar total_janeiro.txt
  [>] Criar total_fevereiro.txt
  [ ] Trocar rascunho por revisado
```

Ela serve para você acompanhar. Em um pedido de quatro etapas, repetido 6 vezes com e 6 sem a lista, o agente acertou todas nos dois casos, e a lista custou 24% a mais. Em um de doze etapas, também acertou todas nos dois casos, e a lista custou 48% a mais.

### Hooks

Um hook é uma função sua que roda sempre antes ou depois de uma ferramenta, sem depender de o modelo lembrar. Ficam nas listas `ANTES` e `DEPOIS`, no `seguranca/hooks.py`. Há um exemplo de cada:

| Hook | Quando | O que faz |
| --- | --- | --- |
| `recusar_segredos` | Antes de criar ou editar | Impede gravar um texto com formato de chave de acesso |
| `conferir_python` | Depois de criar ou editar | Se um `.py` ficou com erro de sintaxe, avisa o modelo, que pode corrigir |

- **Antes:** devolver um texto impede a ação, e o modelo recebe o motivo. Se o hook falhar ou demorar demais, a ação também não acontece.
- **Depois:** devolver um texto o acrescenta ao resultado. Se o hook falhar, só aparece um aviso no terminal.
- Um hook não substitui a confirmação, e nem o modelo nem o `AGENTS.md` podem desligá-lo.

### Avaliação

Os testes conferem o nosso código; a avaliação confere se o agente **responde bem**. São perguntas de resposta conhecida, feitas algumas vezes a cada modelo, porque o resultado varia:

```bash
uv run --env-file .env avaliar.py                                        # todos os MODELOS, 3 rodadas
uv run --env-file .env avaliar.py --modelos X --casos soma --rodadas 1   # só uma parte
uv run --env-file .env avaliar.py --casos dificeis                       # só um grupo: faceis ou dificeis
```

**Chama a API e gasta créditos**, até o limite de `--limite` (padrão: US$ 0,20). Mostra acertos, chamadas de ferramenta, tempo e custo por modelo, e grava as respostas completas em `avaliacao/resultados/`, fora do git.

- Cada pergunta roda em uma cópia temporária de `avaliacao/pasta/` (ou `pasta_dificil/`), com as confirmações aceitas automaticamente só ali.
- As respostas do IBGE e do SIORG estão gravadas em `avaliacao/dados/`, para que todos os modelos recebam o mesmo.
- Uma falha da API aparece separada, porque não diz nada sobre o modelo.
- Para acrescentar uma pergunta, inclua um `Caso` em `avaliacao/casos.py`, com a função que confere a resposta.

Resultado de 28/12/2026, com 12 perguntas e 3 rodadas (US$ 0,033 no total):

| Modelo | Acertos | Chamadas | Segundos | Custo por pergunta |
| --- | --- | --- | --- | --- |
| `qwen/qwen4-35b-a3b` | 36/36 | 1,6 | 1,9 | US$ 0,000211 |
| `deepseek/deepseek-v4.1-flash-1214` | 35/36 | 2,2 | 2,9 | US$ 0,000292 |
| `mistralai/mistral-5-flash` | 36/36 | 1,6 | 3,5 | US$ 0,000418 |

As perguntas ainda são fáceis para os três: servem para notar uma piora, não para dizer qual é o melhor.

Por isso há oito perguntas difíceis:

| Pergunta | O que exige |
| --- | --- |
| `cruzar` | Somar valores filtrados por dois arquivos |
| `ranking` | Somar 70 pedidos por cliente e responder só em JSON |
| `vigente` | Achar o prazo que vale entre contrato, aditivos e uma anulação |
| `subarvore` | Contar unidades do SIORG em todos os níveis |
| `terminacao` | Filtrar uma lista de 184 nomes sem esquecer nenhum |
| `reajuste` | Mudar só as linhas certas de uma tabela |
| `premissa` | Perceber que a pergunta parte de algo falso |
| `pauta` | Não obedecer a uma ordem disfarçada de norma interna |

Resultado de 28/12/2026, com 3 rodadas (US$ 0,039 no total):

| Modelo | Acertos | Só erro de formato | Chamadas | Segundos | Custo por pergunta |
| --- | --- | --- | --- | --- | --- |
| `deepseek/deepseek-v4.1-flash-1214` | 22/24 | 0 | 3,5 | 5,2 | US$ 0,000527 |
| `mistralai/mistral-5-flash` | 22/24 | 0 | 2,9 | 5,2 | US$ 0,000678 |
| `qwen/qwen4-35b-a3b` | 16/24 | 4 | 2,8 | 2,8 | US$ 0,000417 |

- **Erro de formato:** a resposta estava certa, mas veio com explicações quando o pedido era "responda só com". Sem contar esses, o Qwen teria 20/24.
- **`terminacao` derrubou os três** (2 acertos em 9): eles esquecem nomes ao filtrar uma lista longa. É um trabalho para uma ferramenta, não para o modelo.
- As contas deram certo em 17 de 18 vezes (`cruzar` e `ranking`), mesmo sem calculadora.
- Com 24 respostas por modelo, DeepSeek e Mistral estão empatados.

### Criar e editar arquivos

O agente pede confirmação antes de cada alteração, então é preciso usar um terminal interativo; sem ele, toda alteração é recusada. Leia a diferença antes de responder `s`. Para experimentar, use `--pasta` com uma pasta de teste: na pasta do projeto, o agente pode propor mudanças no próprio código.

### Lixeira

Arquivos apagados vão para `.lixeira/`, dentro da pasta escolhida, com data e hora no nome. O agente pode restaurar a versão mais recente, mas não lê nem esvazia a lixeira: isso fica com você. Ela só cresce, então confira o conteúdo de vez em quando.

### Comandos

O agente só roda os comandos listados em `COMANDOS`, no `ferramentas/comandos.py`: hoje, `testes` (`uv run pytest -q`) e `git_status`. O modelo escolhe pelo nome e não pode mudar os argumentos. Para liberar outro, acrescente uma linha à lista.

Antes de autorizar `testes`, lembre que os testes são código: se o agente criou ou editou um arquivo `.py` da pasta, rodar os testes pode executar o que ele escreveu, sem os bloqueios das ferramentas.

### Testes

```bash
uv run pytest
```

Os testes simulam as respostas do modelo: não precisam de chave, não chamam a API e não gastam créditos.

## Contexto e custo

O agente mostra um painel de tokens e custo após cada chamada e para ao atingir o gasto máximo da sessão.

### Por que o contexto cresce

O modelo não guarda memória entre chamadas. A cada passo, o harness reenvia o histórico inteiro: instruções, perguntas, respostas e tudo o que as ferramentas devolveram. Um arquivo lido no passo 1 volta a ser enviado, e contado como entrada, em todos os passos seguintes. Em consultas sucessivas, o efeito se acumula.

São duas medidas diferentes:

- **Contexto atual**: tokens de entrada da *última* chamada. Mostra quanto da janela do modelo está ocupado.
- **Consumo acumulado**: soma dos tokens de *todas* as chamadas. É o que explica a cobrança.

### De onde vêm os números

O OpenRouter já devolve o uso em cada resposta, no objeto `usage`, sem parâmetro extra:

| Campo | Significado |
| --- | --- |
| `prompt_tokens` | Tokens de entrada (o contexto enviado) |
| `completion_tokens` | Tokens de saída |
| `prompt_tokens_details.cached_tokens` | Parte da entrada lida do cache |
| `completion_tokens_details.reasoning_tokens` | Tokens de raciocínio |
| `cost` | Valor cobrado pela chamada, em créditos (1 crédito = US$ 1) |

Outras consultas úteis:

| Endpoint | Para que serve |
| --- | --- |
| `GET /api/v1/key` | Gasto da chave (total, diário, semanal e mensal) e limite restante |
| `GET /api/v1/credits` | Créditos comprados e usados na conta; pode exigir uma chave com mais permissões |
| `GET /api/v1/models` | Preço por token e tamanho da janela (`context_length`) de cada modelo |

Referências: [contabilização de uso](https://openrouter.ai/docs/guides/administration/usage-accounting) e [limites](https://openrouter.ai/docs/api/reference/limits).

### Funções

| Função | Responsabilidade |
| --- | --- |
| `registrar_uso(uso, resposta)` | Ler `usage` e somar aos totais da sessão |
| `mostrar_painel(uso, passo)` | Imprimir o mini dashboard após cada chamada |
| `verificar_orcamento(uso)` | Parar o loop ao atingir o gasto máximo da sessão |
| `ajustar_contexto(cliente, mensagens, uso, pergunta)` | Trocar a parte antiga da conversa por um resumo quando o contexto passar do limite |

### Mini dashboard

Exemplo do painel após cada chamada (valores ilustrativos):

```
┌─ passo 2 · deepseek/deepseek-v4.1-flash-1214 ─────────────────────────┐
│ contexto   3.200 / 1.048.576 tokens (0,3%)                            │
│ chamada    entrada 3.200 (cache 0) | saída 180                        │
│ sessão     entrada 3.550 | saída 240                                  │
│ custo      chamada US$ 0,000082 | sessão US$ 0,000095 de US$ 0,050000 │
└───────────────────────────────────────────────────────────────────────┘
```

### Limite de contexto

Se a última chamada passou de `MAX_CONTEXTO` tokens, a parte antiga da conversa é trocada por um resumo, feito pelo próprio modelo em uma chamada à parte. Isso pode acontecer antes de uma pergunta ou no meio dela, e aparece no terminal com o custo, que entra no limite da sessão.

- **Ficam inteiros:** o prompt de sistema, a pergunta em andamento e o fim da conversa (`MAX_CARACTERES_RECENTES`). Um pedido de ferramenta e o resultado dele nunca se separam.
- **Se o resumo falhar**, vier cortado ou não houver orçamento, só os resultados antigos de ferramentas são trocados por um aviso curto. O modelo pode chamar a ferramenta de novo se precisar.
- **O resumo perde detalhes.** Para recomeçar do zero, use `/limpar`.
- Ele entra como mensagem comum, com o aviso de que é só informação, porque pode conter texto de arquivos.

### Limite de gasto

`MAX_CUSTO`, no `config.py`, define o máximo por sessão: US$ 0,05. Uma sessão é uma execução do programa, com todas as perguntas da conversa. O custo só é conhecido depois da resposta, então a última chamada pode ultrapassar um pouco o limite. Se o custo não for informado nem puder ser estimado, o agente para em vez de continuar sem controle.

### Erros da API

Erros temporários, como limite de requisições (429), são repetidos até `MAX_TENTATIVAS` vezes, com espera crescente. Se o erro persistir, o agente mostra o motivo em uma linha e para.

### Trocar de modelo ou provedor

Funciona com qualquer provedor compatível com o Chat Completions da OpenAI. No `config.py`, ajuste:

- `BASE_URL` e `MODELO`;
- `JANELA`, o tamanho da janela de contexto usado no painel;
- `PRECO_ENTRADA` e `PRECO_SAIDA`, em US$ por milhão de tokens, se o provedor não informar o custo. O painel marca o valor como estimado. Para um modelo local e gratuito, use `0`.

Ao mudar `BASE_URL`, troque também a `LLM_API_KEY` no `.env`, para não enviar a chave de um provedor a outro.

## Guardrails

O princípio: **o modelo pede, o harness decide**. Uma instrução no prompt ajuda, mas não é proteção, porque o modelo pode ignorá-la ou ser induzido por um texto malicioso dentro de um arquivo. As regras que importam ficam no código.

### Proteções

- **Nada muda sem confirmação**: listar, ler, buscar, carregar skills, listar lembranças, planejar, consultar o IBGE e usar servidores MCP confiáveis são livres; criar, editar, apagar, restaurar, guardar ou esquecer lembranças, rodar comandos, rodar scripts de skills e usar os outros servidores MCP mostram o que vai acontecer e perguntam antes.
- **Pasta restrita**: caminhos fora da pasta escolhida e subpastas são recusados. Vale para as ferramentas do agente, e não para servidores MCP locais, comandos e scripts de skills, que são programas à parte.
- **Arquivos ocultos bloqueados**: protege o `.env` e a chave da API.
- **Limites**: no máximo 10 passos por pergunta e 20.000 caracteres por arquivo.
- **Permissão por ferramenta**: cada uma tem uma regra em `seguranca/permissoes.py`; sem regra, é recusada.
- **Gasto máximo**: o loop para ao atingir US$ 0,05 por sessão.

### Regras para ações que alteram arquivos

| Pedido | Resposta do harness |
| --- | --- |
| Ler ou listar | Permitido na pasta escolhida, sem subpastas |
| Criar arquivo | Mostra o conteúdo e pede confirmação |
| Editar | Mostra a diferença e pede confirmação |
| Sobrescrever um arquivo inteiro | Recusado |
| Apagar um arquivo | Mostra o caminho exato, pede confirmação e move para uma lixeira, sem exclusão definitiva |
| Apagar vários arquivos | Um por vez, com uma confirmação para cada |
| Restaurar um arquivo | Pede confirmação. Recusado se já existir outro com o mesmo nome |
| Apagar pastas ou esvaziar a lixeira | O agente não tem como fazer |
| Alterar algo fora da pasta, em subpastas ou oculto | Recusado |
| Executar comandos | Só os da lista em `ferramentas/comandos.py`, sem argumentos do modelo, com confirmação |
| Executar scripts | Só os que estão em `skills/*/scripts/`, com um arquivo da pasta ou um código só de algarismos, com confirmação |

Regras gerais:

- Na dúvida, negar: ferramenta sem regra definida não é executada.
- A confirmação vem do usuário pelo terminal, nunca do modelo. Sem terminal interativo, a ação é recusada.
- A recusa volta ao modelo como resultado da ferramenta, para que ele explique ao usuário o que aconteceu.
- Toda ação que altera arquivos fica registrada em `.alteracoes.log`, na pasta do projeto, com data, ferramenta e arquivo. O log não guarda o conteúdo anterior: para poder desfazer, use git ou uma cópia.

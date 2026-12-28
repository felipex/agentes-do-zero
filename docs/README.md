# Guia de estudo

O guia segue a ordem em que o agente foi construído. Cada peça entrou porque a anterior deixou um problema, e cada capítulo conta qual era o problema, o que mudou no código, por que foi feito assim e o que experimentar.

## Antes de começar

- **O git**, para baixar o projeto e abrir o agente de cada etapa.
- **O programa `uv`**, que instala o Python e as bibliotecas ([como instalar](https://docs.astral.sh/uv/getting-started/installation/)).
- **Uma chave do OpenRouter com algum crédito**, em um arquivo `.env`, como mostra o [`README.md`](../README.md) do projeto. Cada execução dos exercícios custa, em geral, bem menos de um centavo de dólar, e o agente para ao gastar US$ 0,05 em uma sessão.

Baixe o projeto e instale as bibliotecas:

```bash
git clone https://github.com/felipex/agentes-do-zero.git
cd agentes-do-zero
uv sync
```

Mantenha o nome da pasta, `agentes-do-zero`: vários comandos do guia dependem dele. Se a sua tiver outro nome, troque-o nos comandos que começam com `../agentes-do-zero/`.

A primeira parte do [capítulo 1](01-o-loop.md), em que você escreve o seu próprio loop, não usa a chave. Dá para começar por ela e criar o `.env` depois.

Vários exercícios criam pastas com dados de mentira em `/tmp`, todas com nomes que começam com `estudo-`. Ao terminar um capítulo, confira a lista e apague:

```bash
ls -d /tmp/estudo-*
rm -r /tmp/estudo-*
```

## Os capítulos

| Capítulo | O problema | O que fizemos | Marco |
| --- | --- | --- | --- |
| **Parte 1: o primeiro agente** | | | |
| [1. O loop e a primeira ferramenta](01-o-loop.md) | O modelo só escreve texto | O seu loop, e depois o do projeto, com `ler_caminho` | `etapa-03` |
| [2. Custo](02-custo.md) | Cada volta gasta, e ninguém via | Painel e limite de gasto | `etapa-03` |
| [3. Primeiros guardrails](03-primeiros-guardrails.md) | Ele poderia ler o `.env` | Pasta restrita e permissões | `etapa-03` |
| **Parte 2: um agente útil** | | | |
| [4. Mais ferramentas](04-mais-ferramentas.md) | Achar algo exigia ler tudo | `buscar_texto` | `etapa-04` |
| [5. Conversa](05-conversa.md) | Ele esquecia a pergunta anterior | Histórico e limite de contexto | `etapa-05` |
| [6. Criar e editar](06-criar-e-editar.md) | Só sabia ler | Prévia, confirmação e log | `etapa-06` |
| [7. Internet](07-internet.md) | Faltavam dados de fora | IBGE e CSV | `etapa-07` |
| [8. Apagar e rodar comandos](08-apagar-e-rodar-comandos.md) | Ações perigosas | Lixeira e lista de comandos | `etapa-08` |
| **Parte 3: ensinar sem mudar o código** | | | |
| [9. Rules e skills](09-rules-e-skills.md) | Repetir instruções toda vez | `AGENTS.md` e `skills/` | `etapa-09` |
| [10. Cliente MCP](10-cliente-mcp.md) | Usar ferramentas dos outros | Exemplo e git | `etapa-10` |
| [11. Servidor MCP](11-servidor-mcp.md) | Oferecer as nossas | `siorg_mcp`, local e web | `etapa-11` |
| **Parte 4: trabalhos maiores** | | | |
| [12. Avaliação](12-avaliacao.md) | Não sabíamos se ele respondia bem | `avaliar.py` | `etapa-12` |
| [13. Resumo e memória](13-resumo-e-memoria.md) | Conversas longas, e fatos perdidos entre elas | Resumo e lembranças | `etapa-13` |
| [14. Tarefas e hooks](14-tarefas-e-hooks.md) | Pedidos longos e regras que não podem falhar | `planejar` e `hooks.py` | `etapa-14` |
| [15. Uso diário](15-uso-diario.md) | Esperar a resposta e perder a conversa | Streaming e conversas salvas | `etapa-15` |
| **Parte 5: juntando as peças** | | | |
| [16. Skills com scripts](16-skills-com-scripts.md) | Instruções não bastam em trabalhos longos | `conferir-planilha` e `executar_script` | `etapa-16` |
| [17. A mesma tarefa em três modos](17-tres-modos.md) | Ferramenta, skill e MCP parecem fazer o mesmo | A mesma consulta nos três, lado a lado | `etapa-17` |

## Como ler os números

Quase todos os resultados do guia vêm de 3 a 8 execuções de cada lado. O modelo varia de uma para outra ([capítulo 1](01-o-loop.md#por-que-a-resposta-varia)), então eles mostram o que **aconteceu**, e nem sempre o que **costuma acontecer**:

| Você lê | O que dá para concluir |
| --- | --- |
| "5 de 5" ou "0 de 5" | Que é comum ou raro, e não que é sempre ou nunca. Algo que não aconteceu em 5 tentativas ainda pode acontecer em até 45% das vezes (com 95% de confiança) |
| "5 de 5" contra "2 de 5" | Uma pista. Se não houvesse diferença nenhuma, o acaso daria um resultado tão desigual em cerca de 1 a cada 6 comparações |
| "6 de 6" contra "0 de 6" | Uma diferença que dificilmente é acaso: menos de 1 em 400 |
| "6 de 6" contra "6 de 6" | Que a tarefa era fácil para os dois. Se um já acerta tudo, não dá para ver se o outro é melhor |

Confie mais quando a diferença é grande ou quando o código explica o resultado: um arquivo bloqueado por `resolver` não depende de sorte. O [capítulo 12](12-avaliacao.md) mostra como medir melhor.

## Como abrir o agente de cada etapa

Cada marco é uma *tag* do git: o projeto inteiro como estava ao fim daquela etapa. Os capítulos 1 a 3 dividem o mesmo, porque o primeiro commit já trazia os três assuntos.

Para ter uma etapa em uma pasta separada, sem mexer no projeto atual, rode na pasta do projeto:

```bash
git worktree add ../agentes-etapa-03 etapa-03
cd ../agentes-etapa-03
```

Lá você pode alterar e quebrar à vontade. Para usar a mesma chave da API, aponte para o `.env` do projeto:

```bash
uv run --env-file ../agentes-do-zero/.env agente.py --pasta ../agentes-do-zero/avaliacao/pasta "O que há nesta pasta?"
```

Para ver só o que mudou de uma etapa para outra:

```bash
git diff etapa-03 etapa-04 -- '*.py' ':!testes'
```

Ao terminar, volte à pasta do projeto e remova a cópia. O `--force` descarta o que você mudou nela:

```bash
git worktree remove --force ../agentes-etapa-03
```

Os nomes de arquivos mudaram com o tempo. Cada capítulo diz onde o mesmo código está hoje.

## Se o modelo sair do ar

Todas as etapas usam o mesmo modelo, o que está em `MODELO`, no `config.py`. Os provedores retiram modelos antigos, e, quando isso acontecer com este, o agente vai mostrar um erro da API em todas elas. Para continuar:

1. Escolha outro na [lista do OpenRouter](https://openrouter.ai/models). Ele precisa ter suporte a ferramentas (*tools*).
2. No `config.py` da etapa que você abriu, troque `MODELO` pelo nome dele e `JANELA` pelo tamanho da janela de contexto. As tags não mudam, então repita a troca em cada etapa que abrir.
3. No projeto atual, troque também o `MODELO` de cinco exemplos que não leem o `config.py`: `meu_loop.py`, `loop_minimo.py`, `descricoes.py`, `historico.py` e `pedacos.py`, em `docs/exemplos/`.
4. No [capítulo 12](12-avaliacao.md), o exercício 2 traz o nome do modelo no comando. Troque-o ali também.

Os números do guia foram medidos com o modelo original. Com outro, espere custos e acertos diferentes, e às vezes outro comportamento.

## Para ir além

Cada capítulo termina com "Para saber mais": de onde vieram as ideias e onde se aprofundar. Quase tudo está em inglês, e nada disso é necessário para seguir o guia.

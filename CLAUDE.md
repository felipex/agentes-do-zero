# CLAUDE.md

Este arquivo orienta o Claude Code (claude.ai/code) ao trabalhar com o código deste repositório.

O `README.md` descreve o que o projeto faz hoje, e o `PLAN.md`, a ordem do que falta. Os detalhes de cada etapa estão nas issues do GitHub (`gh issue view N`). Ao concluir uma etapa: confira o critério de pronto da issue, atualize o `README.md`, retire-a do `PLAN.md` e inclua `Closes #N` na mensagem do commit.

## Comandos

O projeto usa `uv` e requer Python >= 3.14.

```bash
uv sync                                              # instala as dependências
uv run --env-file .env agente.py "sua pergunta"      # roda o agente (sem pergunta: abre uma conversa)
uv run --env-file .env agente.py --pasta DIR "..."    # lê outra pasta (padrão: a atual)
uv run pytest                                        # todos os testes; não chamam a API nem gastam créditos
uv run pytest testes/test_uso.py::test_orcamento     # um único teste (ou -k "parte do nome")
uv run --env-file .env avaliar.py                    # avaliação dos modelos; chama a API real, até US$ 0,20
./teste.sh                                           # teste rápido com uma pergunta fixa; chama a API real
```

`LLM_API_KEY` precisa estar definida. O código não carrega o `.env` sozinho, por isso o `--env-file`. Não há linter nem etapa de build configurados.

## Arquitetura

Um agente propositalmente mínimo e sem framework: um LLM, algumas ferramentas e um loop. Usa o SDK `openai` (Chat Completions) apontado para `config.BASE_URL` (hoje, o OpenRouter), então `config.MODELO` precisa ser o ID de um modelo desse provedor com suporte a ferramentas.

O guia de estudo fica em `docs/` e segue a ordem em que o agente foi construído (índice em `docs/README.md`). Cada capítulo parte do problema que apareceu e usa o código da época, guardado nas tags `etapa-NN`, que não devem ser movidas. Ao mudar o código atual que um capítulo cita, atualize-o, e só afirme nos exercícios o que foi observado ao rodar. Exemplos, exercícios e experiências usam um modelo só, o de `config.MODELO`; vários modelos, só na avaliação (`avaliar.py`).

Pastas: `nucleo/` (loop e o que ele usa), `ferramentas/` (o que o modelo pode pedir), `seguranca/` (o que decide se pode) e `extensoes/` (instruções, skills, memória, MCP). Na raiz ficam `agente.py` (programa e conversa), `config.py` e `avaliar.py`. Nos imports, use o caminho completo (`from seguranca import pasta`). Ao trocar algo em um teste, troque onde é usado: `OpenAI`, `executar` e `receber` são lidos em `nucleo.loop`.

- **Configuração (`config.py`)**: provedor (`BASE_URL`), modelo, prompt de sistema e limites. `SISTEMA` diz como agir; o que cada ferramenta faz fica na descrição dela, e nenhuma proteção pode depender dele. Ao mudá-lo, compare as respostas antes e depois. Os outros módulos usam `import config` e leem `config.X` no momento do uso, o que permite trocar valores em testes.
- **Loop (`nucleo/loop.py`, `agente`)**: envia o histórico de mensagens, executa as chamadas de ferramenta pedidas, acrescenta os resultados e repete até o modelo parar de pedir ferramentas ou atingir `MAX_PASSOS`.
- **Streaming (`nucleo/transmissao.py`)**: `receber` junta os pedaços e devolve um `ChatCompletion` comum, para o loop e o medidor não mudarem; `Tela` mostra o texto e evita repeti-lo no fim. Só `responder` passa uma `Tela`; testes e avaliação não mostram o texto. `usage` vem no último pedaço, então uma resposta interrompida fica sem custo. Sem `finish_reason`, é tratada como cortada (`length`). Depois de um Ctrl+C, `conversar` registra a interrupção no histórico, para o modelo não retomar o pedido abandonado. O resumo do contexto não usa streaming.
- **Conversa (`agente.py`, `conversar`)**: chama `agente` passando sempre a mesma lista de mensagens e o mesmo `Uso`; `agente` altera os dois. Antes de cada chamada, `contexto.ajustar_contexto` confere o tamanho: acima de `MAX_CONTEXTO`, a parte antiga vira um resumo (chamada extra, cobrada na sessão), sem separar pedido de resultado nem resumir a pergunta em andamento; se falhar, `reduzir_contexto` descarta resultados antigos. O resumo entra como mensagem de usuário, nunca no prompt de sistema.
- **Conversas salvas (`nucleo/conversas.py`)**: um JSON por conversa em `config.PASTA_CONVERSAS`, gravado depois de cada pergunta, só com leitura do dono. O prompt de sistema não é salvo nem aceito do arquivo: `retomar` o refaz. Só aparecem as da mesma pasta. O limite de gasto recomeça em cada execução. Perguntas avulsas não são salvas.
- **Gasto da chave (`nucleo/chave.py`)**: `GET /key` do OpenRouter, para `/gasto` e `--gasto`. Não é ferramenta do modelo. A resposta traz `label` (um trecho da chave) e dados da conta: mostre só os valores.
- **MCP (`extensoes/cliente_mcp.py`, `registro.conectar_mcp`)**: cliente escrito à mão para a versão 2026-07-28, sem `initialize`. `Servidor` fala com programas locais (JSON-RPC, uma mensagem por linha) e `ServidorWeb`, por HTTP; só `trocar` muda entre os dois. Na web, não segue redirecionamentos e o agente não inicia o servidor; a chave vem da variável de ambiente nomeada em `Permitido.chave`, só vai por https ou para este computador, e nunca aparece em telas ou erros. `conectar_mcp` acrescenta as ferramentas a `FERRAMENTAS`, `FUNCOES`, `PREVIAS` e `REGRAS`, sempre com o prefixo `mcp__` e a regra `CONFIRMAR`, ou `PERMITIR` se o servidor for `confiavel` (só os feitos pelo usuário, nunca de terceiros); de cada servidor, só entram as ferramentas aceitas em `Permitido`, e os argumentos em `fixos` são preenchidos pelo harness; `limite` troca o tamanho máximo dos resultados; `desconectar_mcp` desfaz. Tudo o que vem do servidor é não confiável: nome, descrição, tamanho e formato são conferidos. Um pedido sem resposta encerra o servidor local, que é reiniciado no pedido seguinte. Os servidores de `servidores_mcp/` não importam nada do projeto. O `siorg_mcp` tem duas entradas, local (`siorg_mcp.py`) e web (`siorg_web.py`, Streamable HTTP, só em 127.0.0.1, não abre sem `SIORG_MCP_CHAVE`): a lógica fica em `siorg.py`, sem MCP, com uma fila porque a API do SIORG só aceita uma consulta por vez; `responder` não sabe como o pedido chegou; entre pedidos, só guarda respostas da API na memória (`GUARDADAS`, uma hora, nunca erros), e nada depende disso nem de arquivos locais. O limite de pedidos (`Limite`) é conferido depois da chave, para que estranhos não o gastem.
- **Skills (`extensoes/skills.py`, pasta `skills/`)**: `resumir_skills` põe nome e descrição no prompt de sistema; `carregar_skill` devolve o texto. As skills são do projeto, não da pasta escolhida em `--pasta`. O nome pedido pelo modelo só é comparado com a lista, nunca vira caminho. Uma skill pode ter textos em `referencias/` e `modelos/` (`ler_arquivo_da_skill`) e programas em `scripts/` (`executar_script`, sempre `CONFIRMAR`). Um script roda fora dos bloqueios de `pasta.resolver`: mantenha o aviso na prévia e nos documentos, `python -I`, o ambiente reduzido a `AMBIENTE` e um único argumento: o arquivo já validado ou um código de 1 a 20 algarismos, nunca texto livre.
- **Instruções (`extensoes/instrucoes.py`, `montar_sistema`)**: monta o prompt de sistema no início de cada conversa: `config.SISTEMA`, skills, lembranças e o `AGENTS.md` da pasta. O `AGENTS.md` é texto não confiável: passa por `resolver`, tem limite de tamanho e nunca deve influenciar `seguranca/permissoes.py`.
- **Memória (`extensoes/memoria.py`)**: lembranças em `config.MEMORIA`, uma por linha, comuns a todas as pastas; entram no prompt de sistema em `montar_sistema`. Só mudam com confirmação que mostre o texto inteiro, porque valem para as conversas seguintes. Preserva as linhas que o usuário escreveu.
- **Lista de tarefas (`ferramentas/tarefas.py`)**: `planejar` recebe a lista inteira, confere e mostra; não guarda estado, porque a lista fica no histórico.
- **Hooks (`seguranca/hooks.py`)**: `executar` chama `rodar_antes` (antes de `autorizar`) e `rodar_depois` (só se a ferramenta deu certo). Um hook "antes" que falha impede a ação; um "depois" que falha só avisa. Recebem cópias dos argumentos e têm tempo limite.
- **Avaliação (`avaliar.py`, `avaliacao/casos.py`)**: cada pergunta roda em um processo próprio, com `medir` trocando configuração, pasta, IBGE, SIORG e confirmação só durante a medição. `rodar` só começa uma pergunta se o teto dela couber no limite. Os casos com `dificil=True` usam `pasta_dificil`, e o gabarito deles é calculado dos dados. As conferências são código, e cada uma precisa de testes com resposta certa e errada. Não rode sem o usuário pedir: gasta créditos.
- **Medidor (`nucleo/uso.py`: `Uso`, `registrar_uso`, `mostrar_painel`, `verificar_orcamento`)**: lê `usage` de cada resposta, imprime o painel e interrompe o loop ao atingir `MAX_CUSTO`. `cost` é um campo do OpenRouter, fora do padrão da OpenAI: sem ele, o custo é estimado com `PRECO_ENTRADA` e `PRECO_SAIDA`, se definidos. `JANELA` precisa ser atualizada junto com `MODELO`.
- **Ferramentas (`ferramentas/registro.py`, `executar`)**: consulta `permissoes.autorizar` e despacha pelo nome em `FUNCOES`. Uma ferramenta nova precisa de três entradas: o esquema em `FERRAMENTAS`, a função em `FUNCOES` e a regra em `permissoes.REGRAS`. Se alterar algo, a regra é `CONFIRMAR` e ela precisa também de uma prévia em `PREVIAS`.
- **Funções das ferramentas**: `ferramentas/leitura.py`, `ferramentas/escrita.py` (também o log, em `registrar`), `ferramentas/lixeira.py`, `ferramentas/comandos.py` e `ferramentas/ibge.py`. `ferramentas/registro.py` só registra e executa.
- **IBGE (`ferramentas/ibge.py`)**: único módulo de ferramentas que acessa a internet. Endereço fixo e UF validada contra uma lista, por isso a consulta dispensa confirmação; uma ferramenta que aceite URL ou texto livre deve usar `CONFIRMAR`, porque poderia enviar o conteúdo dos arquivos para fora. `buscar_municipios` tem cache, para que a prévia e o CSV gravado tenham os mesmos dados. Nos testes, a internet é bloqueada em `conftest.py`.
- **Comandos (`ferramentas/comandos.py`)**: o modelo só escolhe um nome de `COMANDOS`; nunca aceitar argumentos dele nem usar `shell=True`. O comando roda sem `LLM_API_KEY` nem as chaves de servidores MCP no ambiente, porque a saída vai para o modelo, e em sessão própria, para que o tempo limite encerre também os filhos. `rodar` é a parte comum com os scripts das skills.
- **Permissões (`seguranca/permissoes.py`)**: `PERMITIR`, `CONFIRMAR` ou `RECUSAR` por ferramenta. Sem regra, é recusada.

Comportamentos a preservar:

- `pasta.PASTA` é o diretório de trabalho no momento da execução (não o do script), ou o valor de `--pasta`. Use sempre `pasta.PASTA`, nunca `from pasta import PASTA`, que guardaria o valor antigo. `pasta.resolver` concentra os bloqueios, e toda ferramenta que recebe ou percorre caminhos deve passar por ele. Só permite arquivos diretamente em `PASTA`: rejeita subpastas, caminhos que apontem para fora e qualquer componente oculto no caminho; é isso que impede o envio do `.env` ao modelo.
- Exceções da ferramenta voltam para o modelo como texto `Erro: ...`, para que ele possa tentar outra coisa; elas não interrompem o loop.
- A mensagem do assistente é acrescentada com `model_dump(exclude_none=True)` para manter campos específicos do provedor, como o raciocínio.
- O OpenRouter pode devolver um erro do provedor com HTTP 200 e sem `choices`, por isso esse caso é verificado antes de acessar o índice.
- O orçamento é verificado no início de cada pergunta e antes de executar a ferramenta e fazer outra chamada; uma resposta final já paga é sempre entregue. Custo ausente e sem estimativa interrompe o loop.
- O pedido de ferramenta é detectado por `message.tool_calls`, não só por `finish_reason`, porque algumas APIs devolvem `stop`. Com outro `finish_reason` (ex.: `length`), o pedido pode estar cortado e não é executado.
- Pedido e resultados de ferramentas entram juntos no histórico, e um resultado nunca é apagado, só trocado: sem o resultado, o Mistral devolve erro 400, o DeepSeek responde vazio e o Qwen inventa um (veja `docs/01-o-loop.md`).
- Escrita: `preparar_*` valida e calcula o resultado sem gravar; a prévia e a gravação usam a mesma função, para que o usuário aprove o que será gravado. Pedido inválido falha antes de perguntar. Toda alteração acontece dentro de `registrar`, que abre o log (`config.LOG`) primeiro: sem log, não altera.
- Lixeira: nada é excluído de verdade. `apagar_arquivo` move para `PASTA/.lixeira/AAAAMMDD-HHMMSS-micros_nome`, e `restaurar_arquivo` escolhe a versão mais recente pelo nome.
- Todo texto vindo do modelo mostrado na confirmação passa por `visivel`, para que caracteres de controle não disfarcem o conteúdo.
- Uma recusa volta ao modelo como `Recusado: ...`. A confirmação vem só do terminal; sem terminal interativo, a ação é recusada.
- Erros da API são repetidos pelo SDK (`MAX_TENTATIVAS`) e depois viram uma mensagem de uma linha, sem traceback.

## Testes

`testes/conftest.py` isola todos os testes do `config.py` real e do `.env` (chave falsa, endereço local, limites fixos). Fixtures principais: `pasta` (arquivos, links e segredos para testar bloqueios), `chamar` (executa uma ferramenta como o modelo pediria) e `criar_resposta` (monta respostas da API). Um teste exige que toda ferramenta tenha esquema, função e regra; ao criar uma, inclua também os casos de recusa.

## Convenções

Identificadores, comentários, prompts e saída são em português.

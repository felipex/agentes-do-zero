# Plano

O que já foi feito e o que vem a seguir. Uma etapa por vez, na ordem da lista. Para saber como o projeto funciona hoje, veja o [README](README.md).

## A fazer

Funcionalidades novas estão em pausa desde 28/12/2026. O trabalho agora é organizar o código e as explicações para facilitar o estudo. A exceção foi a skill `conferir-planilha`, com script próprio, a pedido do usuário. A primeira versão do guia está completa, com 16 capítulos (veja `docs/README.md`). Falta:

1. a revisão geral do guia com o usuário;
2. rever os comentários do código, para que expliquem o porquê e apontem para o capítulo certo.

**Ideia guardada:** um filtro em `listar_municipios` ("começa com", "termina com", "contém"). Na avaliação, os três modelos erraram ao filtrar uma lista de 184 nomes sem essa ajuda.

**Ideia guardada:** a mesma tarefa em três modos, para comparar ferramenta, skill com script e MCP e explicar a diferença a outras pessoas. A tarefa é achar um órgão pelo código, no SIORG. As três versões devem usar a mesma função de consulta, a de `servidores_mcp/siorg.py`, para que só mude o lugar do código. Comparar: arquivos criados, tokens, chamadas, tempo, confirmações e o que acontece quando algo falha. Na apresentação, mostrar primeiro a demonstração e depois a tabela do capítulo 10.

**Fica para outro projeto:** vários agentes trabalhando juntos, busca em documentos por significado (RAG), isolamento em contêiner e publicar o `siorg_mcp` na internet.

**Cuidado comum a rules, skills e MCP:** elas trazem texto de fora para o prompt, e esse texto pode ser malicioso. Nenhuma pode mudar permissões: as regras continuam no código.

## Feito

Etapas anteriores às issues. As seguintes ficam registradas nas [issues fechadas](https://github.com/felipex/agentes-do-zero/issues?q=is%3Aissue+is%3Aclosed).

- [x] Mostrar tokens e custo a cada chamada (mini dashboard)
- [x] Limitar o gasto por sessão
- [x] Escolher a função pelo nome, para aceitar mais de uma ferramenta
- [x] Implementar os guardrails: permissões por ferramenta e confirmação do usuário
- [x] Testar as ferramentas, os guardrails e o loop sem chamar a API
- [x] Buscar texto nos arquivos
- [x] Manter uma conversa com várias perguntas e controlar o tamanho do contexto
- [x] Criar e editar arquivos, com registro em log
- [x] Consultar os municípios no IBGE e gravá-los em CSV
- [x] Apagar arquivos, usando a lixeira
- [x] Executar comandos permitidos

# Plano

O que já foi feito e o que vem a seguir. Uma etapa por vez, na ordem da lista. Para saber como o projeto funciona hoje, veja o [README](README.md).

## A fazer

Funcionalidades novas estão em pausa desde 28/12/2026. O trabalho agora é organizar o código e as explicações para facilitar o estudo. As exceções, a pedido do usuário, foram a skill `conferir-planilha`, com script próprio, e a comparação da mesma tarefa em três modos. A primeira versão do guia está completa, com 17 capítulos (veja `docs/README.md`). Falta:

1. a revisão geral do guia com o usuário;
2. rever os comentários do código, para que expliquem o porquê e apontem para o capítulo certo.

**Ideia guardada:** um filtro em `listar_municipios` ("começa com", "termina com", "contém"). Na avaliação, os três modelos erraram ao filtrar uma lista de 184 nomes sem essa ajuda.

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

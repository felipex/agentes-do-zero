# Plano

O que já foi feito e o que vem a seguir. Uma etapa por vez, na ordem da lista. Para saber como o projeto funciona hoje, veja o [README](README.md).

## A fazer

Os detalhes, as tarefas e o critério de pronto de cada etapa estão nas [issues do GitHub](https://github.com/felipex/agentes-do-zero/issues). Aqui fica só a ordem:

1. [#4](https://github.com/felipex/agentes-do-zero/issues/4) Avaliar o agente e comparar modelos
2. [#8](https://github.com/felipex/agentes-do-zero/issues/8) Resumo: trocar o histórico antigo por um resumo
3. [#9](https://github.com/felipex/agentes-do-zero/issues/9) Memória: lembrar fatos entre conversas
4. [#10](https://github.com/felipex/agentes-do-zero/issues/10) Planejamento: lista de tarefas em trabalhos longos
5. [#11](https://github.com/felipex/agentes-do-zero/issues/11) Hooks: rodar algo antes ou depois de uma ferramenta
6. [#5](https://github.com/felipex/agentes-do-zero/issues/5) Mostrar a resposta aos poucos (streaming)
7. [#6](https://github.com/felipex/agentes-do-zero/issues/6) Salvar e retomar conversas
8. [#7](https://github.com/felipex/agentes-do-zero/issues/7) Mostrar o gasto e o limite da chave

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

# Plano

O que já foi feito e o que vem a seguir. Uma etapa por vez, na ordem da lista. Para saber como o projeto funciona hoje, veja o [README](README.md).

## A fazer

### 1. Rules

Ler instruções do projeto de um arquivo e incluí-las no prompt de sistema.

- [ ] Ler o `AGENTS.md` da pasta escolhida, com limite de tamanho, porque ele é cobrado em toda chamada
- [ ] Avisar o usuário quando um `AGENTS.md` for carregado

### 2. Skills

Instruções para tarefas específicas, carregadas só quando forem necessárias.

- [ ] Uma pasta `skills/` no projeto, com um `SKILL.md` para cada skill
- [ ] Incluir só o nome e a descrição de cada uma no prompt de sistema
- [ ] Ferramenta `carregar_skill`, que devolve o texto completo
- [ ] Primeiro exemplo: gerar o relatório de municípios com as ferramentas do IBGE

### 3. MCP

Usar ferramentas de servidores externos.

- [ ] Cliente mínimo escrito à mão, para servidores locais (entrada e saída padrão)
- [ ] Lista de servidores permitidos, definida pelo usuário
- [ ] Toda ferramenta de MCP começa com a regra `CONFIRMAR`
- [ ] Depois, avaliar o SDK oficial

### Cuidado comum às três

Elas trazem texto de fora para o prompt, e esse texto pode ser malicioso. Nenhuma pode mudar permissões: as regras continuam no código. Um servidor MCP é um programa rodando na máquina, fora dos bloqueios de `pasta.py`.

### Depois

- [ ] Avaliar o agente: perguntas com respostas conhecidas, para comparar modelos por acerto, custo e passos
- [ ] Mostrar a resposta aos poucos (streaming)
- [ ] Salvar e retomar conversas
- [ ] `consultar_chave()`: mostrar o gasto e o limite restante da chave (`GET /api/v1/key`)

## Feito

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

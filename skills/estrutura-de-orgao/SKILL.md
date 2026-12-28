---
description: Responde perguntas sobre a hierarquia de um órgão do governo federal no SIORG - unidades ligadas a outra, caminho até o topo, níveis e contagens
---

# Estrutura de órgão

Uma única consulta traz o órgão inteiro, e quase toda pergunta se responde com ela.

1. Descubra o código do órgão. Se o usuário não informou, pergunte e pare aqui: não há busca por nome.
2. Chame `mcp__siorg_mcp__listar_unidades` uma única vez, com o código do órgão. Cada linha traz `código | código da unidade superior | sigla - nome`.
3. Ache na lista a unidade da pergunta e guarde o código dela, que é a primeira coluna.
4. Responda só com a lista:
   - **Ligadas diretamente a ela:** as linhas em que a segunda coluna é esse código. Elas estão juntas na lista.
   - **Em todos os níveis:** repita o passo anterior com o código de cada unidade encontrada, até não achar mais nenhuma.
   - **Caminho até o topo:** pegue o código da segunda coluna, ache a linha dele e repita. O topo é o próprio órgão, a única unidade cuja superior não está na lista.
5. Na resposta, mostre sigla e nome de cada unidade e diga quantas são.

Não chame `consultar_unidade` para unidades que estão na lista: o nome já está nela. Não consulte nada acima do órgão, a menos que o usuário peça.

Se houver mais de uma unidade com a sigla ou o nome citado, mostre as opções e pergunte qual é. Se a ferramenta não existir ou não responder, diga ao usuário para abrir o servidor `siorg_mcp` e não responda de memória.

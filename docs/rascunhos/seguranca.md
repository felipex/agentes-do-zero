# Rascunho: segurança

O que sobrou do antigo capítulo sobre segurança. O resto foi para os capítulos [3](../03-primeiros-guardrails.md), [6](../06-criar-e-editar.md), [7](../07-internet.md) e [8](../08-apagar-e-rodar-comandos.md).

**Para o capítulo 10 (cliente MCP).** Servidores MCP de terceiros são programas de outra pessoa. Eles não passam por `resolver`. Só acrescente os que você confia.

**Para o capítulo 14 (hooks).** Hook que falha impede a ação. A visão completa das camadas:

## As camadas

Cada pedido passa por estas barreiras, nesta ordem:

| Camada | Pergunta | Onde |
| --- | --- | --- |
| Lista de ferramentas | Isso existe? | `FUNCOES` |
| Hooks "antes" | Alguma regra minha proíbe? | `seguranca/hooks.py` |
| Permissão | Pode rodar, precisa perguntar ou é recusado? | `REGRAS` |
| Validação | O pedido faz sentido? O caminho é permitido? | a própria ferramenta, com `resolver` |
| Confirmação | O usuário concorda com **exatamente isto**? | `confirmar`, com a prévia |
| Lixeira e log | Dá para desfazer? Dá para saber o que houve? | `ferramentas/lixeira.py`, `registrar` |

Nas ações que pedem confirmação, a validação acontece ao montar a prévia. Por isso, um pedido inválido falha antes de incomodar você.

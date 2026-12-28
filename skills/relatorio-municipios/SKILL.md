---
description: Gera um relatório com a quantidade de municípios por estado e um CSV com os nomes, usando dados do IBGE
---

# Relatório de municípios

1. Descubra as UFs. Use as que o usuário citou; se não citou, leia o `estados.csv` da pasta; se ele não existir, pergunte e pare aqui.
2. Chame `salvar_municipios_csv` uma única vez, com todas as UFs e o nome `municipios.csv`. O resultado já traz o total de cada estado.
   - Não chame `listar_municipios` nem leia o CSV depois: os nomes encheriam o contexto sem necessidade.
3. Chame `criar_arquivo` com o nome `relatorio.md`, seguindo o modelo abaixo. Ordene os estados do maior para o menor número de municípios e use só os números devolvidos no passo 2.
4. Responda em até três frases: os arquivos criados, o total geral e o estado com mais municípios.

Se um arquivo já existir, pergunte ao usuário que outro nome usar. Se ele recusar uma ação, pare e diga o que ficou pronto.

## Modelo do relatório

```
# Municípios por estado

| UF | Municípios |
| --- | --- |
| XX | 0 |

**Total:** 0 municípios em 0 estados.

Fonte: API de localidades do IBGE. Lista completa em `municipios.csv`.
```

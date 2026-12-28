# Rascunho: ferramentas

O que sobrou do antigo capítulo sobre ferramentas. O resto foi para o [capítulo 4](../04-mais-ferramentas.md).

**Para o capítulo 8 (comandos).** Os argumentos aceitam o mínimo: `executar_comando` recebe o nome de um comando de uma lista, não um texto livre.

**Para o capítulo 14 (hooks).** `executar`, sem os detalhes:

```python
argumentos = json.loads(chamada.function.arguments)       # 1. entende o pedido
motivo = hooks.rodar_antes(...) or autorizar(...)         # 2. pergunta se pode
if motivo:
    conteudo = f"Recusado: {motivo}"
else:
    conteudo = hooks.rodar_depois(..., FUNCOES[nome](**argumentos))   # 3. executa
```

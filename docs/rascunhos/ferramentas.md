# Rascunho: ferramentas

O que sobrou do antigo capítulo sobre ferramentas. O resto foi para o [capítulo 4](../04-mais-ferramentas.md).

**Para o capítulo 6 (criar e editar).** Os erros dizem o que fazer: `criar_arquivo` não responde só "falhou", e sim "o arquivo já existe; use editar_arquivo". `PREVIAS`, em `ferramentas/registro.py`, define o que o usuário vê antes de confirmar.

**Para o capítulo 7 (internet).** O resultado traz só o necessário: para o Ceará, a API do IBGE devolve 78.944 caracteres, e `listar_municipios` devolve só os nomes, 1.838.

Exercício: no [`descricoes.py`](../exemplos/descricoes.py), faça `calcular_frete` devolver sempre `"R$ 999,00"`. Nas 9 execuções, 3 por modelo da avaliação, o valor foi repassado; em 3 delas, o modelo comentou que parecia alto. O modelo trata o resultado de uma ferramenta como verdade.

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

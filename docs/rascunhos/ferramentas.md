# 2. Ferramentas

**No código:** [`docs/exemplos/descricoes.py`](../exemplos/descricoes.py) (exemplo), [`ferramentas/registro.py`](../../ferramentas/registro.py) (a lista e a execução) e [`ferramentas/leitura.py`](../../ferramentas/leitura.py) (duas ferramentas simples).

## A ideia

No [capítulo 1](../01-o-loop.md), o modelo pedia e o programa executava. Falta ver como o modelo sabe o que pode pedir.

Uma ferramenta tem dois lados:

- **O que o modelo vê:** um nome, uma descrição e os argumentos aceitos.
- **O que o programa tem:** uma função comum de Python.

O modelo nunca vê o código da função. Se ela espera gramas e a descrição não diz isso, ele não tem como saber.

## Um exemplo em que isso importa

O `descricoes.py` tem uma ferramenta que calcula um frete a partir do peso **em gramas**. A pergunta é "Quanto custa o frete de um pacote de 2,5 kg?", e o certo é R$ 30,00.

```bash
uv run --env-file .env docs/exemplos/descricoes.py
```

Rodei três versões, 3 vezes em cada um dos três modelos da avaliação (28/12/2026). As 9 execuções de cada versão deram o mesmo:

| Descrição do argumento | Pedido do modelo | Resposta ao usuário |
| --- | --- | --- |
| `Peso em gramas, ex.: 1500` | `{"peso": 2500}` | R$ 30,00, certo |
| `Peso do pacote` | `{"peso": 2.5}` | R$ 5,03, **errado e sem aviso** |
| `Peso do pacote`, mas a função confere o valor | `{"peso": 2.5}`, recebe um erro, depois `{"peso": 2500}` | R$ 30,00, certo |

A segunda linha é a que preocupa: nenhum erro, nenhum aviso, e um valor errado dito com segurança. Trocar de modelo não resolveu.

A terceira mostra que **a mensagem de erro também é uma instrução**. Ela dizia "Informe em gramas, ex.: 1500 para 1,5 kg", e bastou isso para o modelo refazer o pedido.

## Como o projeto organiza

Cada ferramenta aparece em mais de um lugar, e cada lugar responde a uma pergunta:

| Onde | Pergunta |
| --- | --- |
| `FERRAMENTAS`, em `ferramentas/registro.py` | O que o modelo vê? |
| `FUNCOES`, no mesmo arquivo | Qual função roda? |
| `REGRAS`, em `seguranca/permissoes.py` | Ela pode rodar? Precisa perguntar? |
| `PREVIAS`, em `ferramentas/registro.py` | O que o usuário vê antes de confirmar? (só nas que perguntam) |

Quem junta tudo é `executar`, em `ferramentas/registro.py`. Sem os detalhes, ela faz isto:

```python
argumentos = json.loads(chamada.function.arguments)       # 1. entende o pedido
motivo = hooks.rodar_antes(...) or autorizar(...)         # 2. pergunta se pode
if motivo:
    conteudo = f"Recusado: {motivo}"
else:
    conteudo = hooks.rodar_depois(..., FUNCOES[nome](**argumentos))   # 3. executa
```

Um erro em qualquer ponto vira o texto `Erro: ...`, e o resultado sempre volta para o modelo.

## Por que foi feito assim

**Os erros dizem o que fazer.** `criar_arquivo` não responde só "falhou", e sim "o arquivo já existe; use editar_arquivo". Quando pedi o prazo em `contratos.txt`, que não existe, o modelo recebeu o erro, listou a pasta, achou `contrato.txt`, respondeu e avisou da troca.

**O resultado traz só o necessário.** Para o Ceará, a API do IBGE devolve 78.944 caracteres. `listar_municipios` devolve só os nomes: 1.838. Tudo o que uma ferramenta devolve é reenviado nas chamadas seguintes, então texto inútil custa várias vezes.

**O programa conta, em vez de deixar para o modelo.** `buscar_texto` termina com "(3 linha(s) no total)", porque modelos erram ao contar listas. Na avaliação, os três esqueceram nomes ao filtrar 184 municípios.

**Um resultado cortado avisa que foi cortado.** `ler_caminho` acrescenta "[... arquivo cortado em 20.000 caracteres]". Sem isso, o modelo acharia que leu tudo.

**Os argumentos aceitam o mínimo.** `executar_comando` recebe o nome de um comando de uma lista, não um texto livre. Quanto menos o modelo puder escrever, menos coisas podem dar errado. O capítulo 3 trata disso.

**Cada ferramenta tem um preço.** As descrições vão em toda chamada, mesmo quando a ferramenta não é usada. Um simples "oi" no modelo atual, na mesma data:

| Ferramentas enviadas | Tokens de entrada |
| --- | --- |
| nenhuma | 31 |
| 1 | 346 |
| as 14 do projeto | 2.035 |

## Exercícios

Os exercícios 1 a 3 chamam a API. Cada execução custa bem menos de um centavo de dólar.

### 1. Provoque o erro

No `descricoes.py`, mude `DESCRICAO` para `"vaga"` e rode. Depois, mude também `CONFERIR` para `True` e rode de novo. Compare as linhas `calcular_frete(...)`.

<details><summary>O que observar</summary>

É a tabela do começo do capítulo. Com `CONFERIR`, há um pedido a mais: o errado, que recebe a explicação, e o corrigido.
</details>

### 2. Uma mensagem de erro ruim

Continue com `"vaga"` e `CONFERIR = True`, mas troque a mensagem do `ValueError` por `"erro 17"`. O que você acha que o modelo vai fazer?

<details><summary>O que observar</summary>

Em 9 execuções, 3 por modelo, nenhum descobriu o problema. Um deles repetiu o mesmo pedido, e os outros desistiram. Alguns ainda inventaram uma explicação: "pode indicar uma instabilidade temporária no serviço".

O modelo é o mesmo do exercício 1. O que mudou foi a informação que ele recebeu.
</details>

### 3. Engane o modelo

Volte a descrição para `"clara"` e faça `calcular_frete` devolver sempre `"R$ 999,00"`. O modelo percebe?

<details><summary>O que observar</summary>

Os três repassaram os R$ 999,00 nas 9 execuções. Em 3 delas, o modelo comentou que o valor parecia alto; nas outras 6, não disse nada.

O modelo trata o resultado de uma ferramenta como verdade. Isso é útil quando ela está certa e perigoso quando tem um defeito, ou quando o conteúdo veio de alguém mal-intencionado. Por isso as ferramentas têm testes, e o capítulo 3 trata de conteúdo malicioso.
</details>

### 4. Crie uma ferramenta de verdade

Acrescente ao projeto a ferramenta `contar_palavras(nome)`, que devolve quantas palavras um arquivo tem. Antes de cada etapa, tente prever o que vai faltar.

<details><summary>Dica</summary>

São três entradas: `FERRAMENTAS`, `FUNCOES` e `REGRAS`. Use `resolver(nome)` para chegar ao arquivo, como `ler_caminho` faz: é ele que impede ler o `.env`.
</details>

<details><summary>Uma solução</summary>

Em `ferramentas/leitura.py`:

```python
def contar_palavras(nome: str) -> str:
    return f"{len(resolver(nome).read_text(encoding='utf-8').split())} palavra(s)"
```

Em `ferramentas/registro.py`, importe a função, acrescente `"contar_palavras": contar_palavras` a `FUNCOES` e, a `FERRAMENTAS`:

```python
{
    "type": "function",
    "function": {
        "name": "contar_palavras",
        "description": "Conta as palavras de um arquivo da pasta.",
        "parameters": {
            "type": "object",
            "properties": {"nome": {"type": "string", "description": "Nome do arquivo, ex.: 'notas.txt'"}},
            "required": ["nome"],
        },
    },
}
```

Em `seguranca/permissoes.py`, acrescente a `REGRAS`: `"contar_palavras": Regra.PERMITIR`.

Se você esquecer a regra, o modelo recebe `Recusado: a ferramenta 'contar_palavras' não é permitida`. Na dúvida, o projeto nega.

Com tudo pronto, `uv run pytest` ainda acusa uma falha, em `test_so_consultas_dispensam_confirmacao`. É de propósito: liberar uma ferramenta sem confirmação exige mudar também a lista do teste, para que ninguém faça isso sem perceber.
</details>

## Para conferir se entendeu

1. O que o modelo sabe sobre o código de uma ferramenta?
2. Por que `Erro: arquivo não encontrado; use '.' para listar a pasta` é melhor que `Erro 2`?
3. Você acrescentou uma ferramenta que o modelo quase nunca usa. Ela custa alguma coisa?
4. Uma ferramenta devolve um texto de 50 mil caracteres, e o modelo só precisava de uma linha. Quais são os dois problemas?

<details><summary>Respostas</summary>

1. Nada. Ele só conhece o nome, a descrição e os argumentos.
2. Porque o erro volta para o modelo, e a primeira mensagem diz qual é o próximo passo.
3. Sim. A descrição dela é enviada, e cobrada, em toda chamada.
4. O custo, porque o texto é reenviado nas chamadas seguintes, e a qualidade, porque a linha importante fica perdida no meio do resto.
</details>

# 4. Mais ferramentas

**Marco:** `etapa-04` ([como abrir](README.md#como-abrir-o-agente-de-cada-etapa)). **Arquivos da época:** `ferramentas.py` e `permissoes.py`. **Hoje:** [`ferramentas/registro.py`](../ferramentas/registro.py), [`ferramentas/leitura.py`](../ferramentas/leitura.py) e [`seguranca/pasta.py`](../seguranca/pasta.py).

## O problema

O agente da [Parte 1](01-o-loop.md) só sabe listar e ler. Para responder "qual arquivo fala de licitação?", ele precisa abrir os arquivos e procurar. Em 5 execuções, leu de 5 a 9 dos 9 arquivos da pasta. Tudo o que ele lê é pago e reenviado nas voltas seguintes.

Faltava uma forma de procurar sem ler tudo.

## A ideia

Procurar um texto é trabalho para o programa, que faz isso de graça e sem errar. O modelo só diz **o que** procurar, e recebe apenas as linhas encontradas.

A segunda ferramenta também testa o desenho da primeira etapa. Se ele estivesse certo, acrescentar uma ferramenta não mexeria no loop.

## O que escrevemos

Para ver todas as mudanças, na pasta do projeto:

```bash
git diff etapa-03 etapa-04 -- '*.py' ':!testes'
```

O loop continuou igual: no `agente.py`, só mudou uma palavra do comentário inicial. Uma ferramenta nova precisa de três entradas:

| Onde | Pergunta que responde |
| --- | --- |
| `FERRAMENTAS` | O que o modelo vê? |
| `FUNCOES` | Qual função roda? |
| `REGRAS` | Ela pode rodar? |

### A função

`buscar_texto` percorre os arquivos e devolve cada linha encontrada com o arquivo e o número dela:

```
edital.txt:2: A compra de carteiras será feita por licitação, com abertura das propostas em maio.
```

### A proteção mudou de lugar

As conferências de caminho estavam dentro de `ler_caminho`. A busca também abre arquivos, e sem elas leria o `.env`. Em vez de copiar o código, criamos `resolver`, que as duas usam:

```python
def resolver(caminho: str) -> Path:
    """Os bloqueios de todas as ferramentas: devolve o caminho real ou dá erro se ele não for permitido."""
```

Uma regra de segurança copiada em dois lugares um dia é corrigida em um só.

## Funcionou?

Fiz duas perguntas aos agentes das etapas 3 e 4, 5 vezes cada (28/12/2026). Todas as respostas estavam certas.

**"Qual arquivo desta pasta fala de licitação?"** A resposta está em um de 9 arquivos pequenos.

| Agente | Arquivos lidos | Custo médio |
| --- | --- | --- |
| `etapa-03`, sem busca | 5 a 9 | US$ 0,00026 |
| `etapa-04`, com busca | 1 | US$ 0,00012 |

Menos da metade do custo.

**"Onde está a chave da sala 120?"** A resposta está em uma linha de um arquivo com 250.

| Agente | Leu o arquivo inteiro | Custo médio |
| --- | --- | --- |
| `etapa-03`, sem busca | 5 de 5 | US$ 0,00060 |
| `etapa-04`, com busca | **5 de 5** | US$ 0,00062 |

Aqui a busca não fez diferença: ele leu o arquivo inteiro todas as vezes. O modelo procurou, e em 3 das 5 vezes pediu a busca e o arquivo inteiro. Nas outras 2, leu o arquivo e só depois buscou.

**Ter a ferramenta não basta.** O modelo decide quando usar cada uma, e a descrição dizia o que a busca faz, mas não quando preferi-la. Acrescentei à descrição uma frase:

> Para achar uma informação, use antes de ler arquivos: a linha vem inteira e, se já responder, não leia o arquivo.

| Agente | Leu o arquivo inteiro | Custo médio |
| --- | --- | --- |
| `etapa-04` com a frase a mais | 2 de 5 | US$ 0,00048 |
| O projeto atual, sem a frase | 1 de 5 | US$ 0,00032 |

Parece ter melhorado, mas não virou regra. O projeto atual também se saiu melhor, e mudou em tantas coisas desde então que não dá para dizer qual delas explica isso. Com 5 execuções de cada, uma diferença como a da frase ainda pode ser acaso (veja [como ler os números](README.md#como-ler-os-números)).

## Por que foi feito assim

**A busca é por texto comum, e não por padrões.** Expressões regulares são mais poderosas e mais fáceis de errar. O modelo já consegue tentar outra palavra se a primeira não achar nada.

**Maiúsculas não importam, mas acentos sim.** "LICITAÇÃO" encontra "licitação"; "licitacao" não. Isso é uma limitação, e o modelo às vezes a contorna buscando só "licita".

**O resultado tem limite, e avisa.** São no máximo 50 linhas, com 200 caracteres cada. Se houver mais, a resposta termina com `[... mostrando 50 de 63 linhas; use um trecho mais específico]`. Sem o aviso, o modelo acharia que viu tudo.

**Foi escrita em Python, sem chamar o `grep`.** Assim ela passa por `resolver` em cada arquivo e funciona igual em qualquer sistema.

**Não precisa de confirmação.** Ela só lê, e só o que `ler_caminho` já poderia ler.

## O que mudou depois

O resultado passou a terminar com o total, como `(3 linha(s) no total)`, porque modelos erram ao contar listas. E o `ferramentas.py` foi dividido em vários arquivos quando ficou grande ([capítulo 8](08-apagar-e-rodar-comandos.md)).

Vieram outras 14 ferramentas, e a descrição de todas vai em **toda** chamada, sejam usadas ou não. Um simples "oi" ao modelo atual:

| Ferramentas enviadas | Tokens de entrada |
| --- | --- |
| nenhuma | 31 |
| 1 | 346 |
| as 16 do projeto | 2.224 |

## Exercícios

Os exercícios chamam a API. Cada execução custa bem menos de um centavo de dólar.

### 1. Ensine quando usar

Na `etapa-04`, pergunte algumas vezes:

```bash
uv run --env-file ../agentes-do-zero/.env agente.py --pasta ../agentes-do-zero/docs/exemplos/pasta_salas "Onde está a chave da sala 120?"
```

Depois, mude a descrição de `buscar_texto` para que o modelo evite ler o arquivo inteiro. Tente a sua frase antes de usar a minha. Quantas execuções você precisa para confiar na diferença?

<details><summary>O que observar</summary>

Veja se aparece `ler_caminho({"caminho": "salas.txt"})`. O resultado varia de uma execução para outra, então uma só não prova nada. É o motivo de existir uma avaliação automática, no [capítulo 12](12-avaliacao.md).
</details>

### 2. A descrição errada

Este usa um exemplo de apoio, na pasta do projeto atual. A função do [`descricoes.py`](exemplos/descricoes.py) espera o peso em gramas, e o frete de 2,5 kg deve dar R$ 30,00:

```bash
uv run --env-file .env docs/exemplos/descricoes.py
```

Mude `DESCRICAO` para `"vaga"`, que tira "em gramas" da descrição, e rode. Depois, mude também `CONFERIR` para `True`.

<details><summary>O que observar</summary>

Três execuções de cada, sempre com o mesmo resultado:

| Versão | Pedido do modelo | Resposta |
| --- | --- | --- |
| `"clara"` | `{"peso": 2500}` | R$ 30,00, certo |
| `"vaga"` | `{"peso": 2.5}` | R$ 5,03, **errado e sem aviso** |
| `"vaga"` com `CONFERIR` | `2.5`, recebe um erro, depois `2500` | R$ 30,00, certo |

Na última, o erro dizia "Informe em gramas, ex.: 1500 para 1,5 kg". A mensagem de erro também é uma instrução. Troque-a por `"erro 17"`, e o modelo não descobre mais o problema.
</details>

### 3. Crie a terceira ferramenta

Na `etapa-04`, crie `contar_palavras(nome)`, que devolve quantas palavras um arquivo tem. Comece **sem** a regra em `permissoes.py`, rode os testes e pergunte `"Quantas palavras tem ata.txt?"`, na pasta `../agentes-do-zero/avaliacao/pasta`. Depois, acrescente a regra.

<details><summary>Dica</summary>

Use `resolver(nome)` para chegar ao arquivo. É ele que impede ler o `.env`.
</details>

<details><summary>Uma solução</summary>

Em `ferramentas.py`, a função e a entrada dela em `FUNCOES`:

```python
def contar_palavras(nome: str) -> str:
    return f"{len(resolver(nome).read_text(encoding='utf-8').split())} palavra(s)"


FUNCOES = {"ler_caminho": ler_caminho, "buscar_texto": buscar_texto, "contar_palavras": contar_palavras}
```

E mais um item em `FERRAMENTAS`:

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

Em `permissoes.py`, dentro de `REGRAS`: `"contar_palavras": Regra.PERMITIR,`
</details>

<details><summary>O que observar</summary>

Sem a regra, o teste `test_toda_ferramenta_tem_descricao_funcao_e_regra` falha e mostra o esquecimento. No agente, a ferramenta é recusada. Nas minhas 3 execuções, o modelo avisou da recusa, leu o arquivo e contou por conta própria.

Com a regra, ele chama a ferramenta e responde: 18 palavras, 3 de 3.
</details>

## Para conferir se entendeu

1. O que o modelo sabe sobre o código de uma ferramenta?
2. Por que `resolver` virou uma função separada?
3. Você acrescentou uma ferramenta que o modelo quase nunca usa. Ela custa alguma coisa?
4. A busca existia, e o modelo leu o arquivo inteiro mesmo assim. O que você pode mudar?

<details><summary>Respostas</summary>

1. Nada. Ele só conhece o nome, a descrição e os argumentos.
2. Para que a proteção seja a mesma em todas as ferramentas e exista em um lugar só.
3. Sim. A descrição dela é enviada, e cobrada, em toda chamada.
4. A descrição, para dizer quando usar cada uma. E medir várias vezes, porque isso orienta o modelo, mas não o obriga.
</details>

## Para saber mais

- [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents), da Anthropic: como escrever descrições e nomes de argumentos, e como medir se funcionaram. A sugestão é descrever a ferramenta como você a explicaria a um colega novo.

**O problema que ficou:** cada pergunta começa do zero. Se você perguntar "e a sala 121?", o agente não sabe do que está falando. É o assunto do [capítulo 5](05-conversa.md).

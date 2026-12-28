"""O registro das ferramentas: o que o modelo vê (descrição), qual função roda e como ela é executada."""
import json

from comandos import COMANDOS, executar_comando, mostrar_comando
from escrita import (criar_arquivo, editar_arquivo, mostrar_csv, mostrar_diferenca, preparar_criacao, preparar_edicao,
                     salvar_municipios_csv)
from ibge import UFS, listar_municipios
from leitura import buscar_texto, ler_caminho
from lixeira import apagar_arquivo, mostrar_exclusao, mostrar_restauracao, restaurar_arquivo
from permissoes import autorizar, visivel
from skills import carregar_skill

FERRAMENTAS = [{
    "type": "function",
    "function": {
        "name": "ler_caminho",
        "description": "Use '.' para listar os arquivos da pasta. Com o nome de um arquivo, devolve o texto. "
                       "Não acessa subpastas nem arquivos ocultos.",
        "parameters": {
            "type": "object",
            "properties": {"caminho": {"type": "string", "description": "'.' ou o nome de um arquivo, ex.: 'app.py'"}},
            "required": ["caminho"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "buscar_texto",
        "description": "Procura um trecho em todos os arquivos da pasta, sem diferenciar maiúsculas de minúsculas. "
                       "Devolve arquivo:linha: conteúdo. Não acessa subpastas nem arquivos ocultos.",
        "parameters": {
            "type": "object",
            "properties": {"texto": {"type": "string", "description": "Trecho literal de uma linha (não é regex)"}},
            "required": ["texto"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "criar_arquivo",
        "description": "Cria um arquivo de texto novo na pasta. Falha se ele já existir. O usuário precisa confirmar.",
        "parameters": {
            "type": "object",
            "properties": {
                "nome": {"type": "string", "description": "Nome do arquivo, sem subpastas, ex.: 'notas.txt'"},
                "conteudo": {"type": "string", "description": "Conteúdo completo do arquivo"},
            },
            "required": ["nome", "conteudo"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "editar_arquivo",
        "description": "Troca um trecho de um arquivo da pasta por outro. O usuário precisa confirmar. "
                       "Leia o arquivo antes, para copiar o trecho exato.",
        "parameters": {
            "type": "object",
            "properties": {
                "nome": {"type": "string", "description": "Nome do arquivo"},
                "trecho": {"type": "string", "description": "Texto exato a trocar. Deve aparecer uma única vez; "
                                                            "inclua linhas vizinhas se precisar"},
                "novo": {"type": "string", "description": "Texto que entra no lugar. Vazio remove o trecho"},
            },
            "required": ["nome", "trecho", "novo"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "listar_municipios",
        "description": "Consulta o IBGE e devolve o total e os nomes de todos os municípios (cidades) de um estado.",
        "parameters": {
            "type": "object",
            "properties": {"uf": {"type": "string", "enum": list(UFS), "description": "Sigla do estado, ex.: 'CE'"}},
            "required": ["uf"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "salvar_municipios_csv",
        "description": "Consulta o IBGE e grava um CSV novo (colunas uf,municipio) com todos os municípios dos estados "
                       "pedidos. Prefira esta ferramenta a criar_arquivo para isso. O usuário precisa confirmar.",
        "parameters": {
            "type": "object",
            "properties": {
                "ufs": {"type": "array", "items": {"type": "string", "enum": list(UFS)},
                        "description": "Siglas dos estados, ex.: ['CE', 'BA']"},
                "nome": {"type": "string", "description": "Nome do arquivo, terminado em .csv"},
            },
            "required": ["ufs", "nome"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "apagar_arquivo",
        "description": "Move um arquivo da pasta para a lixeira. O usuário precisa confirmar.",
        "parameters": {
            "type": "object",
            "properties": {"nome": {"type": "string", "description": "Nome do arquivo"}},
            "required": ["nome"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "restaurar_arquivo",
        "description": "Traz de volta da lixeira a versão mais recente de um arquivo apagado. Falha se já existir um "
                       "arquivo com esse nome. O usuário precisa confirmar.",
        "parameters": {
            "type": "object",
            "properties": {"nome": {"type": "string", "description": "Nome que o arquivo tinha"}},
            "required": ["nome"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "executar_comando",
        "description": "Roda um comando pronto na pasta e devolve o código de saída e o texto. Não aceita outros "
                       "comandos nem argumentos. O usuário precisa confirmar. Disponíveis: "
                       + "; ".join(f"{nome}: {comando.descricao}" for nome, comando in COMANDOS.items()),
        "parameters": {
            "type": "object",
            "properties": {"nome": {"type": "string", "enum": list(COMANDOS), "description": "Nome do comando"}},
            "required": ["nome"],
        },
    },
}, {
    "type": "function",
    "function": {
        "name": "carregar_skill",
        "description": "Devolve as instruções completas de uma das skills listadas no início da conversa.",
        "parameters": {
            "type": "object",
            "properties": {"nome": {"type": "string", "description": "Nome da skill"}},
            "required": ["nome"],
        },
    },
}]

# Nome que o modelo usa -> função. A regra de cada uma fica em permissoes.py.
FUNCOES = {"ler_caminho": ler_caminho, "buscar_texto": buscar_texto,
           "criar_arquivo": criar_arquivo, "editar_arquivo": editar_arquivo,
           "listar_municipios": listar_municipios, "salvar_municipios_csv": salvar_municipios_csv,
           "apagar_arquivo": apagar_arquivo, "restaurar_arquivo": restaurar_arquivo,
           "executar_comando": executar_comando, "carregar_skill": carregar_skill}

# O que o usuário vê antes de confirmar. Um pedido inválido dá erro aqui, sem incomodar o usuário.
PREVIAS = {"criar_arquivo": lambda **args: mostrar_diferenca(*preparar_criacao(**args)),
           "editar_arquivo": lambda **args: mostrar_diferenca(*preparar_edicao(**args)),
           "salvar_municipios_csv": mostrar_csv,
           "apagar_arquivo": mostrar_exclusao, "restaurar_arquivo": mostrar_restauracao,
           "executar_comando": mostrar_comando}


def executar(chamada) -> dict:
    """Roda a ferramenta, se for permitida. Recusa ou erro vira texto para o modelo, que pode tentar outro caminho."""
    nome = chamada.function.name
    pedido = visivel(chamada.function.arguments)
    print(f"  -> {nome}({pedido if len(pedido) <= 200 else pedido[:200] + '...'})")
    try:
        argumentos = json.loads(chamada.function.arguments)  # chegam como texto JSON
        motivo = autorizar(nome, argumentos, PREVIAS.get(nome))
        conteudo = f"Recusado: {motivo}" if motivo else FUNCOES[nome](**argumentos)
    except Exception as erro:
        conteudo = f"Erro: {erro}"
    return {"role": "tool", "tool_call_id": chamada.id, "content": conteudo}

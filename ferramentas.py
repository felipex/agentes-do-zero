"""As ferramentas: o que o modelo vê (descrição) e o que o seu código faz (função)."""
import difflib
import json
from datetime import datetime
from pathlib import Path

import config
from ibge import UFS, listar_municipios, montar_csv, municipios_por_uf
from permissoes import autorizar, visivel

PASTA = Path.cwd().resolve()  # o agente só enxerga os arquivos desta pasta; --pasta troca o valor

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
}]


def resolver(caminho: str) -> Path:
    """Os bloqueios de todas as ferramentas: devolve o caminho real ou dá erro se ele não for permitido."""
    alvo = (PASTA / caminho).resolve()
    relativo = alvo.relative_to(PASTA)  # dá erro se o caminho sair da pasta
    if any(parte.startswith(".") for parte in relativo.parts):
        raise PermissionError("arquivos ocultos são bloqueados")
    if len(relativo.parts) > 1 or (alvo != PASTA and alvo.is_dir()):
        raise PermissionError("subpastas são bloqueadas")
    return alvo


def ler_caminho(caminho: str) -> str:
    alvo = resolver(caminho)
    if alvo == PASTA:
        nomes = [p.name for p in sorted(PASTA.iterdir()) if p.is_file() and p.name[0] != "."]
        lista = "\n".join(nomes) or "(nenhum arquivo)"
        if any(p.is_dir() and p.name[0] != "." for p in PASTA.iterdir()):  # sem nomes: só para o modelo não supor
            lista += "\n(há subpastas, mas elas não são acessíveis)"
        return lista
    texto = alvo.read_text(encoding="utf-8")
    limite = config.MAX_CARACTERES_ARQUIVO
    if len(texto) <= limite:
        return texto
    return texto[:limite] + f"\n[... arquivo cortado em {limite:,} caracteres]".replace(",", ".")


def buscar_texto(texto: str) -> str:
    if not texto.strip():
        raise ValueError("informe o texto a procurar")
    procurado, achados, ignorados = texto.casefold(), [], 0
    for arquivo in sorted(PASTA.iterdir()):
        try:
            alvo = resolver(arquivo.name)
            if not alvo.is_file():
                continue
            linhas = alvo.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            ignorados += 1
            continue
        except (OSError, ValueError):  # bloqueado (oculto, subpasta, link para fora) ou ilegível
            continue
        achados += [f"{arquivo.name}:{n}: {linha.strip()[:config.MAX_CARACTERES_LINHA]}"
                    for n, linha in enumerate(linhas, 1) if procurado in linha.casefold()]
    resultado = "\n".join(achados[:config.MAX_RESULTADOS_BUSCA]) or "(nada encontrado)"
    if len(achados) > config.MAX_RESULTADOS_BUSCA:
        resultado += f"\n[... mostrando {config.MAX_RESULTADOS_BUSCA} de {len(achados)} linhas; use um trecho mais específico]"
    elif achados:
        resultado += f"\n({len(achados)} linha(s) no total)"  # para o modelo não precisar contar
    if ignorados:
        resultado += f"\n({ignorados} arquivo(s) que não são texto foram ignorados)"
    return resultado


def preparar_criacao(nome: str, conteudo: str) -> tuple[Path, str, str]:
    """Valida o pedido sem gravar nada. Devolve o arquivo e o texto antes e depois."""
    alvo = resolver(nome)
    if alvo == PASTA or not alvo.name.isprintable():
        raise ValueError("nome de arquivo inválido")
    if alvo.exists():
        raise FileExistsError("o arquivo já existe; use editar_arquivo")
    return alvo, "", conteudo


def preparar_edicao(nome: str, trecho: str, novo: str) -> tuple[Path, str, str]:
    """Valida o pedido sem gravar nada. Devolve o arquivo e o texto antes e depois."""
    alvo = resolver(nome)
    if not alvo.is_file():
        raise FileNotFoundError("o arquivo não existe; use criar_arquivo")
    antes = alvo.read_text(encoding="utf-8", newline="")  # newline="" preserva as quebras de linha do Windows
    if "\r\n" in antes:  # ler_caminho mostra só \n, então o modelo nunca enviaria \r\n
        trecho, novo = (t.replace("\r\n", "\n").replace("\n", "\r\n") for t in (trecho, novo))
    if not trecho or trecho == novo:
        raise ValueError("o trecho está vazio ou é igual ao novo texto")
    inicio = antes.find(trecho)
    if inicio < 0:
        raise ValueError("trecho não encontrado; leia o arquivo e copie o texto exato")
    if antes.find(trecho, inicio + 1) >= 0:
        raise ValueError("o trecho aparece mais de uma vez; inclua linhas vizinhas")
    return alvo, antes, antes[:inicio] + novo + antes[inicio + len(trecho):]


def mostrar_diferenca(alvo: Path, antes: str, depois: str) -> str:
    # split("\n"), e não splitlines(), para que uma quebra de linha no fim do arquivo também apareça
    velhas, novas = (t.replace("\r\n", "\n").split("\n") if t else [] for t in (antes, depois))
    diferenca = difflib.unified_diff(velhas, novas, "antes", "depois", lineterm="")
    return "\n".join([f"arquivo: {alvo}", *diferenca])


def gravar(ferramenta: str, alvo: Path, texto: str, modo: str) -> str:
    # Abre o log primeiro: se não der para registrar, não altera nada.
    with open(config.LOG, "a", encoding="utf-8") as log:
        with open(alvo, modo, encoding="utf-8", newline="") as arquivo:
            arquivo.write(texto)
        registro = {"quando": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "ferramenta": ferramenta, "arquivo": str(alvo)}
        log.write(json.dumps(registro, ensure_ascii=False) + "\n")
    return f"Pronto: {alvo.name} foi gravado."


def criar_arquivo(nome: str, conteudo: str) -> str:
    alvo, _, depois = preparar_criacao(nome, conteudo)
    return gravar("criar_arquivo", alvo, depois, "x")  # "x" falha se o arquivo surgir nesse meio-tempo


def editar_arquivo(nome: str, trecho: str, novo: str) -> str:
    alvo, _, depois = preparar_edicao(nome, trecho, novo)
    return gravar("editar_arquivo", alvo, depois, "w")


def preparar_csv(ufs: list[str], nome: str) -> tuple[Path, str, str]:
    """Valida o pedido sem gravar nada. Devolve o arquivo, o conteúdo e um resumo das quantidades."""
    if not nome.lower().endswith(".csv"):
        raise ValueError("o nome deve terminar em .csv")
    alvo, _, _ = preparar_criacao(nome, "")  # antes da consulta: não adianta buscar se não der para gravar
    municipios = municipios_por_uf(ufs)
    total = sum(map(len, municipios.values()))
    resumo = f"{total} municípios (" + ", ".join(f"{uf}: {len(n)}" for uf, n in municipios.items()) + ")"
    return alvo, montar_csv(municipios), resumo


def mostrar_csv(ufs: list[str], nome: str) -> str:
    alvo, texto, resumo = preparar_csv(ufs, nome)
    linhas = texto.splitlines()
    inicio = linhas[:6] + (["..."] if len(linhas) > 6 else [])  # podem ser milhares de linhas
    return "\n".join([f"arquivo: {alvo}", resumo, "", *inicio])


def salvar_municipios_csv(ufs: list[str], nome: str) -> str:
    alvo, texto, resumo = preparar_csv(ufs, nome)
    return f"{gravar('salvar_municipios_csv', alvo, texto, 'x')} {resumo}"


# Nome que o modelo usa -> função. A regra de cada uma fica em permissoes.py.
FUNCOES = {"ler_caminho": ler_caminho, "buscar_texto": buscar_texto,
           "criar_arquivo": criar_arquivo, "editar_arquivo": editar_arquivo,
           "listar_municipios": listar_municipios, "salvar_municipios_csv": salvar_municipios_csv}

# O que o usuário vê antes de confirmar. Um pedido inválido dá erro aqui, sem incomodar o usuário.
PREVIAS = {"criar_arquivo": lambda **args: mostrar_diferenca(*preparar_criacao(**args)),
           "editar_arquivo": lambda **args: mostrar_diferenca(*preparar_edicao(**args)),
           "salvar_municipios_csv": mostrar_csv}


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

"""As ferramentas: o que o modelo vê (descrição) e o que o seu código faz (função)."""
import json
from pathlib import Path

import config
from permissoes import autorizar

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


# Nome que o modelo usa -> função. A regra de cada uma fica em permissoes.py.
FUNCOES = {"ler_caminho": ler_caminho, "buscar_texto": buscar_texto}


def executar(chamada) -> dict:
    """Roda a ferramenta, se for permitida. Recusa ou erro vira texto para o modelo, que pode tentar outro caminho."""
    nome = chamada.function.name
    print(f"  -> {nome}({chamada.function.arguments})")
    try:
        argumentos = json.loads(chamada.function.arguments)  # chegam como texto JSON
        motivo = autorizar(nome, argumentos)
        conteudo = f"Recusado: {motivo}" if motivo else FUNCOES[nome](**argumentos)
    except Exception as erro:
        conteudo = f"Erro: {erro}"
    return {"role": "tool", "tool_call_id": chamada.id, "content": conteudo}

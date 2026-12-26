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
}]


def ler_caminho(caminho: str) -> str:
    alvo = (PASTA / caminho).resolve()
    relativo = alvo.relative_to(PASTA)  # dá erro se o caminho sair da pasta
    if any(parte.startswith(".") for parte in relativo.parts):
        raise PermissionError("arquivos ocultos são bloqueados")
    if alvo == PASTA:
        nomes = [p.name for p in sorted(PASTA.iterdir()) if p.is_file() and p.name[0] != "."]
        lista = "\n".join(nomes) or "(nenhum arquivo)"
        if any(p.is_dir() and p.name[0] != "." for p in PASTA.iterdir()):  # sem nomes: só para o modelo não supor
            lista += "\n(há subpastas, mas elas não são acessíveis)"
        return lista
    if len(relativo.parts) > 1 or alvo.is_dir():
        raise PermissionError("subpastas são bloqueadas")
    texto = alvo.read_text(encoding="utf-8")
    limite = config.MAX_CARACTERES_ARQUIVO
    if len(texto) <= limite:
        return texto
    return texto[:limite] + f"\n[... arquivo cortado em {limite:,} caracteres]".replace(",", ".")


FUNCOES = {"ler_caminho": ler_caminho}  # nome que o modelo usa -> função; a regra fica em permissoes.py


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

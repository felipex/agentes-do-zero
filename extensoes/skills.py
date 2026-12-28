"""Skills: instruções para tarefas específicas. O modelo vê só nome e descrição, e carrega o texto quando precisa.

Cada skill é uma pasta com um SKILL.md, que começa com um cabeçalho:

    ---
    description: Quando usar esta skill
    ---

Ela pode ter também arquivos de consulta, em referencias/ e modelos/, e programas próprios, em scripts/. Um script roda
FORA dos bloqueios de seguranca/pasta.py: como um servidor MCP local, ele pode abrir qualquer arquivo seu. Só ponha aqui
os que você leu. Veja docs/09-rules-e-skills.md e docs/16-skills-com-scripts.md.
"""
import os
import re
import sys
from pathlib import Path
from typing import NamedTuple

import config
from extensoes.cliente_mcp import AMBIENTE
from ferramentas.comandos import rodar
from seguranca import pasta


class Skill(NamedTuple):
    descricao: str
    texto: str


def ler_skill(conteudo: str) -> Skill:
    inicio, cabecalho, texto = conteudo.replace("\r\n", "\n").split("---\n", 2)
    campos = dict(linha.split(":", 1) for linha in cabecalho.splitlines() if ":" in linha)
    descricao = campos.get("description", "").strip()
    if inicio.strip() or not descricao or not texto.strip():
        raise ValueError
    return Skill(descricao, texto.strip())


def ler_skills() -> tuple[dict[str, Skill], list[str]]:
    """Devolve as skills pelo nome da pasta e os nomes das que têm problema."""
    skills, invalidas = {}, []
    for arquivo in sorted(config.PASTA_SKILLS.glob("*/SKILL.md")):
        nome = arquivo.parent.name
        try:
            skills[nome] = ler_skill(arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            invalidas.append(nome)
    return skills, invalidas


def resumir_skills() -> str:
    """O trecho do prompt de sistema: só nomes e descrições, porque é reenviado em toda chamada."""
    skills, invalidas = ler_skills()
    for nome in invalidas:
        print(f"[skill {nome} ignorada: o SKILL.md precisa de cabeçalho com description e de um texto]")
    if not skills:
        return ""
    lista = "\n".join(f"- {nome}: {skill.descricao}" for nome, skill in skills.items())
    return ("\n\nSkills disponíveis. Se o pedido corresponder a uma delas, chame carregar_skill antes de começar "
            f"e siga as instruções:\n{lista}")


def carregar_skill(nome: str) -> str:
    skills, _ = ler_skills()
    if nome not in skills:  # o nome só é comparado com a lista, nunca vira caminho
        raise ValueError(f"skill desconhecida. Disponíveis: {', '.join(skills) or 'nenhuma'}")
    partes = [skills[nome].texto]
    if arquivos := achar_arquivos(nome):
        partes.append(f"Arquivos desta skill, para ler_arquivo_da_skill: {', '.join(arquivos)}")
    if scripts := achar_scripts(nome):
        partes.append(f"Scripts desta skill, para executar_script: {', '.join(scripts)}")
    return "\n\n".join(partes)


def achar_arquivos(skill: str) -> dict[str, Path]:
    """Os textos de consulta. Os scripts ficam de fora: para usá-los, o modelo não precisa ler o código."""
    raiz = config.PASTA_SKILLS / skill
    return {f"{a.parent.name}/{a.name}": a for tipo in ("referencias", "modelos") for a in sorted((raiz / tipo).glob("*.md"))}


def achar_scripts(skill: str) -> dict[str, Path]:
    return {a.name: a for a in sorted((config.PASTA_SKILLS / skill / "scripts").glob("*.py"))}


def escolher(skill: str, nome: str, achar) -> Path:
    """Como em carregar_skill, o que o modelo escreve só é comparado com o que existe; nunca vira caminho."""
    if skill not in ler_skills()[0]:
        raise ValueError("skill desconhecida")
    if nome not in (achados := achar(skill)):
        raise ValueError(f"não existe nesta skill. Disponíveis: {', '.join(achados) or 'nenhum'}")
    return achados[nome]


def ler_arquivo_da_skill(skill: str, arquivo: str) -> str:
    texto = escolher(skill, arquivo, achar_arquivos).read_text(encoding="utf-8")
    if len(texto) > config.MAX_CARACTERES_ARQUIVO:
        raise ValueError(f"arquivo grande demais, acima de {config.MAX_CARACTERES_ARQUIVO} caracteres")
    return texto


def preparar_script(skill: str, script: str, arquivo: str = "", codigo: str = "") -> tuple[Path, Path | str]:
    """Valida sem rodar. Devolve o script e o que ele vai receber: um arquivo que o agente possa ler ou um código."""
    programa = escolher(skill, script, achar_scripts)
    if bool(arquivo) == bool(codigo):
        raise ValueError("informe o arquivo ou o código, um dos dois")
    if codigo:
        # Só algarismos: não vira caminho nem opção do programa, e quase não serve para enviar texto para fora.
        if not isinstance(codigo, str) or not re.fullmatch(r"[0-9]{1,20}", codigo):
            raise ValueError("o código precisa ter de 1 a 20 algarismos")
        dado = codigo
    else:
        dado = pasta.resolver(arquivo)
        if not dado.is_file():
            raise FileNotFoundError(f"arquivo não encontrado: {arquivo}")
    if programa.resolve().parent == pasta.PASTA:  # o agente altera arquivos em PASTA: poderia reescrever o script
        raise PermissionError("os scripts não rodam quando a pasta do agente é a dos próprios scripts")
    return programa, dado


def mostrar_script(skill: str, script: str, arquivo: str = "", codigo: str = "") -> str:
    programa, dado = preparar_script(skill, script, arquivo, codigo)
    return (f"script: {programa}\n{'código' if codigo else 'arquivo'} que ele vai receber: {dado}\n"
            "ATENÇÃO: o script roda fora dos bloqueios do agente e pode abrir outros arquivos seus.")


def executar_script(skill: str, script: str, arquivo: str = "", codigo: str = "") -> str:
    programa, dado = preparar_script(skill, script, arquivo, codigo)
    # Só o básico do ambiente, sem nenhuma chave. Com -I, o Python só importa os módulos instalados: um csv.py ao lado do
    # script não toma o lugar do verdadeiro, e ler o script basta para saber o que roda.
    ambiente = {k: os.environ[k] for k in AMBIENTE if k in os.environ}
    alvo = dado if arquivo else programa  # o que vai para o log
    return rodar(f"executar_script:{skill}/{script}", alvo, [sys.executable, "-I", str(programa), str(dado)], ambiente)

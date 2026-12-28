"""Skills: instruções para tarefas específicas. O modelo vê só nome e descrição, e carrega o texto quando precisa.

Cada skill é uma pasta com um SKILL.md, que começa com um cabeçalho:

    ---
    description: Quando usar esta skill
    ---
"""
from typing import NamedTuple

import config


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
    return skills[nome].texto

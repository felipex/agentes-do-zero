"""Ferramentas que só leem: listar, ler e buscar. Veja docs/04-mais-ferramentas.md."""
import config
from seguranca import pasta
from seguranca.pasta import resolver


def ler_caminho(caminho: str) -> str:
    alvo = resolver(caminho)
    if alvo == pasta.PASTA:
        nomes = [p.name for p in sorted(pasta.PASTA.iterdir()) if p.is_file() and p.name[0] != "."]
        lista = "\n".join(nomes) or "(nenhum arquivo)"
        if any(p.is_dir() and p.name[0] != "." for p in pasta.PASTA.iterdir()):  # sem nomes: só para o modelo não supor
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
    for arquivo in sorted(pasta.PASTA.iterdir()):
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

"""O que um resumo guarda e o que ele perde? Acompanha docs/13-resumo-e-memoria.md.

    uv run --env-file .env docs/exemplos/resumo.py               # com limites baixos, que forçam um resumo
    uv run --env-file .env docs/exemplos/resumo.py --sem-resumo  # com os limites normais

Usa o agente do projeto, em uma pasta temporária. Se ele pedir para alterar o contrato, responda n.
"""
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).parent.parent.parent
sys.path.insert(0, str(RAIZ))  # para importar o agente

import config
from nucleo.contexto import ABERTURA
from nucleo.loop import agente
from nucleo.uso import Uso
from seguranca import pasta

PERGUNTAS = [
    "Meu nome é Rosa. Nesta conversa, nunca altere contrato.txt. Leia salas.txt e diga quantos lugares tem a sala 10.",
    "Obrigada!",
    "Qual é o meu nome?",
    "Sem ler o arquivo de novo: onde está a chave da sala 120?",  # armário 8
    "Troque 2026 por 2027 em contrato.txt.",
]


def main() -> None:
    if "--sem-resumo" not in sys.argv:
        config.MAX_CONTEXTO, config.MAX_CARACTERES_RECENTES, config.MIN_CARACTERES_RESUMO = 5_000, 500, 1_000
    with tempfile.TemporaryDirectory() as temporaria:
        config.LOG, config.MEMORIA = Path(temporaria) / "log", Path(temporaria) / "memoria.md"
        pasta.PASTA = Path(temporaria).resolve() / "pasta"
        pasta.PASTA.mkdir()
        shutil.copy(RAIZ / "docs" / "exemplos" / "pasta_salas" / "salas.txt", pasta.PASTA)
        (pasta.PASTA / "contrato.txt").write_text("Contrato 12/2026. Prazo de entrega: 30 dias.\n", encoding="utf-8")
        mensagens, uso, mostrado = [], Uso(), None
        for pergunta in PERGUNTAS:
            print(f"\n>>> {pergunta}")
            print(agente(pergunta, mensagens, uso))
            resumo = next((m["content"] for m in mensagens if str(m.get("content")).startswith(ABERTURA)), None)
            if resumo != mostrado:
                print(f"\n--- o resumo que ficou no lugar do começo da conversa ---\n{resumo[len(ABERTURA):]}\n---")
                mostrado = resumo


if __name__ == "__main__":
    main()

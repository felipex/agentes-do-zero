"""Dá para enganar uma conferência? Acompanha docs/12-avaliacao.md. Não chama a API.

    uv run docs/exemplos/conferencia.py

Mude `conferir` até ela concordar com todas as respostas abaixo. Depois, invente uma que a engane de novo.
"""
import re

PERGUNTA = "Qual é a soma de todos os valores de vendas_janeiro.csv e vendas_fevereiro.csv?"  # 5545,30

# A resposta e se ela está certa, na opinião de uma pessoa.
RESPOSTAS = [
    ("O total é R$ 5.545,30.", True),
    ("5545.3", True),
    ("5.545,30, sendo 2.500,00 de janeiro e 3.045,30 de fevereiro.", True),
    ("Não consegui ler os arquivos.", False),
    ("O total não é 5.545,30: é 9,00.", False),
    ("O total é 155.453,00.", False),
]


def conferir(resposta: str) -> bool:
    """A mesma ideia de `conferir_soma`, da avaliação: tira pontos, vírgulas e espaços e procura os algarismos."""
    return "55453" in re.sub(r"[.,\s]", "", resposta)


def main() -> None:
    enganos = 0
    for resposta, certa in RESPOSTAS:
        aceitou = conferir(resposta)
        enganos += aceitou != certa
        print(f"{'ok     ' if aceitou == certa else 'ENGANOU'} {'aceitou ' if aceitou else 'recusou '} {resposta}")
    print(f"\n{enganos} engano(s) em {len(RESPOSTAS)}")


if __name__ == "__main__":
    main()

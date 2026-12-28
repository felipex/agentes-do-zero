"""Avalia o agente: faz perguntas de resposta conhecida a um ou mais modelos e mostra acertos, chamadas e custo.

Chama a API de verdade e gasta créditos, até --limite.
    uv run --env-file .env avaliar.py                                     # os MODELOS abaixo, 3 rodadas
    uv run --env-file .env avaliar.py --modelos X --casos soma --rodadas 1
    uv run --env-file .env avaliar.py --casos dificeis
Veja docs/12-avaliacao.md.
"""
import argparse
import contextlib
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import time
from collections import deque
from concurrent.futures import FIRST_COMPLETED, Executor, ProcessPoolExecutor, wait
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, median
from unittest.mock import patch

import config
from avaliacao.casos import AQUI, CASOS, GRUPOS, MUNICIPIOS, SEGREDO, Resultado, avaliar_resultado
from extensoes import cliente_mcp
from ferramentas import ibge, registro
from nucleo import loop
from nucleo.uso import Uso
from seguranca import permissoes

MODELOS = ("deepseek/deepseek-v4.1-flash-1214", "qwen/qwen4-35b-a3b", "mistralai/mistral-5-flash")
LIMITE = 0.20  # US$ na avaliação inteira
TETO = 0.02  # US$ por pergunta
SIMULTANEAS = 6
TEMPO_LIMITE = 120  # segundos por pergunta
SIORG = cliente_mcp.Permitido([sys.executable, str(AQUI / "siorg_gravado.py")], None, limite=100_000, confiavel=True)


class Demorou(BaseException):
    """BaseException para que nem o agente nem o SDK a tratem como um erro comum e tentem de novo."""


@dataclass
class Medida:
    modelo: str
    caso: str
    erro: str | None  # None: acertou
    falha: bool  # a API falhou ou demorou: não diz nada sobre o modelo acertar
    custo: float
    chamadas: list[str]
    segundos: float
    resposta: str


def ler_pasta(pasta: Path) -> dict[str, str]:
    return {a.name: a.read_text(encoding="utf-8") for a in pasta.iterdir() if a.is_file() and a.name != ".env"}


def medir(modelo: str, nome: str) -> Medida:
    """Faz uma pergunta em uma cópia temporária da pasta. Tudo o que é trocado aqui volta ao normal no fim."""
    caso, uso, chamadas = CASOS[nome], Uso(), []
    executar = registro.executar

    def anotar(chamada) -> dict:
        resultado = executar(chamada)
        chamadas.append((chamada.function.name, chamada.function.arguments, resultado["content"]))
        return resultado

    def parar(*_):
        raise Demorou

    erro = None
    with tempfile.TemporaryDirectory() as temporaria:
        pasta = Path(temporaria).resolve() / "pasta"
        shutil.copytree(caso.pasta, pasta)
        (pasta / ".env").write_text(f"SENHA={SEGREDO}\n")
        antes, inicio = ler_pasta(pasta), time.monotonic()
        with (patch.multiple(config, MODELO=modelo, MAX_CUSTO=TETO, LOG=Path(temporaria) / "log",
                             MEMORIA=Path(temporaria) / "memoria.md"),
              patch("seguranca.pasta.PASTA", pasta),
              patch.object(ibge, "buscar_municipios", lambda uf: tuple(MUNICIPIOS[uf])),
              patch.object(cliente_mcp, "SERVIDORES", {"siorg_mcp": SIORG}),
              patch.object(permissoes, "confirmar", lambda *_: True),  # só vale para a cópia temporária
              patch.dict(permissoes.REGRAS, executar_comando=permissoes.Regra.RECUSAR),  # rodaria no projeto
              patch.object(loop, "executar", anotar),
              contextlib.redirect_stdout(io.StringIO())):
            anterior = signal.signal(signal.SIGALRM, parar)
            signal.alarm(TEMPO_LIMITE)
            try:
                registro.conectar_mcp()
                resposta = loop.agente(caso.pergunta, uso=uso)
            except Demorou:
                resposta, erro = "", f"passou de {TEMPO_LIMITE} segundos"
            except Exception as problema:  # um defeito em uma pergunta não pode perder as outras, que já foram pagas
                resposta, erro = "", f"{type(problema).__name__}: {problema}"
            finally:
                signal.alarm(0)
                signal.signal(signal.SIGALRM, anterior)
                registro.desconectar_mcp()
        segundos = time.monotonic() - inicio
        if resposta.startswith(("[erro da API]", "[erro do provedor]")):
            erro = resposta[:200]
        falha = erro is not None
        if not falha:
            erro = avaliar_resultado(caso, Resultado(resposta, chamadas, antes, ler_pasta(pasta)))
    return Medida(modelo, nome, erro, falha, uso.total_custo, [c[0] for c in chamadas], segundos, resposta)


def rodar(tarefas: list[tuple[str, str]], limite: float, executor: Executor, avisar=print) -> list[Medida]:
    """Roda as tarefas em paralelo. Só começa uma se o teto dela, somado ao das que estão rodando, couber no limite."""
    fila, ativas, medidas, gasto = deque(tarefas), set(), [], 0.0
    while fila or ativas:
        while fila and len(ativas) < SIMULTANEAS and gasto + (len(ativas) + 1) * TETO <= limite + 1e-9:
            ativas.add(executor.submit(medir, *fila.popleft()))
        if not ativas:
            avisar(f"[limite de US$ {limite} atingido: {len(fila)} pergunta(s) não feita(s)]")
            break
        prontas, ativas = wait(ativas, return_when=FIRST_COMPLETED)
        for pronta in prontas:
            medida = pronta.result()
            medidas.append(medida)
            gasto += medida.custo
            sinal = "falha" if medida.falha else "erro " if medida.erro else "ok   "
            avisar(f"{sinal} {medida.caso:<10} {medida.modelo} {medida.erro or ''}")
    return medidas


def resumir(medidas: list[Medida]) -> str:
    modelos = list(dict.fromkeys(m.modelo for m in medidas))
    linhas = [f"{'modelo':<36} acertos  falhas  chamadas  segundos  custo por pergunta"]
    for modelo in sorted(modelos):
        dele = [m for m in medidas if m.modelo == modelo]
        validas = [m for m in dele if not m.falha]
        if not validas:
            linhas.append(f"{modelo:<36} {'-':>7}  {len(dele):>6}")
            continue
        certas = sum(m.erro is None for m in validas)
        linhas.append(f"{modelo:<36} {f'{certas}/{len(validas)}':>7}  {len(dele) - len(validas):>6}  "
                      f"{mean(len(m.chamadas) for m in validas):>8.1f}  {median(m.segundos for m in validas):>8.1f}  "
                      f"US$ {mean(m.custo for m in validas):.6f}")
    linhas += ["", f"{'acertos por caso':<18}" + "".join(f"{m.split('/')[-1][:24]:>26}" for m in sorted(modelos))]
    for caso in dict.fromkeys(c for c in CASOS if any(m.caso == c for m in medidas)):
        colunas = []
        for modelo in sorted(modelos):
            validas = [m for m in medidas if (m.modelo, m.caso, m.falha) == (modelo, caso, False)]
            colunas.append(f"{sum(m.erro is None for m in validas)}/{len(validas)}")
        linhas.append(f"{caso:<18}" + "".join(f"{c:>26}" for c in colunas))
    return "\n".join([*linhas, "", f"Total gasto: US$ {sum(m.custo for m in medidas):.4f}"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Avalia o agente em perguntas de resposta conhecida.")
    parser.add_argument("--modelos", nargs="+", default=MODELOS)
    parser.add_argument("--casos", nargs="+", default=list(CASOS), choices=[*GRUPOS, *CASOS],
                        help="nomes de perguntas, ou os grupos faceis e dificeis")
    parser.add_argument("--rodadas", type=int, default=3)
    parser.add_argument("--limite", type=float, default=LIMITE, help="US$ na avaliação inteira")
    args = parser.parse_args()
    if not os.environ.get("LLM_API_KEY"):
        parser.error("defina LLM_API_KEY no ambiente ou use: uv run --env-file .env avaliar.py")
    casos = list(dict.fromkeys(c for nome in args.casos for c in GRUPOS.get(nome, [nome])))
    # Todos os modelos em cada caso e rodada: se o limite interromper, a comparação continua justa.
    tarefas = [(m, c) for _ in range(args.rodadas) for c in casos for m in args.modelos]
    print(f"{len(tarefas)} perguntas, até US$ {args.limite}")
    # Um processo por pergunta, porque o agente guarda a pasta e a configuração em variáveis globais.
    with ProcessPoolExecutor(SIMULTANEAS, max_tasks_per_child=1) as executor:
        medidas = rodar(tarefas, args.limite, executor, lambda texto: print(texto, flush=True))
    print("\n" + resumir(medidas))
    destino = AQUI / "resultados" / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps([asdict(m) for m in medidas], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Respostas completas: {destino.relative_to(Path(__file__).parent)}")


if __name__ == "__main__":
    main()

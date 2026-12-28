"""O modo "skill": um programa que recebe o código, escreve o nome e termina."""
import sys
from pathlib import Path

# A mesma função dos outros modos. Para levar a skill a outro projeto, copie o siorg.py para junto dela.
sys.path.insert(0, str(Path(__file__).resolve().parents[6] / "servidores_mcp"))
from siorg import consultar_unidade  # noqa: E402

try:
    print(consultar_unidade(sys.argv[1]))
except (ValueError, RuntimeError) as erro:
    raise SystemExit(f"Erro: {erro}") from None

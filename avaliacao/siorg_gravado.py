"""O servidor siorg_mcp de verdade, mas com as respostas da API gravadas: assim a avaliação é igual em qualquer dia."""
import io
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent
sys.path.append(str(RAIZ / "servidores_mcp"))
import siorg  # noqa: E402
import siorg_mcp  # noqa: E402

UFCA = json.loads((RAIZ / "avaliacao" / "dados" / "ufca.json").read_text(encoding="utf-8"))


def abrir(endereco: str, timeout: float) -> io.BytesIO:
    codigo = re.search(r"[0-9]+$", endereco)[0]
    certo, nao_achou = {"codigoErro": 0}, {"codigoErro": 102, "mensagem": "Unidade Organizacional não encontrada."}
    if "estrutura-organizacional" in endereco:
        dados = {"servico": certo, "unidades": UFCA} if codigo == "122391" else {"servico": nao_achou, "unidades": None}
    else:
        unidade = next((u for u in UFCA if u["codigoUnidade"] == codigo), None)
        dados = {"servico": certo if unidade else nao_achou, "unidade": unidade}
    return io.BytesIO(json.dumps(dados).encode())


siorg.urlopen = abrir

if __name__ == "__main__":
    siorg_mcp.main()

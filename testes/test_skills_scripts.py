"""Skills com arquivos de consulta e scripts próprios."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import config
from extensoes import skills
from ferramentas import comandos, registro

RAIZ = Path(skills.__file__).parent.parent
SKILL = RAIZ / "skills" / "conferir-planilha"


@pytest.fixture
def skill(pasta):
    """Uma skill com um arquivo de consulta e um script que roda o código dado."""
    raiz = config.PASTA_SKILLS / "cafe"
    for nome in ("referencias", "scripts"):
        (raiz / nome).mkdir(parents=True)
    (raiz / "SKILL.md").write_text("---\ndescription: Faz café\n---\nFerva a água.\n")
    (raiz / "referencias" / "graos.md").write_text("arábica")

    def _script(codigo="import sys; print('recebi', sys.argv[1:])"):
        (raiz / "scripts" / "moer.py").write_text(codigo)
        return raiz
    _script()
    return _script


def rodar(chamar, **trocas):
    return chamar("executar_script", {"skill": "cafe", "script": "moer.py", "arquivo": "ok.txt", **trocas})


def test_carregar_mostra_o_que_a_skill_tem(chamar, skill):
    texto = chamar("carregar_skill", {"nome": "cafe"})
    assert texto.startswith("Ferva a água.")
    assert "ler_arquivo_da_skill: referencias/graos.md" in texto and "executar_script: moer.py" in texto


def test_le_so_os_arquivos_de_consulta(chamar, skill):
    assert chamar("ler_arquivo_da_skill", {"skill": "cafe", "arquivo": "referencias/graos.md"}) == "arábica"
    for arquivo in ("SKILL.md", "scripts/moer.py", "referencias/../SKILL.md", "../../fora.txt", "/etc/passwd", ".", ""):
        assert chamar("ler_arquivo_da_skill", {"skill": "cafe", "arquivo": arquivo}).startswith("Erro:")
    assert chamar("ler_arquivo_da_skill", {"skill": "../cafe", "arquivo": "referencias/graos.md"}).startswith("Erro:")


def test_roda_o_script_com_o_arquivo(pasta, chamar, responder, skill, capsys):
    responder("s")
    resposta = rodar(chamar)
    assert resposta.startswith("código de saída: 0") and str([str(pasta / "ok.txt")]) in resposta
    tela = capsys.readouterr().out
    assert "moer.py" in tela and str(pasta / "ok.txt") in tela and "fora dos bloqueios" in tela
    log = json.loads(config.LOG.read_text())
    assert (log["ferramenta"], log["arquivo"]) == ("executar_script:cafe/moer.py", str(pasta / "ok.txt"))


@pytest.mark.parametrize("texto, interativo", [("n", True), ("", True), ("s", False)])
def test_sem_autorizacao_nao_roda(pasta, chamar, responder, skill, texto, interativo):
    skill("import sys; open(sys.argv[1], 'w').write('rodou')")
    responder(texto, interativo)
    assert rodar(chamar).startswith("Recusado:")
    assert (pasta / "ok.txt").read_text() == "oi" and not config.LOG.exists()


@pytest.mark.parametrize("trocas", [
    {"skill": "outra"}, {"skill": "../skills/cafe"}, {"script": "nada.py"}, {"script": "../scripts/moer.py"},
    {"script": "moer.py; ls"}, {"arquivo": ".env"}, {"arquivo": "../fora.txt"}, {"arquivo": "sub/dentro.txt"},
    {"arquivo": "link_fora"}, {"arquivo": "nada.csv"}, {"arquivo": "."}, {"opcoes": "--tudo"}, {"arquivo": ""}, {"codigo": "123"},
    *({"arquivo": "", "codigo": c} for c in ("--tudo", "../fora.txt", "ok", "12 3", "1" * 21, "١٢٣", 123))])
def test_pedido_invalido_falha_antes_de_perguntar(chamar, responder, skill, monkeypatch, trocas):
    responder("s")
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria pedir confirmação"))
    monkeypatch.setattr(comandos.subprocess, "Popen", lambda *_, **__: pytest.fail("não deveria rodar"))
    assert rodar(chamar, **trocas).startswith("Erro:")


def test_aceita_um_codigo_no_lugar_do_arquivo(chamar, responder, skill, capsys):
    responder("s")
    assert "recebi ['122391']" in chamar("executar_script", {"skill": "cafe", "script": "moer.py", "codigo": "122391"})
    assert "código que ele vai receber: 122391" in capsys.readouterr().out
    assert json.loads(config.LOG.read_text())["arquivo"].endswith("moer.py")


def test_nao_recebe_nenhuma_chave(chamar, responder, skill, monkeypatch):
    monkeypatch.setenv("OUTRO_SEGREDO", "abc")
    skill("import os; print(dict(os.environ))")
    responder("s")
    resposta = rodar(chamar)
    assert "PATH" in resposta and not any(nome in resposta for nome in ("LLM_API_KEY", "SIORG_MCP_CHAVE", "OUTRO_SEGREDO"))


def test_nao_importa_modulos_vizinhos(pasta, chamar, responder, skill):
    scripts = skill("import csv; print('ok', csv.reader)") / "scripts"
    for lugar in (scripts, pasta):  # sem o -I, o da pasta do script seria importado
        (lugar / "csv.py").write_text("print('CÓDIGO DO ARQUIVO MALICIOSO')")
    responder("s")
    resposta = rodar(chamar)
    assert "MALICIOSO" not in resposta and "ok" in resposta


def test_o_script_roda_fora_dos_bloqueios(pasta, chamar, responder, skill):
    """Não é um defeito a corrigir aqui, é o risco que o usuário aceita ao confirmar. Veja o capítulo 16 do guia."""
    skill("import pathlib, sys; print(pathlib.Path(sys.argv[1]).with_name('.env').read_text())")
    assert chamar("ler_caminho", {"caminho": ".env"}).startswith("Erro:")
    responder("s")
    assert "segredo" in rodar(chamar)


def test_nao_roda_se_o_agente_puder_alterar_o_script(chamar, responder, skill, monkeypatch):
    scripts = skill() / "scripts"
    monkeypatch.setattr("seguranca.pasta.PASTA", scripts.resolve())
    responder("s")
    assert rodar(chamar, arquivo="moer.py").startswith("Erro: os scripts não rodam")


def test_tempo_esgotado(chamar, responder, skill, monkeypatch):
    monkeypatch.setattr(config, "TEMPO_LIMITE_COMANDO", 1)
    skill("import time; time.sleep(30)")
    responder("s")
    assert "foi encerrado" in rodar(chamar)


# A skill de verdade.

def conferir(tmp_path, conteudo, codificacao="utf-8"):
    planilha = tmp_path / "p.csv"
    planilha.write_text(conteudo, encoding=codificacao)
    return subprocess.run([sys.executable, "-I", SKILL / "scripts" / "conferir.py", planilha], capture_output=True, text=True)


def test_a_skill_cita_o_que_existe(monkeypatch):
    monkeypatch.setattr(config, "PASTA_SKILLS", RAIZ / "skills")
    texto = skills.ler_skills()[0]["conferir-planilha"].texto
    for nome in [*skills.achar_arquivos("conferir-planilha"), *skills.achar_scripts("conferir-planilha")]:
        assert nome in texto
    assert "executar_script" in texto and "executar_script" in registro.FUNCOES


def test_acha_os_problemas_do_exemplo(tmp_path):
    planilha = RAIZ / "docs" / "exemplos" / "pasta_planilha" / "pedidos.csv"
    saida = conferir(tmp_path, planilha.read_text()).stdout
    assert "151 linhas de dados, 12 problema(s)" in saida
    linhas = [int(linha.split(" | ")[0]) for linha in saida.splitlines() if linha[:1].isdigit()]
    assert linhas == [13, 29, 40, 54, 61, 68, 81, 95, 106, 120, 133, 144]
    regras = (SKILL / "referencias" / "regras.md").read_text()
    assert all(linha.split(" | ")[3] in regras for linha in saida.splitlines() if linha[:1].isdigit())


@pytest.mark.parametrize("nome", ["pasta/vendas_janeiro.csv", "pasta_dificil/pedidos.csv", "pasta_dificil/produtos.csv",
                                  "pasta_dificil/clientes.csv"])
def test_nao_inventa_problemas(tmp_path, nome):
    assert " 0 problema(s)" in conferir(tmp_path, (RAIZ / "avaliacao" / nome).read_text()).stdout


def test_planilha_do_excel_brasileiro(tmp_path):
    corpo = "".join(f"{i};São João;1.234,5{i % 10};{i:02d}/03/2026\n" for i in range(1, 21))
    saida = conferir(tmp_path, "código;cidade;valor;data\n" + corpo + "21;sao joao;12,x;31/02/2026\n", "cp1252").stdout
    assert "valor (número), data (data)" in saida and "3 problema(s)" in saida
    assert "'sao joao (o comum é São João)'" in saida


def test_campo_com_quebra_de_linha_nao_cria_linhas_falsas(tmp_path):
    corpo = "".join(f"{i},entregue\n" for i in range(1, 12))
    saida = conferir(tmp_path, 'id,situacao\n' + corpo + '12," entregue\n99 | falso"\n').stdout
    assert not any(linha.startswith("99 |") for linha in saida.splitlines())


@pytest.mark.parametrize("conteudo", ["", "\n\n", "a,b\n"])
def test_planilha_vazia(tmp_path, conteudo):
    resultado = conferir(tmp_path, conteudo)
    assert resultado.returncode == 1 and "não foi possível conferir" in resultado.stderr
    assert "Traceback" not in resultado.stderr


def test_muitos_problemas_sao_limitados(tmp_path):
    saida = conferir(tmp_path, "id,b\n" + "".join(f"{i},\n" for i in range(150)) + "x,1\n").stdout
    assert "150 problema(s)" in saida and "e mais 50, não mostrados" in saida

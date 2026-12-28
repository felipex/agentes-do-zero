import pytest


def lista(*situacoes):
    return {"tarefas": [{"texto": f"tarefa {i}", "situacao": s} for i, s in enumerate(situacoes, 1)]}


def test_mostra_a_lista_e_conta(chamar, capsys):
    assert "1 de 3 feitas" in chamar("planejar", lista("feita", "fazendo", "a fazer"))
    assert capsys.readouterr().out.splitlines()[1:] == ["  [x] tarefa 1", "  [>] tarefa 2", "  [ ] tarefa 3"]
    assert "Todas" in chamar("planejar", lista("feita", "feita"))


@pytest.mark.parametrize("argumentos, motivo", [
    (lista("a fazer"), "de 2 a 20"), (lista(*["a fazer"] * 21), "de 2 a 20"), ({"tarefas": []}, "de 2 a 20"),
    (lista("a fazer", "pronta"), "situação inválida"), (lista("fazendo", "fazendo"), "só uma"),
    ({"tarefas": [{"texto": " ", "situacao": "feita"}] * 2}, "sem texto"),
    ({"tarefas": [{"texto": "a"}] * 2}, "Erro:"), ({"tarefas": "ab"}, "Erro:"),
])
def test_lista_invalida_vira_erro_e_nao_aparece(chamar, capsys, argumentos, motivo):
    assert motivo in chamar("planejar", argumentos)
    assert "[ ]" not in capsys.readouterr().out


def test_o_texto_nao_disfarca_a_tela(chamar, capsys):
    chamar("planejar", {"tarefas": [{"texto": "a\n  [x] falsa\x1b[2J", "situacao": "a fazer"}] * 2})
    saida = capsys.readouterr().out
    assert "\x1b" not in saida and "\n  [x]" not in saida

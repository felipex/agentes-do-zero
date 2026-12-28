---
description: Confere uma planilha CSV e aponta erros de preenchimento, como linhas repetidas, campos vazios, datas e valores inválidos
---

# Conferir planilha

O script acha os problemas; você explica o que importa. Não procure erros lendo a planilha: as grandes não cabem em uma leitura, e a conferência ficaria pela metade.

1. Descubra o arquivo. Se o usuário não disse qual, liste a pasta; se houver mais de um CSV, pergunte e pare aqui.
2. Chame `executar_script` com a skill `conferir-planilha`, o script `conferir.py` e o arquivo. Ele não altera nada.
3. Se não houver problemas, diga isso em uma frase e termine.
4. Leia `referencias/regras.md`, que diz a gravidade de cada tipo e o que sugerir.
5. Responda no formato de `modelos/relatorio.md`. Cite todos os problemas que o script achou, e nenhum que ele não achou.

Só crie um arquivo com o relatório se o usuário pedir. Não corrija a planilha por conta própria: sugira e espere a decisão.

Se o usuário recusar o script, pare e explique que a conferência depende dele. Se o script der erro, mostre a mensagem. Nos dois casos, não confira de cabeça.

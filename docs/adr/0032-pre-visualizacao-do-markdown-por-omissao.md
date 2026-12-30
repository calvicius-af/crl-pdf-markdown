# ADR-0032: Pré-visualização do Markdown por omissão na conferência

1. Estado: aceite; implementado na 0.4.0rc8 (issue #77).
2. Data da decisão: 10/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc10: o [ADR-0036](0036-conferencia-no-mac-e-conteudo-por-ler.md)
   substitui o ponto 1 da secção «Aplicação» (tabelas em grelha).

## Contexto

Na 0.4.0rc7, a janela «Corrigir (PDF e Markdown lado a lado)» mostra só o código Markdown.
A equipa está habituada a editores formatados (spec #66, observação 14).

## Decisão

1. O painel do Markdown abre numa pré-visualização formatada, só de leitura, com títulos,
   listas e tabelas.
2. Um botão «Editar Markdown» passa ao código, onde se fazem as correções.
3. A escolha fica guardada por utilizador nas definições.
4. Não se adota um editor formatado completo (WYSIWYG): exigiria uma biblioteca nova no
   instalador offline.

## Consequências

1. A leitura fica mais próxima do que a equipa conhece, sem mudar o ficheiro.
2. A correção continua a fazer-se no código Markdown.
3. A pré-visualização tem de destacar o aviso selecionado, como o editor já faz.

## Aplicação

Issue #77, depois do #72 (quebra de linha no painel), na 0.4.0rc8:

1. A vista formatada tem uma linha por linha do Markdown, para que os avisos apontem
   para a mesma linha nas duas vistas. Formata títulos, listas, tabelas (células
   separadas por `│`), negrito e as imagens (`[imagem]`).
2. A preferência fica em `preferencias.json`, na pasta do utilizador.
3. A pesquisa (issue #76) procura na vista que está à vista.

`src/crl_markdown/review_app.py` (`preview_lines`, `CorrectionEditor`),
`src/crl_markdown/settings.py`, `tests/test_conferencia_rc8.py`.

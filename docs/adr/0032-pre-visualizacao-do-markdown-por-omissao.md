# ADR-0032: Pré-visualização do Markdown por omissão na conferência

1. Estado: aceite; por implementar (issue #77).
2. Data da decisão: 10/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7.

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

Issue #77, depois do #72 (quebra de linha no painel).

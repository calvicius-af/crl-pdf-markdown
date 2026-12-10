# ADR-0031: Reextrair páginas de um documento já corrigido

1. Estado: aceite; por implementar (issue #78).
2. Data da decisão: 10/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7.
4. Completa o [ADR-0025](0025-rodar-paginas-tabelas-deitadas.md).

## Contexto

Na 0.4.0rc7, «Reler páginas com OCR» e «Rodar páginas e reextrair» recusam-se quando o
documento tem uma correção humana ativa, com a mensagem «a nova extração deve ser ensaiada
numa reauditoria separada do original». No teste na estação (spec #66, observação 8) a
mensagem não deixou claro o que fazer.

A «reauditoria separada» é «Reauditar lote», que cria a pasta irmã
`<pasta>_reauditoria_NN` a partir da extração original e guarda o histórico humano num ZIP.
A correção não passa para a nova pasta, e o documento tem de ser revisto de novo noutro
sítio.

## Decisão

1. Na mesma pasta, a aplicação pergunta se a pessoa quer pôr de lado a correção ativa e
   reextrair as páginas indicadas a partir da extração original.
2. A correção posta de lado fica no histórico de ocorrências, com responsável e data, e
   pode ser consultada.
3. A mensagem explica em linguagem simples o que acontece à correção e o que fazer a seguir.
4. Não se reaplica automaticamente a correção às páginas não reextraídas.

## Consequências

1. Deixa de ser preciso criar uma pasta de reauditoria para rodar páginas ou aplicar OCR
   num documento já corrigido.
2. As correções feitas antes da reextração têm de ser refeitas, quando ainda forem
   necessárias; o histórico permite consultá-las.

## Aplicação

Issue #78.

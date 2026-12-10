# ADR-0030: Título «Preâmbulo» só quando o PDF o tem

1. Estado: aceite; por implementar (issue #71).
2. Data da decisão: 10/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7.
4. Substitui, quando implementado, a linha «Preâmbulo» da tabela em
   `docs/operacao/hierarquia-markdown.md`.

## Contexto

No teste da 0.4.0rc7 na estação Windows (spec #66, observações 5 e 6), muitas convenções
tinham «## Preâmbulo» logo a seguir ao título sem que o PDF o tivesse. Noutras, o título
«Preâmbulo» do PDF não ficava marcado como título.

Na rc7, o título é gerado sempre que há texto antes do articulado e a primeira linha desse
texto não é exatamente «Preâmbulo». A designação gerada fica registada na proveniência,
mas aparece no Markdown e no MAXQDA como se fosse do original.

## Decisão

1. A aplicação deixa de gerar «## Preâmbulo». O texto entre o título do documento e o
   articulado fica sob o título do documento.
2. Quando o PDF tem o título «Preâmbulo», o Markdown marca-o como título de nível 2, também
   nas variações a confirmar com os casos reais (issue #71).
3. A designação editorial «Articulado», usada quando faltam divisão e título nativo antes de
   capítulos posteriores, não é afetada por esta decisão.

## Consequências

1. O Markdown passa a corresponder ao original nos títulos; o MAXQDA deixa de ter um
   segmento «Preâmbulo» em documentos que não o têm.
2. A mudança altera o Markdown: converter ou reauditar para uma pasta de saída nova.
3. A hierarquia descrita no guia muda quando a implementação for integrada.

## Aplicação

Issue #71 (implementação e testes de aceitação com os casos reais).

# ADR-0029: Auditoria sem custo quadrático e PDF interpretado uma só vez

1. Estado: proposto (PR a partir da experiência do PR #63).
2. Data da decisão: 09/12/2026 (António Fula, após o teste no Mac).
3. Revisto para a versão 0.4.0rc8, que é a primeira com as alterações deste ADR.

## Contexto

A conversão para Markdown demorava muito mesmo sem OCR. A experiência do ramo
`experiencia/RADICAL-enxuto-NAO-INTEGRAR` (PR #63, relatório em
`docs/experiencias/enxuto-2026-12-09.md` nesse ramo) mediu onde está o tempo e
encontrou duas causas fora do Docling, na auditoria que corre depois dele:

1. O `dedupe_chars` do pdfplumber 0.11 ordena o resultado com `list.index`, o que é
   quadrático no número de caracteres. Numa página densa (13 000 caracteres) leva
   cerca de 5 s.
2. A referência da completude e a auditoria abriam e interpretavam o mesmo PDF cada
   uma. A interpretação é a parte cara da leitura.

## Decisão

1. `audit.dedupe_chars(page)` dá o mesmo resultado que `page.dedupe_chars()`, mas com
   um índice por identidade, em tempo quase linear. A auditoria e a reparação de
   tabelas passam a usá-lo.
2. `audit.abrir_duas_copias(pdf)` interpreta cada página uma vez e dá à referência da
   completude e à auditoria uma cópia rasa dos objetos, porque ambas os alteram. A
   cópia da referência fecha-se logo depois de lida; a da auditoria fecha-se no fim,
   também quando a conversão falha a meio (um PDF aberto não se renomeia no Windows).
3. Fica fora desta decisão: o layout em ONNX, o corte de funcionalidades e qualquer
   mudança de modelos ou opções do Docling (ver PR #63).

## Consequências

1. Medido no Mac do António (09/12/2026, 24 PDF de `RNC_2026/1_fontes/irct`, uma
   corrida por variante): main 331 s; com esta correção e o resto da experiência,
   221 s só com CPU e 184 s com GPU. Markdown e achados iguais a main nos 24 PDF.
2. Medido no contentor (8 PDF, 168 páginas): a fase depois do Docling passa de 79 s
   para 31 s, com Markdown, achados, completude e estrutura iguais.
3. O código muda, por isso muda a impressão digital da conversão, que
   `policies.fingerprint()` calcula a partir do código e dos perfis (a versão não entra
   no cálculo). A versão passa a 0.4.0rc8 para que a etiqueta corresponda ao código
   instalado. Converter para uma pasta de saída nova, como nas versões anteriores.
4. Limitação: a correção depende de detalhes internos do pdfplumber 0.11
   (`FilteredPage._objects` e `Page._objects`). Os testes em `tests/test_audit_rapida.py`
   comparam o resultado com o do pdfplumber e falham se uma atualização o alterar; os de
   `tests/test_conversao_le_pdf_uma_vez.py` passam pela conversão (`convert_pdf`) e
   verificam a leitura única, o fecho dos ficheiros e o caminho de recurso.
5. Por verificar: o ganho na estação Windows; o teste no Mac não mede o Windows.

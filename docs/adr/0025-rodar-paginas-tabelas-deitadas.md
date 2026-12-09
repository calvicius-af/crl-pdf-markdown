# ADR-0025: Rodar páginas antes de reextrair tabelas deitadas

1. Estado: aceite; implementado e integrado em main (PR #56, 04/12/2026).
2. Data da decisão: 04/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7.

## Contexto

Na conferência da 0.4.0rc6 (Windows), uma página com uma tabela impressa deitada, a 90
graus, saiu no Markdown com linhas e colunas trocadas. A opção **Reler páginas com OCR**
correu sem erro, mas o Markdown ficou igual e a janela não deu sinal nenhum.

Verificação no código e no Docling 2.134 (o que a rc6 instala):

1. O OCR dirigido força OCR de página inteira com o RapidOCR. Substitui o texto, mas o
   modelo de layout e o TableFormer, que reconstroem linhas e colunas, continuam a ver a
   página deitada.
2. O RapidOCR não deteta a orientação da página. No Docling, só o Tesseract o faz, e só
   para o texto.
3. Os leitores de PDF do Docling (docling-parse e PDFium) respeitam a marca de rotação da
   página (`/Rotate`): devolvem texto e imagem no referencial já rodado. Confirmado a
   04/12/2026 com um PDF sintético e com o docling-parse 7.22.2.
4. Quando o OCR terminava com sucesso, a janela só se atualizava, sem mensagem.

## Decisão

1. Nova ação na conferência, **Rodar páginas e reextrair (tabela deitada)**, e na CLI,
   `crl-md ocr-pages --rotate 90|180|270 [--no-ocr]`.
2. A aplicação cria uma cópia temporária do PDF com as páginas escolhidas marcadas como
   rodadas e reextrai só essas páginas com o Docling. O PDF original não muda; a
   impressão digital da fonte e as auditorias continuam a usar o original.
3. As coordenadas das páginas reextraídas voltam ao referencial do PDF original antes
   da publicação, para que o visor lado a lado, a auditoria e as reparações de tabelas
   trabalhem sobre as mesmas posições.
4. O OCR é opcional na rotação (desligado por omissão), porque o texto do PDF costuma
   estar correto. A pasta de modelos só tem de ter os modelos de OCR quando se pede OCR.
5. A janela sugere o sentido pela direção dominante do texto da página (pdfplumber):
   texto a subir pede 90 graus no sentido horário; texto a descer pede 270.
6. Se a reconstrução auxiliar de tabelas (`TABLE_RECONSTRUCTED`) atuar numa página
   rodada, nada é publicado: a grelha desenhada no PDF original lê-se trocada.
7. As duas ações (OCR e rotação) terminam com uma mensagem que diz se o Markdown mudou e
   lembram que a pasta de saída só muda na entrega.
8. A versão publicada regista `rotation` e `reextracted_pages` na revisão, e a operação
   `rodar_paginas` nas opções de extração.

## Consequências

1. Os ficheiros que entram na impressão digital do pipeline (`pipeline.py`,
   `table_repair.py` e outros) não mudam: não é preciso reconverter o corpus.
2. A rotação aplica-se à página inteira. Uma página com texto direito e uma tabela
   deitada fica com o texto direito lido de lado; nesses casos, selecione só as páginas
   da tabela e confira o resultado.
3. Fica por fazer, se o piloto o justificar: alertar na conversão as páginas com texto
   rodado e sugerir esta ação.

## Onde se aplica

1. `src/crl_markdown/page_ocr.py` (`suggest_rotation`, `rotated_copy`, `restore_frame`).
2. `src/crl_markdown/review_app.py` (janela de reextração e mensagem final).
3. `src/crl_markdown/cli.py` (`ocr-pages --rotate`, `--no-ocr`).
4. `docs/operacao/guia-utilizacao.md`.

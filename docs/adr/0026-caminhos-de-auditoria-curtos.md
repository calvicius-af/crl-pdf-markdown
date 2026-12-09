# ADR-0026: Caminhos de auditoria curtos

1. Estado: aceite; implementado e integrado em main (issue #58, PR #59, 09/12/2026).
2. Data da decisão: 07/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7, que é a primeira com as alterações deste ADR.

## Contexto

Na estação CRL, a pasta de saída está numa biblioteca SharePoint sincronizada pelo
OneDrive e já tem cerca de 121 caracteres. Os ficheiros de auditoria criados lá dentro
chegavam a 363 caracteres. O prefixo de caminho estendido (`\\?\`, `caminhos.py`)
resolve a escrita pela aplicação, mas não resolve a sincronização, o Explorador do
Windows nem o Office, que continuam sujeitos ao limite MAX_PATH:

1. 259 caracteres para um ficheiro (260 com o terminador);
2. 247 caracteres para uma pasta (260 menos 12, reservados a um nome 8.3).

As causas eram identificadores longos sem necessidade: o SHA-256 completo (64
caracteres) como chave do documento e da versão, identificadores aleatórios de 32
caracteres, carimbos com fuso horário no nome das decisões e, dentro de cada correção,
a repetição do nome completo do documento e da estrutura `_auditoria/documentos/<família>/`.

A pasta de reauditoria tinha um segundo problema: reauditar uma reauditoria acrescentava
um novo sufixo ao nome anterior (`texto_reauditoria_<data>_reauditoria_<data>`), e o
histórico anterior era copiado pasta a pasta, com caminhos ainda mais profundos.

## Decisão

1. Chave do documento (`correcoes`, `ocorrencias`, `revisoes`, `notas`, `consulta`,
   `versoes`): 16 caracteres hexadecimais do SHA-256 do caminho relativo (64 bits). Os
   JSON continuam a guardar o caminho e os SHA-256 completos; o apontador da versão
   ativa passa a guardar também `relative_source`.
2. Chave da versão em `ocorrencias/<chave>/versoes/`: 16 caracteres.
3. Identificadores aleatórios: 8 caracteres para revisões e publicações, 12 para notas,
   confirmações, decisões e registos de importação.
4. Decisões de revisão: `AAAAMMDDTHHMMSSffffffZ-<12>.json` (a ordem cronológica dos
   nomes mantém-se).
5. Dentro de cada correção, nomes fixos: `cache/doc.*`, `cache_ocr/doc.*`,
   `pub-<8>/doc.md` e `pub-<8>/_auditoria/documentos/doc.*`. O nome real do documento
   fica no `revision.json`, no relatório e no apontador da versão ativa. A publicação
   tem uma só corrida e deixa de ter cópia em `_auditoria/corridas/`.
6. Importação de cópias de revisão: os ficheiros do registo em
   `_auditoria/intercambios/<12>/` ficam com nomes planos (16 caracteres); o caminho
   original está no recibo `importacao.json`.
7. Reauditoria sem destino indicado: pasta irmã `<original>_reauditoria_NN` (01, 02, ...).
   Reauditar uma reauditoria parte sempre do nome original; a data e a hora ficam no
   manifesto da corrida. Decisão do António a 07/12/2026, por ser o sufixo mais curto
   que cabe no limite com o nome `crl2026` mais longo.
8. O histórico humano anterior (revisões, notas e correções) passa para a reauditoria
   num ZIP por documento, `_auditoria/historico-anterior/<chave>.zip`.
9. Sem alterações aos nomes aprovados no ADR-0023 (nomes `crl2026` e pastas por
   família) nem ao nome da pasta `_auditoria`.
10. Pastas de saída já existentes não são migradas (decisão do António a 07/12/2026):
    converte-se para uma pasta nova, como já é prática a cada versão.

## Medição

Pior caso: pasta de saída com 121 caracteres, nome `crl2026` com 61 e família
`portarias_extensao`. O teste `tests/test_caminhos_curtos_aceitacao.py` corre os
comandos reais (conversão, correção, decisão, entrega, reauditoria, correção na pasta
da reauditoria e OCR dirigido) e falha se algum ficheiro passar 259 caracteres ou
alguma pasta passar 247.

| Ficheiro                                          | Antes | Depois |
| ------------------------------------------------- | ----: | -----: |
| Correção: cache                                   |   301 |    191 |
| Correção: relatório da publicação                 |   363 |    222 |
| Correção: manifesto da corrida da publicação      |   311 | (sai)  |
| Ocorrências: versão                               |   287 |    191 |
| Decisão de revisão                                |   277 |    199 |
| Auditoria do documento                            |   239 |    239 |
| Auditoria do documento na pasta de reauditoria    |   274 |    254 |

## Consequências

1. A alteração de `pipeline.py` muda a impressão digital do pipeline: as extrações
   anteriores não são reaproveitadas e é preciso converter para uma pasta nova.
2. As pastas de saída criadas por versões anteriores deixam de ser lidas para correções,
   decisões e histórico de ocorrências.
3. A auditoria de cada documento continua a usar o nome completo
   (`_auditoria/documentos/<família>/<nome>.*`): é o que permite identificar os ficheiros
   sem abrir o JSON. Com o nome mais longo que a nomeação admite (63 caracteres,
   `MAX_NOME`), a pasta de saída pode ter até 139 caracteres; a pasta de reauditoria,
   mais 15, obriga a uma pasta de saída com até 124. A medição acima usou o nome mais
   longo do índice de 2026 (61 caracteres), o que dava 141 e 126. Convém que a pasta de saída fique o mais perto possível da raiz da biblioteca.

## Onde se aplica

1. `src/crl_markdown/validation.py` (`_key`, nome das decisões).
2. `src/crl_markdown/occurrences.py` (`version_key`, confirmações).
3. `src/crl_markdown/revisions.py` (`new_publication`, `publication_files`,
   `copy_extraction`) e `src/crl_markdown/page_ocr.py`.
4. `src/crl_markdown/pipeline.py` (`PUBLICATION_NAME`, `run(..., publication=True)`) e
   `src/crl_markdown/report.py`.
5. `src/crl_markdown/reaudit.py` (`next_destination`, `_archive_history`).
6. `src/crl_markdown/review_exchange.py`, `review_history.py` e `review_app.py`.
7. `docs/operacao/guia-utilizacao.md`.

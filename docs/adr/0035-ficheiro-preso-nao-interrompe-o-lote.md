# ADR-0035: Um ficheiro preso não interrompe o lote

1. Estado: aceite pelo António a 29/12/2026 (juntar as correções de 03/12 na rc9).
2. Data: 29/12/2026.
3. Revisto para a versão 0.4.0rc11.

## Contexto

Numa corrida de 03/12/2026, um «acesso negado» ao gravar o relatório do lote parou a
conversão a poucos documentos do fim. O relatório é reescrito a cada documento; a
sincronização, o antivírus ou o Excel podem segurar o ficheiro por instantes. Os
documentos em falta só apareciam no fim de uma tabela extensa, sem motivo. As correções
foram escritas nesse dia, mas ficaram só no Mac de trabalho.

## Decisão

1. A substituição de ficheiros tenta de novo durante cerca de 6 segundos antes de
   desistir (`caminhos.replace_file`).
2. Se o relatório intermédio do lote continuar preso, a aplicação avisa e segue. É
   refeito no documento seguinte e no fim; no fim, uma recusa continua a ser erro.
3. O relatório tem a secção «Documentos sem Markdown», com o motivo, e a mesma lista em
   `_auditoria/por_processar.csv`. A conferência filtra por «Não processado».
4. O ZIP de apoio guardado na janela de erro leva o registo e os relatórios do lote.
5. Escolher uma subpasta de uma árvore RNC como pasta de trabalho leva à raiz.
6. O bloqueio da pasta já não escreve antes de bloquear: no Windows, abrir uma pasta
   nova em duas janelas ao mesmo tempo dava «Permission denied» em vez de «Esta pasta
   está a ser usada por outra operação».
7. Desde a 0.4.0rc11, as mesmas esperas valem para a entrega, a cópia de revisão, a
   configuração, o relatório de apoio e os XLSX. Mudar o nome de uma pasta falha se um
   só dos seus ficheiros estiver a ser lido (`caminhos.rename_folder`).
8. Desde a 0.4.0rc11, organizar PDF numa partilha Windows que não aceite ligações
   físicas usa a cópia exclusiva, como já acontecia noutros sistemas.

## Consequências

1. Uma pasta sem permissão de escrita demora mais 6 segundos por ficheiro a dar erro.
2. A alteração de `pipeline.py` muda a impressão digital da conversão: é preciso uma
   pasta de saída nova.
3. Ficou de fora a correção dos feriados lidos como números negativos: estava
   incompleta e trocava um falso alarme por outro.
4. É uma hipótese, por confirmar com a mensagem de erro, que isto explique os erros da
   rc8 na estação Windows.

## Aplicação

`src/crl_markdown/caminhos.py`, `locking.py`, `pipeline.py`, `report.py`, `diagnostics.py`,
`workspace.py`, `settings.py`, `app.py`, `review_app.py`;
`tests/test_ficheiro_preso_aceitacao.py`.

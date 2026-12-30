# ADR-0036: Conferência no Mac e conteúdo que o Docling não passava ao Markdown

1. Estado: proposto; pedido de correção do António a 30/12/2026, por confirmar no ensaio.
2. Data: 30/12/2026.
3. Revisto para a versão 0.4.0rc10.
4. Completa os ADR [0025](0025-rodar-paginas-tabelas-deitadas.md),
   [0031](0031-reextrair-documento-com-correcao-ativa.md) e
   [0032](0032-pre-visualizacao-do-markdown-por-omissao.md).

## Contexto

O António conferiu no Mac um lote de 411 documentos convertido com a 0.4.0rc9. A análise
dos relatórios e a reprodução no mesmo Mac mostraram:

1. Com «Preferir separadores: sempre» no macOS, a janela «Corrigir» abria como separador da
   principal; o botão vermelho fechava a principal e a aplicação.
2. «Aprovar» estava apagado em 88 convenções com erros, sem dizer porquê.
3. O OCR leu as tabelas pedidas, mas a leitura de uma segunda página partia da extração
   original e apagava a primeira. Os valores lidos de uma imagem davam novos erros, por não
   existirem no texto do PDF.
4. As tabelas formatadas saíam desalinhadas: as letras pedidas só existem no Windows.
5. As deliberações, retificações e alterações estão na pasta das convenções e não se
   conseguiam isolar no filtro.
6. O Docling classifica alguns trechos como fórmula e deixa o texto vazio. Perderam-se 112
   trechos em 63 documentos: fórmulas de retribuição e títulos «Artigo 2.º» de portarias.
7. Os traços de listas de feriados e de NIPC contavam como números negativos.

## Decisão

1. No macOS, a aplicação recusa os separadores automáticos. Cmd+W fecha a janela ativa;
   Cmd+Q faz as mesmas perguntas que fechar a janela principal. A principal tem um menu
   próprio, porque o que o Tk cria por omissão fechava a aplicação com Cmd+W.
2. «Aprovar» está sempre ativo. Com erros por resolver, mostra-os e pede confirmação; ao
   confirmar, ficam registados como falsos alarmes, em nome de quem revê, e só depois se
   regista a aprovação. A regra «não se aprova com erros por resolver» mantém-se.
3. Uma reextração sem texto corrigido à mão é a base da seguinte. A pergunta do ADR-0031 só
   aparece quando há texto corrigido.
4. Os valores que só existem no OCR das páginas relidas dão um aviso («Valores lidos por
   OCR»), e não um erro. Um valor que o OCR não leu continua a bloquear.
5. As tabelas saem numa grelha alinhada, ajustada à largura do painel. Uma linha do Markdown
   pode ocupar várias linhas da vista; um mapa interno liga as duas. Substitui o ponto 1 da
   secção «Aplicação» do ADR-0032.
6. O filtro «Família» inclui os tipos de documento de cada pasta («Só: …»).
7. Quando o Docling não dá texto, usa-se o que leu no PDF. Uma fórmula recuperada dá um
   aviso, porque os traços de fração se perdem, e fica numa linha própria.
8. Não contam como negativos: o traço antes de uma data por extenso ou de um ordinal, e a
   marca de lista isolada no início da linha do PDF, fora de tabelas. Neste último caso, o
   PDF não permite distinguir a marca de um sinal: aceita-se o que o Markdown tiver.
9. «Reauditar lote» passa para a pasta nova as decisões e as correções que incidem sobre o
   mesmo PDF e exatamente o mesmo texto, sem alertas que não existissem na altura. A decisão
   conserva o nome, as notas e a data de quem decidiu (`carried_from`). O que não passa é
   indicado pelo nome e pelo motivo (`_auditoria/passagem.json`). A pasta anterior não muda.

## Consequências

1. O Markdown dos documentos com trechos perdidos muda. Para os corrigir num lote já
   convertido basta «Reauditar lote»: a extração está guardada e não se repete.
2. Uma correção feita sobre um texto que mudou, ou depois de OCR, tem de ser repetida na
   pasta nova. A reauditoria pela linha de comandos continua sem passar decisões.
3. Mais documentos ficam «Rever», por terem fórmulas a conferir.
4. Um valor negativo escrito como marca de lista, fora de uma tabela («- 500» no início da
   linha), deixa de ser conferido.
5. Uma linha de tabela que o Docling não leu continua a ser um erro, a corrigir à mão.

## Aplicação

`passagem.py`, `janelas.py`, `pre_visualizacao.py`, `review_app.py`, `app.py`, `ui_labels.py`, `audit.py`,
`document.py`, `page_ocr.py`, `revisions.py`, `pipeline.py`, `isolamento.py`;
`tests/test_conferencia_rc10.py`, `tests/test_perdas_e_sinais_aceitacao.py`.

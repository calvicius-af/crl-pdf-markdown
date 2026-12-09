# ADR-0023: Esquema de nomes `crl2026` e o que fica nos metadados

1. Estado: aceite.
2. Datas das decisões: 30/11/2026, 02/12/2026 e 03/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7, com a regra do ACCG (issue #45, 09/12/2026).
4. Substitui, neste repositório, o esquema do ADR-0022 do `crl-app-cct` como omissão.

## Contexto

Os ficheiros sincronizados do SharePoint e do OneDrive ultrapassavam o limite de 260
caracteres do Windows, e o MAXQDA aceita nomes de documento até 63 caracteres. O esquema
`adr0022` tinha o tipo por extenso, o âmbito com três letras, o número da portaria e o
sufixo `+N`, e gerava nomes longos. A 03/12/2026 foi apresentado um quadro alternativo
com tipo, subtipo (DEL, RET, AV) e número da portaria no nome; a comparação está em
`docs/maxqda/tipologia-e-exemplos.md`, secção 11.3.

## Decisão

1. O nome é
   `{ANO}_{NBTE}_{ÂMBITO}_{FAMÍLIA}_{SEQ}_{OBRA}[_{VERSÃO ABRANGIDA}]_{SIGLA EMP}-{SIGLA SIND}`,
   com no máximo 63 caracteres (30/11/2026). Nos avisos, cessações e portarias PCT ou
   PRT sem outorgantes, o marcador do tipo ocupa o lugar das duas siglas. Por exemplo,
   o nome da PCT 335 termina em `_PCT`.
2. Âmbito `P`, `S` ou `A`; família `C`, `E`, `D`, `X`, `J` ou `V` (30/11/2026; `V` aprovada
   a 02/12/2026).
3. OBRA é o código DGERT com 6 dígitos. Nos ACEP sem código DGERT é `EP` + número do
   acordo com 3 dígitos + ano (`EP001-2026`); nos ACCE, `CE` + número + ano
   (`CE057-2025`); nos acordos coletivos de carreiras gerais (ACCG), `CG` + número do
   acordo com 3 dígitos + ano (`CG001-2009`).
   Confirmado a 03/12/2026 para os ACEP, embora a variável de código do MAXQDA fique
   vazia (ADR-0024). Regra do ACCG aprovada a 03/12/2026; só existiu um ACCG até hoje.
4. Retificações e deliberações não são versões; levam a versão a que se referem, como as
   famílias E e D (30/11/2026).
5. A versão de uma convenção é obra + data de publicação AAAAMMDD + `C` ou `P`, com SEQ
   quando a mesma obra tem duas versões no mesmo dia (02/12/2026).
6. O nome usa a família documental. O tipo, o subtipo, o número da portaria e os restantes
   outorgantes são informação de metadados (03/12/2026). Na rc6, o XLSX do SharePoint
   já exporta `Tipo de documento` (a classificação disponível, que pode incluir o subtipo)
   e `Outorgantes`. Colunas próprias para o subtipo, o número da portaria e o âmbito
   regional estão por implementar. Para o MAXQDA, o gerador previsto inclui tipo, subtipo
   e número e ano da portaria. A definição da variável regional fica para depois.
   [ADR-0024](0024-variaveis-de-documento-maxqda.md) ·
   [Especificação do gerador](https://github.com/calvicius-af/crl-pdf-markdown/issues/47)
7. Ano, sequencial e código DGERT são as referências principais. As siglas ajudam a
   identificar os ficheiros na transição para uma futura base de dados (03/12/2026).

## Consequências

1. Nomes de 30 a 61 caracteres no índice de 2026 (média 42); ficheiros antigos passam a `crl2026`
   com `crl-md migrate-names`.
2. Uma deliberação e uma retificação da mesma versão têm nomes com a mesma forma, mas
   SEQ diferentes (exemplo: 036 e 220 de 2026, TAP-SITAVA); o tipo está nos metadados.
3. Convenções diferentes das mesmas entidades distinguem-se só pela OBRA (30 pares de
   siglas e 64 documentos no índice de 2026; sinalização proposta no issue #44).
4. A regra do ACCG está no código desde 09/12/2026 (issue #45). O teste com o ACCG real
   fica para quando um índice o trouxer; os testes usam o número 1/2009 como hipótese de
   trabalho, a confirmar.

## Aplicação da regra do ACCG (09/12/2026, issue #45)

1. Um documento é ACCG quando o tipo publicado começa por `ACCG`, quando um `ACT` tem
   «acordo coletivo de carreiras gerais» no título, ou quando um aviso de alteração ou
   de deliberação da comissão paritária refere «acordo coletivo de carreiras gerais» ou
   `ACCG` no título, nos outorgantes, no documento em vigor ou no documento alterado.
   A simples menção de «carreiras gerais» não basta, porque um ACEP municipal pode
   referir os trabalhadores das carreiras gerais; um título com «acordo coletivo de
   empregador público» é sempre ACEP. Tipos internos: `ACCG`, `ACCG-ALT` e
   `ACCG-DELI`, família `C`, âmbito `A`.
2. A regra do ACCG precede a do ACEP. O título destes avisos refere «empregadores
   públicos», e sem esta ordem o aviso receberia `EP001-2009`, sem qualquer aviso.
3. As pastas de trabalho guardam a sua cópia de `tipologias_documentais.json` e a
   aplicação não a substitui. Para uma pasta com regras anteriores (versão `2026-10-16.1`),
   o código converte em ACCG um aviso que a regra de ACEP classificou, quando o contexto
   tem a designação do ACCG; um tipo publicado `ACEP` nunca é alterado; a regra fica registada com o sufixo `+carreiras_gerais`.
4. O índice de 2026 não tem nenhum documento com a designação do ACCG; a regra
   não altera nenhum nome desse índice.

## Aplicação

`src/crl_markdown/nomeacao.py`, `src/crl_markdown/tipologias.py`,
`src/crl_markdown/vocabularios/tipologias_documentais.json`, `docs/organizacao-rnc.md`,
`docs/README_Organizacao_pastas_sharepoint.md` e `docs/maxqda/tipologia-e-exemplos.md`.

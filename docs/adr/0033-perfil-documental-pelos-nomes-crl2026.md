# ADR-0033: Perfil documental pelos nomes `crl2026`, com o título como recurso

1. Estado: proposto (PR da rc8, issue #67); aplica a decisão de implementação 1 da spec #66.
2. Data: 10/12/2026.
3. Revisto para a versão 0.4.0rc8.
4. Completa o [ADR-0023](0023-esquema-de-nomes-crl2026.md) e a política
   `perfis_auditoria.json` (versão 2026-12-10.1).

## Contexto

O perfil documental decide que controlos se aplicam a um documento: a nota de depósito
do art. 494.º CT e o articulado próprio. Vem do catálogo da pasta de trabalho quando o
nome do PDF tem um registo único; senão, vem do nome do ficheiro. Até à rc7, o
reconhecimento pelo nome só conhecia o esquema antigo (`_PE_`, `_CES-VIG_`,
`_ACEP-DELI_`). Com nomes `crl2026` o perfil ficava «desconhecido», que aplica os dois
controlos. No teste da rc7 na estação, portarias e cessações pediam a nota de depósito
e deliberações apareciam como estrutura não reconhecida (spec #66, observações 1 e 3).

O nome `crl2026` tem a família e o âmbito, mas não distingue tudo:

1. uma retificação e uma deliberação da mesma versão têm nomes com a mesma forma
   (ADR-0023, consequência 2); são as únicas da família `C` que levam a versão
   abrangida (`_537-2024`);
2. uma convenção e a sua alteração têm nomes com a mesma forma; o tipo está nos metadados.

## Decisão

1. O catálogo continua a ter precedência. Sem registo, o perfil vem do nome `crl2026`:
   família `E` portaria, `X` cessação de vigência, `V` aviso, `D` adesão, `J` acórdão.
2. Na família `C`, onde o nome não basta, a aplicação lê o título do documento (as
   primeiras linhas, antes do primeiro cabeçalho estrutural):
   1. com versão abrangida: retificação se o título disser «retificação», senão
      deliberação da comissão paritária;
   2. sem versão abrangida: alteração se o título disser «alteração» ou «alterações»,
      senão convenção; pública com âmbito `A`, privada com `P` ou `S`.
3. Os nomes do esquema antigo continuam a dar o mesmo perfil.
4. O relatório regista a origem do perfil (`catalogo_rnc` ou `nome_canonico`) e a
   janela de conferência mostra-a junto ao perfil: «(pelo catálogo)» ou «(pelo nome do
   ficheiro)».
5. A política de auditoria passa à versão 2026-12-10.1, para que «Reauditar lote» aplique
   os controlos certos às pastas existentes.

## Consequências

1. Portarias, cessações, avisos e deliberações com nomes `crl2026` deixam de pedir a nota
   de depósito; uma deliberação sem articulado recebe o aviso informativo de documento
   declarativo.
2. Uma convenção cujo título fale de alteração sem o ser fica com o perfil de alteração,
   que não exige articulado completo. Os controlos de conteúdo continuam todos ativos.
3. Fica por confirmar na estação se os PDF afetados no teste da rc7 tinham registo no
   catálogo (hipótese de trabalho da spec #66): a janela mostra agora a origem.

## Aplicação

`src/crl_markdown/tipologias.py` (`perfil_documental`), `src/crl_markdown/policies.py`,
`src/crl_markdown/pipeline.py`, `src/crl_markdown/review_app.py`,
`tests/test_perfil_crl2026_aceitacao.py`.

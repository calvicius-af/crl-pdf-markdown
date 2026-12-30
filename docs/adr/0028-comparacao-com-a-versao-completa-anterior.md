# ADR-0028: Comparação com a versão completa anterior

1. Estado: aceite; fase 1 implementada (PR #25). Alterado pelo
   [ADR-0038](0038-comparar-versoes-na-aplicacao.md) nos pontos 1, 3, 5, 6 e 7 da
   decisão e no ponto 2 das consequências. O critério que decide que convenções se
   comparam está agora no ADR-0038. O texto abaixo é o original.
2. Data da decisão: 27/11/2026 (António Fula).
3. Revisto para a versão 0.4.0rc12.
4. Registado a 09/12/2026 (issue #46). Até aqui, esta decisão só estava no
   [guia de comparações](../operacao/comparacoes.md).

## Contexto

Cada revisão global publicada no ano tem de ser comparada, cláusula a cláusula, com a
versão completa anterior da mesma convenção. O `crl-app-cct` tinha um comparador
(`cct/diacronia.py`), mas a escolha automática do par estava fixa em 2025 e falhava com
os nomes que a equipa dava às pastas. Não existem índices BTE de 2025 e anteriores, por
isso a versão anterior não pode ser localizada nem descarregada automaticamente.

Num ensaio (ANIPC 29/2023 com 191/2026), 20 das 28 alterações encontradas eram só de
forma: espaço depois de «1-» e grafia anterior ao Acordo Ortográfico. O limiar de 0,995
do comparador original dava como iguais cláusulas em que só mudava um valor.

## Decisão

1. A aplicação cria uma pasta por revisão global em `3_analise/comparacoes`, com o nome
   do ficheiro e uma cópia do PDF atual verificada pelo SHA-256
   (`prepare-comparisons`), e escreve `pendentes.csv` com o que falta.
2. A versão anterior é descarregada à mão pela equipa e posta na pasta da convenção.
3. `compare` produz um Excel por pasta (folhas Comparação, Resumo e Proveniência).
4. «Igual» exige texto igual (sem contar acentos, maiúsculas e espaços repetidos), em
   vez do limiar de 0,995.
5. Há uma classe `alteracao_formal` para diferenças só de espaçamento, pontuação,
   translineação ou grafia anterior ao Acordo Ortográfico.
6. Se o PDF já foi convertido na mesma pasta RNC, a comparação usa essa extração
   Docling; senão, lê o PDF com pdfplumber e avisa na Proveniência.
7. Ficam para fases seguintes, por aprovar: descarga automática da versão anterior
   (exige os índices dos anos anteriores), acesso na interface gráfica e variáveis
   MAXQDA derivadas da comparação (issue #39).

## Consequências

1. A comparação depende de a equipa pôr a versão anterior certa na pasta; quando o
   documento anterior é uma alteração parcial, é preciso subir a cadeia até ao último
   texto completo.
2. As pastas criadas antes pela equipa, com outros nomes, não são tocadas.
3. Os limiares de emparelhamento do `crl-app-cct` mantêm-se: 0,5 para o mesmo número,
   0,8 para o título e 0,75 para renumerações.

## Onde se aplica

1. `src/crl_markdown/comparacoes.py` (pastas e `pendentes.csv`).
2. `src/crl_markdown/diacronia.py` (emparelhamento e classificação).
3. [Guia de comparações](../operacao/comparacoes.md).

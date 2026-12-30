# ADR-0037: Reler tabelas e frações no PDF

1. Estado: proposto.
2. Data: 30/12/2026.
3. Revisto para a versão 0.4.0rc11.

## Contexto

Conferiram-se no PDF os 65 documentos bloqueados de um lote de 411. O texto quase nunca
faltava: estava no sítio errado. Repetiam-se cinco padrões.

1. Tabelas deitadas, com linhas e colunas trocadas.
2. Rótulos que ocupam várias linhas, postos na linha errada ou perdidos.
3. O algarismo dos milhares na célula ao lado («1» e «163,87»).
4. Frações sem o traço, muitas sem alerta, porque o Docling as marca como texto normal.
5. «Nível III» lido «Nível I»: em corpo muito pequeno, a remoção de letras repetidas
   apagava letras verdadeiras. Também não havia alerta.

O PDF tem a informação que falta: os traços das células e o traço da fração. A
reconstrução que já existia só se aplicava a tabelas com mais de 8 colunas.

## Decisão

1. Cada tabela do Docling que coincide com uma única grelha desenhada é relida por ela
   (`releitura.read_grid`). A direção do texto decide se a tabela está deitada.
2. A releitura só substitui a do Docling se todas as condições se cumprirem:
   1. todas as letras do PDF dentro da moldura ficam na releitura;
   2. nenhuma letra lida pelo Docling se perde;
   3. não há algarismos fora das células;
   4. numa tabela direita, não há menos linhas, nem células que juntem o que o Docling tinha
      em linhas diferentes. Pode haver menos colunas se as linhas forem as mesmas: é uma
      coluna que o Docling inventou.

   A quarta condição não se aplica quando o próprio Docling juntou vários valores numa célula
   e tem um só noutra da mesma linha: a grelha é então a melhor prova.
3. Uma tabela substituída dá só uma informação. Passa a aviso se a própria grelha levantar
   dúvidas: vários valores numa célula, valores sem qualquer designação ou vários níveis
   juntos. Uma tabela não relida com vários valores numa célula para um só noutra dá aviso.
4. Uma nota escrita dentro da moldura e fora das células sai num parágrafo depois da tabela.
5. Uma fração com traço escreve-se «(numerador) / (denominador)», numa linha própria. Só
   substitui texto que tenha exatamente os mesmos sinais. Se não houver correspondência, ou
   se um termo estiver incompleto, o texto não muda e há um aviso.
6. Uma fórmula que no PDF já está numa só linha deixa de dar aviso.
7. Uma letra só conta como repetida se outra igual a cobrir em pelo menos 30 % da área.
8. Duas linhas seguidas sem colunas em comum (o rótulo numa, o valor na outra) juntam-se se o
   Docling as tiver juntas, célula a célula. O cabeçalho pode vir partido em três.
9. Um texto do Docling que está dentro da grelha, e que a tabela relida já contém, não se
   repete em parágrafo.
10. As letras a 180 graus leem-se direitas.
11. Uma tabela sem traços, com uma coluna que só diz «(Eliminada.)», «(Revogada.)» ou
    «(Inalterada.)», é um conjunto de cláusulas: escreve-se como texto, pela ordem do PDF.
12. A alínea ou o número que o Docling separou do texto do item volta sempre a ele. Antes,
    «2.º ciclo» parecia já ter número próprio e a alínea «b)» perdia-se sem aviso.
13. O hífen invisível (U+00AD) no meio de uma palavra sai do texto.
14. «ANEXO …», «Deve ler-se:» e «Onde se lê:», quando o Docling os toma por cabeçalho,
    voltam ao início da sua página.

## Alternativas

1. Reler só as tabelas com alerta: deixava de fora a maior parte das que mudam, incluindo
   as de documentos sem alertas.
2. Trocar o modelo de tabelas do Docling: mudava também as tabelas que estão certas.

## Consequências

1. O Markdown de vários documentos muda, incluindo alguns já aprovados. «Reauditar lote»
   indica-os como «por repetir» (ADR-0036). A impressão digital da conversão muda.
2. Ficam por resolver as tabelas em imagem (precisam de OCR), as que não têm traços e as que
   têm traços a menos. Uma tabela em escada pode ficar com os rótulos na linha errada.
3. A leitura de uma tabela pela grelha não substitui a conferência humana.

## Aplicação

`releitura.py`, `table_repair.py`, `document.py`, `pipeline.py`, `audit.py`, `policies.py`;
`tests/test_releitura_aceitacao.py`.

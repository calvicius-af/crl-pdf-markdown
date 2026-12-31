# ADR-0038: Comparar versões de uma convenção na aplicação

1. Estado: proposto. António Fula aceitou os pontos 1 a 4 em 29/12/2026 e pediu o
   desenvolvimento em 30/12/2026, depois de ler os restantes na
   [especificação](https://github.com/calvicius-af/crl-pdf-markdown/issues/82). Em
   30/12/2026, depois do ensaio, decidiu também as regras do ponto 7 sobre vírgulas e
   cláusulas renumeradas, aceitou o formato do `leitura.docx` e confirmou que uma
   convenção «e texto consolidado» pode servir de versão completa anterior.
2. Data: 30/12/2026.
3. Revisto para a versão 0.4.0rc12.
4. Altera o [ADR-0028](0028-comparacao-com-a-versao-completa-anterior.md) nos pontos 1, 3,
   5, 6 e 7, e na consequência 2.

## Contexto

A comparação do ADR-0028 dizia que cláusulas mudaram, mas não que número ou alínea, nem em
que página do BTE. A versão anterior nunca passava pela extração da aplicação. O António
desenhou duas skills para o Copilot (comparador, motor 0.3.0-beta, e marcador para o
MAXQDA, 0.1.1) com essas respostas. As restrições da organização à instalação de
bibliotecas Python impediram que corressem de forma estável.

## Decisão

1. **Um só motor**, o da aplicação, que evolui. O das skills não é mantido em paralelo.
2. **As duas versões passam pela extração da aplicação** e podem ser conferidas. A versão
   anterior é convertida para uma área separada, `2_processamento/comparacoes`, que não se
   mistura com as convenções do ano.
3. **As pastas usam o nome `crl2026`.** As pastas da equipa com outros nomes são associadas
   pelo número do documento, BTE e ano, e não são apagadas, movidas nem renomeadas. As
   versões anteriores que lá estejam são copiadas com verificação. O que não é seguro fica
   em `pastas_por_decidir.csv`.
4. **Botão «Comparar versões…»** na janela. Cada passo tem um comando equivalente, com a
   mesma função.
5. **Correspondência** por fases (identificador, texto igual, texto semelhante, título),
   só entre pares recíprocos e com margem face ao segundo candidato. Limiares: 0,50 para o
   mesmo identificador, 0,75 para a semelhança, 0,80 para o título, 0,035 de margem. O que
   as regras não decidem fica «Por validar».
6. **Dois níveis**: cláusula, artigo ou anexo; e, dentro de cada um, números, alíneas,
   parágrafos, tabelas e fórmulas. Renumeração e deslocação são atributos à parte do texto.
7. **Alteração só na forma** inclui a grafia anterior ao Acordo Ortográfico, espaços,
   pontuação e translineação. Um algarismo ou um acento diferente nunca é forma («é» e
   «e», «país» e «pais»), exceto os acentos que o Acordo retirou e as palavras em
   maiúsculas. Uma vírgula acrescentada, retirada ou deslocada no meio do texto também é
   alteração de conteúdo, porque pode mudar o sentido da frase. O sinal que fecha um número
   ou uma alínea («;» ou «,») continua a ser forma. Uma cláusula que só muda de número, com
   o mesmo conteúdo, fica **«Renumerada»**. Se algum dos seus números mudar, fica
   «Alterada», mesmo que também tenha sido renumerada.
8. **Fórmulas e tabelas com células fundidas** ficam sempre por validar, mesmo com texto
   igual: a leitura pode perder um expoente ou trocar uma célula nas duas versões.
9. **Uma cláusula sem par só é «Nova» ou «Eliminada»** depois de a equipa confirmar que os
   dois textos são integrais. A confirmação vale para aqueles dois ficheiros.
10. **Página do BTE** lida no rodapé do PDF. Só é indicada quando as linhas da parte
    aparecem numa única página. Numa parte que ocupa várias páginas, contam também as que
    ficam entre a primeira e a última assim localizadas. Sem linhas localizadas, fica em
    branco.
11. **Quatro ficheiros por pasta**, com nomes curtos: `clausulas.xlsx`, `leitura.docx`,
    `tecnico.xlsx` e `resultado.json`. O resultado tem uma impressão digital que não
    depende da data nem do computador.
12. **Leitura simples do PDF** (pdfplumber) só a pedido explícito, `--leitura-simples`.
13. **Marcas para o MAXQDA** em QDPX, só para cláusulas, artigos e anexos alterados, novos
    ou por validar, e só se nenhuma das versões mudou depois da comparação. A confirmação com uma exportação
    REFI-QDA do projeto é recomendada, não obrigatória. A aplicação nunca gera MQDA nem MQEX.
14. Não há bibliotecas novas nem alterações à extração: os lotes já convertidos servem.

## Que convenções se comparam, e o que se anota

Prática do CRL, definida pela coordenação e transmitida por António Fula em 30/12/2026.
Quem decide é a expressão no título do índice do BTE.

| Expressão no título     | Compara-se com a última versão completa | O que se anota                        | Índice de 2026 (BTE 1 a 41) |
| ----------------------- | --------------------------------------- | ------------------------------------- | --------------------------- |
| «Revisão global»        | Sim                                     | O que mudou e o sentido da mudança    | 41                          |
| «/ texto consolidado»   | Sim                                     | O que mudou                           | 12                          |
| «e texto consolidado»   | Não                                     | As alterações, destacadas no início   | 33                          |

Se o título tiver «Revisão global» e «texto consolidado», conta como revisão global. As
alterações sem texto consolidado também não se comparam.

**Na 0.4.0rc12.**

1. A aplicação escolhe as convenções por este critério e mostra-o na janela e no
   `pendentes.csv`, com o que há a anotar.
2. As «e texto consolidado» são contadas à parte. Podem servir de versão completa anterior
   de outra convenção; nesse caso, só se usa o seu texto consolidado.

**Fica para depois.**

1. **Sentido dos valores (subiu, desceu).** Pode ser calculado por regra quando só muda um
   número e o resto do texto é igual. Exige ensaio com casos reais, sobretudo em tabelas.
2. **Melhorou ou piorou.** É uma avaliação humana: um valor que sobe pode ser desfavorável,
   como num período de trabalho. A aplicação não a deve propor. Falta decidir onde se
   regista, por exemplo num código do MAXQDA.
3. **Ignorar o texto consolidado nas «e texto consolidado».** Hoje, o Markdown destas
   convenções contém a publicação inteira. Retirar essa parte muda a conversão, a
   conferência e a contagem do que falta no texto, por isso precisa de uma decisão própria.
   Até lá, a equipa ignora-a na análise.

## Diferenças face às regras das skills

1. A skill só dava uma parte como nova se todas as da outra versão estivessem associadas.
   Aqui basta que nenhuma parte sem par da outra versão tenha o mesmo identificador, um
   título parecido, semelhança de 0,5 ou risco de extração. Sem isto, uma só dúvida punha
   todas as cláusulas novas por validar.
2. A deslocação mede-se pela maior sequência que manteve a ordem, e não por qualquer
   inversão. Mover uma cláusula deixa de assinalar todas as outras.
3. Uma alínea nova dentro de uma cláusula com par não depende da confirmação do ponto 9.
4. Um candidato que já tem outro par claramente melhor não conta como dúvida.
5. As páginas são procuradas no PDF, sem o extrator da skill.
6. Na skill, uma cláusula só renumerada era «Alterada» e uma vírgula era forma. O ponto 7
   da decisão muda as duas regras. Uma cláusula que mantém o número, mas em que números ou
   alíneas foram renumerados, continua «Alterada».

## Consequências

1. O Excel anterior (`<pasta>_comparacao.xlsx`) não é apagado nem atualizado. Refaça a
   comparação para ter os ficheiros novos.
2. Um erro de extração pode aparecer como alteração. Convém conferir as duas versões
   antes, sobretudo tabelas e fórmulas.
3. As marcas dependem de o MAXQDA guardar o texto do Markdown como nos ensaios de
   07/12/2026 (MAXQDA 27.0.0, marcador da skill) e de 30/12/2026 (ficheiro desta versão),
   ambos com um documento. As cláusulas renumeradas têm um subcódigo próprio, acrescentado
   depois do segundo ensaio.
4. Quando as regras do motor mudam, as comparações já feitas ficam assinaladas como
   desatualizadas e têm de ser refeitas antes de gerar marcas.
5. Ficam por fazer a descarga automática da versão anterior e as variáveis MAXQDA derivadas
   da comparação ([issue #39](https://github.com/calvicius-af/crl-pdf-markdown/issues/39)).

## Onde se aplica

1. `comparacoes.py` (pastas, conversão e percurso) e `comparacoes_app.py` (janela).
2. `extracoes.py`, `unidades.py` e `paginas.py` (da conversão às partes a comparar).
3. `diacronia.py` (motor), `comparacao_saidas.py` (ficheiros) e `marcacao.py` (QDPX).
4. [Guia de comparações](../operacao/comparacoes.md).

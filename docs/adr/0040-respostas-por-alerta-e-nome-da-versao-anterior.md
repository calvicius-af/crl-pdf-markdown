# ADR-0040: Uma resposta por alerta e nome próprio da versão anterior

1. Estado: aceite por António Fula em 31/12/2026: o pedido de responder a cada alerta e o
   nome das versões anteriores (ponto 4). A forma dos pontos 1 a 3 está proposta.
2. Data: 31/12/2026.
3. Revisto para a versão 0.4.0rc14.
4. Altera o [ADR-0036](0036-conferencia-no-mac-e-conteudo-por-ler.md) na aprovação de
   documentos com alertas e o [ADR-0038](0038-comparar-versoes-na-aplicacao.md) no nome das
   versões anteriores.

## Contexto

Ao aprovar um documento com alertas, todos ficavam registados como falsos alarmes, mesmo
quando a pessoa tinha corrigido o texto. É o caso de uma tabela refeita à mão: o alerta
continua, porque compara o Markdown com a leitura automática do PDF, mas não é falso.

Nas comparações, o Markdown da versão anterior tinha o nome da convenção atual, seguido de
`_ANT-`. Um documento de 2024 parecia ser de 2026.

## Decisão

1. **Responder aos alertas…** mostra todos os alertas do documento. Cada um tem a sua
   resposta e a sua nota. A mesma resposta pode ser aplicada a vários.
2. Há duas respostas: «Corrigido à mão» e «Falso alarme». A primeira só é possível se o
   texto for diferente do da extração.
3. Aprovar um documento com erros abre essa janela. Só se aprova com todos os alertas
   respondidos. A nota da decisão resume as respostas. Uma resposta dada pode ser mudada
   depois, o que pede nova aprovação.
4. O Markdown da versão anterior segue o esquema `crl2026` com o seu próprio ano e BTE,
   lidos no PDF. O número do documento só se escreve se o índice o confirmar pela data; se
   não, fica `000`. O código IRCT liga as duas versões. A aplicação guarda o par e
   mostra-o; o nome não o repete.

## Alternativas

1. Acrescentar ao nome da versão anterior a referência da atual: o nome fica comprido e só
   pode indicar um par.
2. Usar o nome do PDF dado pela equipa: não segue uma regra única.

## Consequências

1. As respostas antigas mantêm-se como estavam. Um «falso alarme» registado antes desta
   versão pode corresponder a um texto corrigido.
2. As versões anteriores já convertidas mantêm o nome e as decisões. A aplicação reconhece
   os ficheiros pelo conteúdo (SHA-256), por isso os dois nomes podem coexistir.
3. A nota fica no registo da conferência, e não no Markdown entregue.

## Onde se aplica

`alertas_app.py`, `review_app.py`, `revisions.py`, `comparacoes.py` (`nome_anterior` e
`pares`), `paginas.py` (`identificar`) e os guias de
[utilização](../operacao/guia-utilizacao.md) e de [comparações](../operacao/comparacoes.md).

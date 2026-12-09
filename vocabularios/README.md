# Siglas e vocabulários consolidados

Revisto para a versão 0.4.0rc7 (09/12/2026). As decisões sobre siglas estão no
[ADR-0027](../docs/adr/0027-siglas-fonte-unica-e-diario.md), que completa o
[ADR-0017](../docs/adr/0017-regra-de-desambiguacao-de-siglas.md).

As regras sobre avisos públicos (ACEP/ACCE), deliberações e cessações estão no
[contexto de tipologias](../src/crl_markdown/vocabularios/tipologias_documentais.md),
com um [vocabulário JSON executável](../src/crl_markdown/vocabularios/tipologias_documentais.json).
Ambos são instalados em `0_gestao/vocabularios` da pasta RNC.

## Fonte única das siglas: `lista_siglas_global.csv`

Decisão de 2026-11-26: a
[lista_siglas_global.csv](../src/crl_markdown/vocabularios/lista_siglas_global.csv)
é a fonte única das siglas. Reúne entidades da DGERT, da administração pública
(INE S.13) e das listas do CRL de 2025, com o âmbito SPE quando se aplica.
Desde 2026-12-02 há uma só cópia dela no repositório, dentro do pacote da
aplicação, onde serve de semente às pastas de trabalho.

O `../siglas.csv` e a cópia em `../src/crl_markdown/vocabularios/siglas.csv` são
derivados dela e não se editam à mão. Para os regerar depois de mudar a lista:

```text
python scripts/gerar_siglas_da_lista_global.py src/crl_markdown/vocabularios/lista_siglas_global.csv --saida siglas.proposta.csv --manifesto siglas.proposta.manifest.json
```

Compare a proposta com o `siglas.csv` ativo e substitua os dois ficheiros
derivados e os manifestos. Um teste falha se o `siglas.csv` não for exatamente
o que a lista gera.

Regras da conversão:

1. cada entidade dá uma linha, e cada rótulo CRL (`rotulos_crl`) dá outra com a
   mesma sigla;
2. uma entidade com pendentes na coluna `revisao` fica `por_confirmar`, e a
   nomeação não usa a sigla dela;
3. o mesmo nome com siglas diferentes em fontes diferentes fica com a sigla da
   fonte com prioridade: primeiro a DGERT, depois o INE, por fim o CRL. As
   linhas das outras fontes para esse nome saem (decisão de 2026-11-26);
4. freguesias e outras entidades do INE cujos nomes só diferem num acento ou num
   espaço são entidades diferentes e coexistem: Lousa e Lousã, Tabua e Tábua,
   Agualonga e Água Longa. A nomeação distingue-as pela grafia exata do nome
   (`chave_grafia`), e uma terceira grafia do mesmo nome fica pendente;
5. o mesmo nome com siglas diferentes na mesma fonte fica `ambigua` e bloqueia a
   nomeação. Numa organização, uma diferença de acento é um erro de registo, não
   outra entidade;
6. duas entidades cuja sigla fica igual depois de a nomeação retirar hífenes e
   acentos ficam `ambigua`;
7. uma entidade com `estado` `Desativada` não entra no `siglas.csv`;
8. o mesmo nome com siglas diferentes numa organização: a entidade ativa fica e a
   `Extinta` sai. Se todas estão extintas, saem todas (decisão de 2026-11-27).

Freguesias com nomes muito semelhantes levam o distrito na sigla
(`JF-LOUSA-BRAGANCA`, `JF-LOUSA-COIMBRA`), ou o concelho quando o distrito é o
mesmo (`JF-TRAVASSOS-FAFE`). A sigla tem até 25 caracteres depois de normalizada,
o limite que a nomeação aceita.

Quando a CAOP tem várias freguesias com o mesmo nome e a lista do INE só uma linha,
cada freguesia entra com o concelho no nome (`Freguesia de Mosteiro - Oleiros`,
`JF-MOSTEIRO-CASTELO-BRANCO`, fonte `Administração pública (CAOP 2024.1)`), e a
linha do INE fica com uma nota em `revisao`. Um documento que só diga
`Freguesia de Mosteiro` recebe então um aviso para confirmar qual é, sem bloquear
`Freguesia de Mosteirô`.

## Fonte e derivados na pasta de trabalho

| Ficheiro em `0_gestao/vocabularios/` | Classe                                     | Quem escreve                       |
| ------------------------------------ | ------------------------------------------ | ---------------------------------- |
| `decisoes_siglas.csv`                | fonte (diário da equipa, só acrescentado)  | janela «Aprovar siglas pendentes…» |
| `lista_siglas_efectiva.csv`          | derivado: semente da aplicação mais diário | a aplicação                        |
| `siglas.csv`, `siglas.manifest.json` | derivados da lista efectiva                | a aplicação                        |
| `anteriores/<data e hora>/`          | cópias de segurança dos derivados          | a aplicação                        |

A semente é a lista que vem dentro da aplicação. A lista nunca é copiada para a
pasta de trabalho como fonte. O manifesto guarda o hash da semente, do diário e
do `siglas.csv`; quando algum muda, a aplicação regera os derivados ao abrir a
pasta e volta a aplicar o diário por ordem, com as datas originais. Um
`siglas.csv` de uma versão anterior da aplicação, ou editado à mão, fica em
`anteriores/` e deixa de estar em uso.

As decisões da estação passam para a semente com
`python scripts/acrescentar_siglas.py --diario <pasta>/decisoes_siglas.csv --siglas siglas.csv --siglas src/crl_markdown/vocabularios/siglas.csv`.
Integrar o mesmo diário duas vezes não muda a lista. O diário é reaplicado
uma decisão de cada vez, pela ordem em que foi tomada. Uma decisão que a lista
actual já não deixa aplicar (por exemplo, uma semente nova deu a mesma sigla a
várias entidades) não se perde em silêncio: a aplicação avisa sempre que abre a
pasta, o manifesto guarda-a em `diario.nao_reaplicadas` e o script termina com
código 2 e uma linha `POR RESOLVER` por decisão. A janela «Aprovar siglas pendentes…» mostra estas
decisões ao lado das pendências da última recolha, com a entidade e os
documentos, sem precisar de nova recolha. Quando a equipa volta a decidir sobre
a mesma entidade e a nova decisão se aplica, a antiga sai das pendências. A
entidade conhece-se pelo `id_entidade` (o indicado, ou o resolvido pelo nome ou
por um rótulo CRL); só sem ele conta a grafia do nome. Um rótulo e o nome
canónico da mesma entidade fecham a mesma pendência, e entidades homónimas com
IDs diferentes ficam separadas.

## Tabelas da equipa para o MAXQDA

O gerador das variáveis de documento ([ADR-0024](../docs/adr/0024-variaveis-de-documento-maxqda.md))
lê três tabelas CSV de `0_gestao/vocabularios/`, ou as do pacote quando a pasta não as tem:

1. `maxqda_subtipos.csv`: expressões do título e o `SubTipo_conv` e `SubTipo_conv_Reg`
   que lhes correspondem, por tipologia;
2. `maxqda_marcacoes_ipt.csv`: marcação manual de IPT por `IDDocumento` (só o valor
   `IPT` é aceite), que prevalece sobre o sufixo do título;
3. `maxqda_cae_setores.csv`: uma linha por descritor de `SetoresAtividade`, com a secção
   e a divisão da CAE; só contam as linhas com `validado = sim`. No pacote só tem o
   cabeçalho: até a equipa a preencher (issue #37), as variáveis CAE vão para a folha
   `Revisao` do XLSX.

Ao contrário das siglas, estas tabelas editam-se diretamente na pasta de trabalho.
`init` só as copia do pacote quando faltam, por isso uma atualização da aplicação não
substitui as edições da equipa, nem traz linhas novas do pacote para uma tabela que já
existe na pasta.

## Consolidação anterior (até 2026-11-25)

O texto abaixo descreve a consolidação que produzia o `siglas.csv` antes da
decisão de 2026-11-26. Fica como registo; o `consolidar_siglas.py` deixou de ser
o gerador do ficheiro ativo.

O ficheiro de trabalho deste fork era `../siglas.csv`, em UTF-8, separado por `;`.
O manifesto `../siglas.manifest.json` identifica fontes e hashes. A consolidação
de 13/10/2026 leu os três XLSX e a lista CSV fornecidos, complementados pelo
vocabulário AppCCT do commit `53fd77c1f18bf41d35e988ad36e49c855ed209b5`.

| Coluna             | Significado                                                                      |
| ------------------ | -------------------------------------------------------------------------------- |
| nome               | Denominação ou variante encontrada na fonte                                      |
| sigla              | Sigla canónica já documentada ou proposta legível                                |
| codigo_dgert       | Código do registo, quando a identidade foi ligada sem ambiguidade                |
| lado               | empregadores ou trabalhadores; para variantes do índice, classificação textual   |
| estado             | documentada, por_confirmar ou ambigua; confirmada pode ser atribuída pela equipa |
| origem_sigla       | Registo, desambiguação herdada, correspondência exata, índice literal ou recurso |
| fonte              | Ficheiro, folha e linha quando disponíveis                                       |
| responsavel / data | Autor e data de uma decisão humana confirmada                                    |

`documentada` é evidência nas fontes, não uma validação humana nova. A nomeação
usa a correspondência da denominação completa; uma sigla partilhada entre
linhagens não impede identificar o documento pelo ID e restantes campos.
Estados `ambigua` gerados pela consolidação por colisão de sigla não equivalem
a uma recusa humana. Duas siglas contraditórias para a mesma denominação e
decisões humanas pendentes continuam a bloquear a nomeação.

Não se associou cada empregador ao sindicato na mesma linha do CSV LISTAS:
são listas independentes de opções. Não se inventaram siglas oficiais para
empresas que usam nomes comerciais. Propostas CamelCase mantêm o seu estado
no vocabulário; podem servir como rótulos documentais automáticos, com informação
explícita de que não são siglas oficiais confirmadas. Não exigem confirmação
apenas para copiar e identificar um PDF.
Uma normalização retira acentos/pontuação para procurar nomes; não faz junções
aproximadas de entidades com palavras semelhantes. Um acrónimo num fragmento de
um nome diferente não liga esse nome ao código de outra entidade. Um acrónimo
literal no índice é conservado como evidência; se colidir com outra linhagem,
as entradas ficam ambíguas.

A versão consolidada contém 3 648 linhas: 1 740 documentadas, 154 ambíguas e
1 754 por confirmar. A aplicação lê apenas estados seguros; rejeita nomes com
siglas contraditórias e colisões entre linhagens. Variantes sem código não são
fundidas a uma identidade por semelhança textual.

Para regerar na raiz deste repositório, preferir uma saída nova e comparar:

```text
python scripts/consolidar_siglas.py --saida siglas-proposta.csv --decisoes siglas.csv
```

O comando recusa substituir um ficheiro de saída existente. `--decisoes`
conserva linhas confirmadas com responsável, data e fonte; uma confirmação
incompleta ou em colisão interrompe a construção antes de produzir a saída.
A omissão é `siglas.proposta.csv`. Não sobrescreva decisões da equipa ao regerar.
Compare a proposta e incorpore
alterações confirmadas no CSV ativo, conservando versão anterior em `9_arquivo`.
O construtor é repetível com as mesmas fontes; a nomeação não depende do AppCCT
instalado nem do seu repositório presente.

Os CSV complementares foram copiados do AppCCT: organizações, âmbito de empregadores,
atos de negociação, tipos e lista INE. A sua presença não significa que todos
os mecanismos do AppCCT tenham sido portados: o âmbito usa a lista confirmada;
INE e atos continuam disponíveis para validação e desenvolvimentos futuros.

O pacote inclui uma cópia do CSV consolidado e do manifesto em
`crl_markdown/vocabularios`. A inicialização usa estes recursos, sem depender
da raiz do repositório ou de ficheiros no diretório de execução.

Variantes com a sigla no início, no fim ou entre parênteses só recebem o código
do registo quando o nome completo normalizado, a sigla e o lado coincidem com
uma única linhagem. Uma sigla igual com um nome diferente não prova identidade.

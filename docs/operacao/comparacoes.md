# Comparar com a versão completa anterior

Revisto para a versão 0.4.0rc14 (31/12/2026). Decisões no
[ADR-0028](../adr/0028-comparacao-com-a-versao-completa-anterior.md), no
[ADR-0038](../adr/0038-comparar-versoes-na-aplicacao.md) e no
[ADR-0040](../adr/0040-respostas-por-alerta-e-nome-da-versao-anterior.md); as fases seguintes estão no
[issue #39](https://github.com/calvicius-af/crl-pdf-markdown/issues/39).

As convenções do ano são comparadas com a versão completa anterior da mesma convenção: cláusula a cláusula e, dentro de cada uma, número a número e alínea a alínea.
A comparação segue regras fixas, sem inteligência artificial. Diz o que mudou no texto; não
interpreta efeitos jurídicos. O que as regras não decidem fica «Por validar».

Antes de começar, faça a recolha e a nomeação do ano (**Recolher PDFs** e **Organizar
PDFs**).

## Que convenções se comparam

É a prática do CRL, definida pela coordenação. Decide a expressão no título do índice.

| Expressão no título     | Compara-se | O que a equipa anota                                                |
| ----------------------- | ---------- | ------------------------------------------------------------------- |
| «Revisão global»        | Sim        | O que mudou e o sentido: subiu, desceu, melhorou, piorou            |
| «/ texto consolidado»   | Sim        | O que mudou                                                         |
| «e texto consolidado»   | Não        | As alterações do início; o texto consolidado é ignorado na análise  |

A aplicação escolhe as convenções por este critério e indica o que mudou. **O sentido da
mudança é anotado por pessoas:** a aplicação não o calcula.

Nas convenções «e texto consolidado», o Markdown contém a publicação inteira. Na análise,
use só a parte antes do texto consolidado. Essas convenções podem servir de versão
anterior de outra; nesse caso, a comparação usa só o texto consolidado.

## Na janela

Clique em **Comparar versões…**. A janela tem uma linha por convenção a comparar, com o critério, a situação
e o que falta. Selecione uma ou mais linhas, ou nenhuma para trabalhar com todas.

1. **Preparar pastas…** mostra primeiro o que vai fazer e só avança com a sua confirmação.
   Cria uma pasta por convenção em `3_analise/comparacoes`, com o PDF atual.
2. **Escolher versão anterior…** serve para indicar o PDF anterior. Um ficheiro de outra
   pasta é copiado para a pasta da convenção. Se só houver um PDF anterior na pasta, este
   passo não é preciso.
3. **Converter o que falta** converte as versões ainda sem Markdown. É o passo demorado.
4. **Conferir as conversões…** abre a conferência das versões convertidas aqui. As
   convenções do ano conferem-se como sempre, em **Conferir / aprovar…**.
5. **Confirmar textos integrais…** regista que os dois PDF são textos completos da mesma
   convenção. Sem isto, as cláusulas sem par ficam por validar.
6. **Comparar** escreve os ficheiros de resultado.
7. **Marcar no MAXQDA…** gera as marcas das cláusulas alteradas.

O progresso, as falhas e os avisos de cada convenção aparecem na atividade da janela
principal. Uma falha não interrompe as outras.

## Que versão anterior procurar

Enquanto não houver índices BTE dos anos anteriores, a versão anterior é descarregada à
mão. A janela e a coluna `versao_anterior_indice` do `pendentes.csv` dizem que documento a
revisão altera. Por exemplo, `ACT 484/2024, publicado a 08/11/2024`.

Quando o aviso diz «Alteração», veja se esse documento traz o texto consolidado. Se trouxer,
serve. Se só tiver as cláusulas alteradas, procure, para trás, o último texto completo: revisão global, alteração com texto
consolidado ou convenção inicial.

Ponha o PDF na pasta da convenção, com qualquer nome. Se puser mais de um, a aplicação não
escolhe por si: use **Escolher versão anterior…**.

## Nome das versões anteriores

O PDF que põe na pasta mantém o nome que lhe deu. O Markdown criado a partir dele segue a
regra das convenções do ano, com o seu próprio ano e BTE. Por exemplo,
`2024_41_P_C_484_017203_BRISA-SETACCOP` é a versão anterior de
`2026_01_P_C_016_017203_BRISA-SETACCOP`.

1. O ano e o BTE são lidos no cabeçalho do PDF. Se não for possível, contam os do nome do
   ficheiro, como em `BRISA_41_2024.pdf`. Sem nenhum dos dois, a aplicação pede que os
   acrescente ao nome.
2. O número do documento (`484`) só aparece quando o índice indica um documento publicado na
   mesma data. Nos outros casos fica `000`, que significa «por confirmar».
3. O código IRCT (`017203`) mantém-se entre revisões e liga as duas versões. O setor e os
   intervenientes são os da convenção atual.
4. O par aparece na janela, na coluna **Markdown da anterior**, e na conferência, com a
   indicação «Versão anterior de …».

As versões anteriores convertidas até à 0.4.0rc13 mantêm o nome antigo, terminado em
`_ANT-` e oito carateres, e as decisões já tomadas.

## Pastas que a equipa já tinha

As pastas com nomes como `016_BTE_01_2026_BRISA_SETACCOP` são associadas à convenção pelo
número do documento, pelo BTE e pelo ano, se os intervenientes também coincidirem. Ficam
como estão: não são apagadas, movidas nem renomeadas. As versões anteriores que lá estejam
são copiadas para a pasta nova, com verificação.

As pastas que não se associam com segurança ficam em `pastas_por_decidir.csv`, com o
motivo. Copie à mão o PDF anterior para a pasta certa.

## Ler o resultado

Cada pasta fica com estes ficheiros.

| Ficheiro         | Para que serve                                                                   |
| ---------------- | -------------------------------------------------------------------------------- |
| `clausulas.xlsx` | Uma linha por cláusula, com o estado, o que mudou, as páginas do BTE e os textos |
| `leitura.docx`   | Os textos lado a lado, com as diferenças realçadas, para ler e comentar          |
| `tecnico.xlsx`   | Todas as partes comparadas, com critério, semelhança, páginas e proveniência     |
| `resultado.json` | O resultado integral, usado pela aplicação                                       |
| `escolha.json`   | A versão anterior escolhida e a confirmação dos textos integrais                 |

Os estados na tabela são estes.

| Estado               | Significado                                                                         |
| -------------------- | ----------------------------------------------------------------------------------- |
| Nova                 | Existe só na versão nova                                                            |
| Eliminada            | Existe só na versão anterior                                                        |
| Alterada             | O conteúdo mudou: texto, valores, vírgulas, partes novas, retiradas ou deslocadas   |
| Renumerada           | A cláusula mudou de número e manteve o conteúdo                                     |
| Alterada só na forma | Mudaram espaços, pontuação, maiúsculas ou a grafia anterior ao Acordo Ortográfico   |
| Por validar          | As regras não decidem; é preciso confirmar no PDF                                   |
| Igual                | Texto igual                                                                         |

A coluna **O que mudou** indica a parte exata, por exemplo «alínea k) passa a alínea l);
n.º 8 novo». A coluna **Por validar** pode ter «sim» numa cláusula alterada: parte dela
ainda precisa de confirmação humana.

As páginas são as do BTE, lidas no rodapé. Ficam em branco quando não foi possível
localizar o texto com segurança.

Uma cláusula que só mudou de número, com o mesmo conteúdo, fica «Renumerada», com a nota
«Renumerada de … para …». Se também mudou o conteúdo, por exemplo de 22 para 25 dias de
férias, fica «Alterada» e mantém a nota. Uma cláusula com o mesmo número, mas com números
ou alíneas renumerados no interior, fica «Alterada».

As fórmulas e as tabelas com células fundidas ficam sempre por validar, mesmo com texto
igual, porque a leitura não garante a sua estrutura.

Uma vírgula acrescentada ou retirada no meio do texto conta como alteração, porque pode
mudar o sentido da frase. O sinal que fecha um número ou uma alínea («;» ou «,») e a
restante pontuação contam como forma.

Uma comparação feita com regras anteriores aparece como desatualizada. Refaça-a antes de
gerar as marcas.

## Marcar no MAXQDA

A aplicação gera ficheiros `marcas_NN.qdpx` em `3_analise/comparacoes/_marcacao`, com o
código «Alterado em AAAA» nas cláusulas alteradas, renumeradas, novas ou por validar. As
renumeradas têm o subcódigo «Cláusula renumerada», para as poder separar. Ao lado fica um
relatório `marcas_NN_verificacao.md` com o veredicto e as cláusulas por confirmar.

Antes da primeira utilização num projeto:

1. Faça uma cópia de segurança do projeto principal.
2. Importe para esse projeto os Markdown das convenções do ano, se ainda não o fez.
3. Crie uma cópia do projeto em formato REFI-QDA: **Início > Guardar projeto como**, com o
   formato **Projeto REFI-QDA** (os nomes dos menus podem variar com a versão do MAXQDA).
   Em **Marcar no MAXQDA…**, use **Gerar com confirmação…** e escolha esse ficheiro.

A cópia só é lida. Serve para confirmar que o texto no MAXQDA é igual ao Markdown atual,
porque as marcas são posições no texto: se um dos dois tiver mudado, ficariam deslocadas. É
recomendada, não obrigatória. Sem ela, o relatório diz que o texto não foi confirmado.

Em cada lote:

1. Leia o relatório. Se o veredicto for BLOQUEADO, não use as marcas.
2. No MAXQDA, abra o QDPX. É criado um projeto temporário.
3. Nesse projeto, use **Início > Trabalho em equipa > Exportar trabalho em equipa**, com
   todos os documentos e o código das alterações, incluindo os subcódigos.
4. Abra o projeto principal e use **Início > Trabalho em equipa > Importar trabalho em
   equipa**.
5. Confirme que cada documento fica associado ao que já existe, com o mesmo nome. Não
   escolha **Novo documento**, porque duplicaria o documento.
6. Nos comentários, escolha **substituir** se já houver marcas de um ensaio anterior.
7. Confira no MAXQDA as cláusulas indicadas no relatório.

Os passos foram ensaiados no MAXQDA 27.0.0, em 07/12/2026, com um documento e com o
marcador que deu origem a esta função. Em 30/12/2026, um ficheiro desta versão, também com
um documento, foi bem importado. Comece por um só documento.

O subcódigo «Validada pela equipa» fica sempre vazio: é preenchido por pessoas.

## Pela linha de comandos

```powershell
.venv\Scripts\python.exe -m crl_markdown prepare-comparisons --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown prepare-comparisons --workspace C:\Dados\RNC_Dados_2026 --aplicar
.venv\Scripts\python.exe -m crl_markdown convert-comparisons --workspace C:\Dados\RNC_Dados_2026 --models C:\modelos-docling --offline
.venv\Scripts\python.exe -m crl_markdown compare --workspace C:\Dados\RNC_Dados_2026 --pasta 2026_31_P_C_377_027251_ACRAL-CESP --textos-integrais
.venv\Scripts\python.exe -m crl_markdown compare --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown mark-comparisons --workspace C:\Dados\RNC_Dados_2026 --qdpx C:\caminho\projeto.qdpx
```

1. `prepare-comparisons` só simula, a não ser com `--aplicar`.
2. `--pasta` pode ser repetido. Sem ele, o comando aplica-se a todas as pastas.
3. `compare --anterior ficheiro.pdf` regista a versão anterior escolhida e copia-a para a pasta, se
   estiver noutra.
4. Uma comparação já feita só é refeita com `--substituir`.
5. `--leitura-simples` compara sem conversão prévia, com uma leitura mais simples do PDF.
   Serve para uma primeira impressão, não para a análise.

## Estados no `pendentes.csv`

| Estado                     | Significado                                                |
| -------------------------- | ---------------------------------------------------------- |
| `a_criar`                  | A pasta ainda não foi criada                               |
| `por_nomear`               | A convenção ainda não tem nome; corra a nomeação           |
| `sem_pdf_actual`           | O PDF atual falta ou tem conteúdo diferente do registo     |
| `sem_anterior`             | Falta a versão anterior na pasta                           |
| `anterior_igual_ao_actual` | O PDF posto como anterior é o próprio documento atual      |
| `varias_anteriores`        | Há mais de um PDF anterior; falta escolher                 |
| `por_extrair`              | Falta converter pelo menos uma das versões                 |
| `pronta`                   | Pronta para comparar                                       |
| `comparada`                | Comparação feita                                           |
| `desatualizada`            | Uma das versões mudou depois da comparação; refazer        |
| `falhou`                   | A pasta tem um ficheiro que não foi possível ler           |

Se o título for retificado no catálogo e a convenção deixar de cumprir o critério, a pasta
fica como está, mas sai das comparações em lote e é indicada em `pastas_por_decidir.csv`.
Ainda pode ser comparada quando é pedida pelo nome, com `--pasta`.

A confirmação dos textos integrais vale só para aqueles dois ficheiros. Se um deles mudar,
volta a «por confirmar».

A coluna `observacoes` é da equipa e é conservada quando o ficheiro é refeito.

## Comparações feitas com versões anteriores da aplicação

O ficheiro `<pasta>_comparacao.xlsx`, das versões até à 0.4.0rc11, é conservado mas deixa
de ser atualizado. Refaça a comparação para ter os ficheiros descritos aqui.

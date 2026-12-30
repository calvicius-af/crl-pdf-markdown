# RNC: organização e nomenclatura dos ficheiros

Revisto para a versão 0.4.0rc7 (09/12/2026); só as comparações foram revistas para a 0.4.0rc12 (30/12/2026). As decisões estão nos [registos de decisão](adr/README.md); a aplicação destas regras neste repositório está resumida em [organização e nomes](organizacao-rnc.md).

Relatório da Negociação Coletiva · Centro de Relações Laborais · Versão 5.2 · 9 de dezembro de 2026

**Que aplicação descreve.** A organização do RNC é comum a duas aplicações: esta, o `crl-pdf-markdown`, que converte os PDF em Markdown para importação direta no MAXQDA, e o `crl-app-cct`, de onde veio, que pré-codifica e entrega QDPX. Onde o texto descreve o que a aplicação faz, descreve o `crl-pdf-markdown` 0.4.0rc7. O que só existe no `crl-app-cct` (pré-codificação, QDPX, temas e codebooks, construção do registo de siglas) está assinalado como tal.

Substitui `README.Estrutura_RNC_2027.docx` (v2.1), `README_Estrutura_RNC_2026.md` (v1) e as secções 2 e 3 do `SOP_Gestao_Documental_RNC_2026.docx` (v1.0). O registo de alterações está no final; a fundamentação de cada decisão está nos ADR referidos ao longo do texto.

A versão 5.0 responde ao limite de 260 caracteres do Windows para o caminho completo de um ficheiro, que continuava a falhar nas pastas sincronizadas do SharePoint. Três mudanças, por esta ordem de leitura:

1. **Pastas planas** (secção 2). As convenções deixam de se dividir em `PRI/`, `SPE/` e `APU/`.
2. **Metadados em colunas da biblioteca SharePoint** (secção 2.2). O que deixa de estar no nome e nas pastas passa a colunas, preenchidas automaticamente a partir do catálogo.
3. **Nomes mais curtos, com chave única** (secção 4). Esquema `crl2026`, em média 42 caracteres em vez de 50.

## Quatro regras

1. As pastas seguem a fase do trabalho, nunca o tema. Um ficheiro está em `1_fontes/` porque acabou de chegar, não porque é sobre teletrabalho.
2. Dentro de cada família de documentos a pasta é plana. Filtrar por âmbito, tipo, ano ou entidade faz-se nas vistas da biblioteca SharePoint, não com subpastas.
3. O nome do ficheiro não muda depois de atribuído. É atribuído uma vez, pela aplicação, à entrada. Mudam a extensão e a pasta.
4. O catálogo manda. Se a pasta, as colunas do SharePoint e o catálogo divergirem, o catálogo está certo e o resto está por atualizar.

---

## 1. Âmbito

Este documento define onde fica cada ficheiro do RNC e como se chama, para que qualquer pessoa da equipa, ou uma perita externa que chegue a meio do ciclo, encontre o que precisa sem perguntar a ninguém. Aplica-se a todas as fases: recolha, processamento, codificação, redação e coordenação.

Não substitui o manual do MAXQDA, o livro de códigos nem o roteiro do relatório, que vivem em `0_gestao/`. Para a operação da aplicação, ver o [guia de utilização](operacao/guia-utilizacao.md).

**Termos usados.** *IRCT*: instrumento de regulamentação coletiva de trabalho, designação genérica para convenções, portarias e acordos de adesão. *BTE*: Boletim do Trabalho e Emprego, onde são publicados. *Índice do BTE*: ficheiro XLSX que a DGERT distribui por número do boletim, com uma linha por documento publicado. *Catálogo*: CSV mantido pela equipa, com uma linha por documento recolhido. *Metadados*: informação sobre um ficheiro guardada em colunas da biblioteca SharePoint, e não no nome. *Power Automate*: serviço do Microsoft 365 que corre fluxos automáticos entre Excel, SharePoint e outras aplicações. *Tenant*: o ambiente Microsoft 365 da organização. *QDPX*: formato REFI-QDA de troca de projetos entre programas de análise qualitativa, usado para entregar o trabalho ao MAXQDA.

---

## 2. Árvore de pastas

```text
RNC_Dados_2026/
├── README.md                    este ficheiro
├── 0_gestao/
│   ├── roteiro/                 índice do relatório, versão vigente e anteriores
│   ├── livro_codigos/           árvore de códigos MAXQDA e crosswalk de temas
│   ├── catalogo/                catalogo_irct_2026.csv, a fonte de verdade,
│   │                            nomeacao.csv, siglas_pendentes.csv
│   │                            e metadados_sharepoint.xlsx (ver 2.3)
│   ├── vocabularios/            listas controladas (ver 7)
│   ├── atas/                    reuniões e decisões de codificação
│   └── procedimentos/           este README, SOP, guias
├── 1_fontes/                    tudo o que entra de fora. Imutável.
│   ├── indices_bte/             os XLSX de índice
│   ├── bte_completo/            boletins inteiros em PDF
│   ├── irct/                    uma pasta plana por família (ver 4.6)
│   │   ├── convencoes/          a conversão lê daqui por omissão
│   │   ├── portarias_extensao/
│   │   ├── acordos_adesao/
│   │   ├── acordaos/
│   │   ├── cessacoes_vigencia/
│   │   └── avisos/
│   └── externas/                DGERT, DGAEP, INE, CITE, Eurofound, RAA, RAM
├── 2_processamento/             saídas automáticas da aplicação
│   ├── recolha_original/        PDF com o nome de origem do BTE
│   ├── texto/                   Markdown e _auditoria (ver 3.1)
│   ├── maxqda/                  XLSX de variáveis de documento (ADR-0024)
│   ├── validacao/               relatórios metodológicos do lote
│   ├── precodificado/           só crl-app-cct (ver 3.1)
│   └── qdpx/                    só crl-app-cct (ver 3.1)
├── 3_analise/                   MAXQDA
│   ├── revisao_textual/         correções humanas ao texto, conservadas
│   ├── corpus_aprovado/         entregas de Markdown aprovado (ver 3)
│   ├── master/                  um único .mqda ativo
│   ├── mqex/                    exports individuais por integrar
│   ├── comparacoes/             diacronia entre versões de uma convenção
│   └── logs_integracao/         registo de cada integração no master
├── 4_temas/                     entregas às peritas (ver 5)
├── 5_redacao/                   capítulos em elaboração
├── 6_relatorio/                 relatório consolidado
├── 7_divulgacao/                apresentação, imprensa, fotografias
└── 9_arquivo/                   versões superadas de tudo o resto
```

A aplicação cria as pastas em falta com **Criar / usar pasta RNC…** (`crl-md init`), sem mover nem substituir ficheiros existentes. As pastas `precodificado/` e `qdpx/` não são criadas por esta aplicação, e `2_processamento/maxqda/` só aparece quando se geram as variáveis.

A pasta-raiz chama-se `RNC_Dados_AAAA`, em que AAAA é o ano a que os dados dizem respeito e não o ano de publicação. O relatório publicado em 2027 sobre dados de 2026 vive em `RNC_Dados_2026/`.

As pastas que concentram o risco são quatro: `0_gestao/catalogo/`, `1_fontes/irct/`, `3_analise/master/` e `4_temas/`.

### 2.1 Comprimento dos caminhos

O Windows recusa, ou trata mal, ficheiros cujo caminho completo passe de 260 caracteres. O limite conta tudo: a raiz da sincronização do OneDrive (por exemplo `C:\Users\nome\Organização\Biblioteca - Documentos\`), que sozinha gasta 80 a 100 caracteres, mais as pastas, mais o nome. Não temos permissão para alterar este limite nas bibliotecas nem nos postos de trabalho. Por isso a estrutura poupa caracteres onde depende de nós:

1. Pastas planas dentro de cada família. Uma convenção passa de `1_fontes/irct/convencoes/PRI/2026_BTE_31_PRI_377_CCT_27251_ACRAL-CESP+3.pdf` para `1_fontes/irct/convencoes/2026_31_P_C_377_027251_ACRAL-CESP.pdf`, menos 13 caracteres.
2. Nomes com 63 caracteres no máximo (secção 4).
3. Cada pessoa sincroniza no OneDrive só a pasta em que trabalha, e não a biblioteca inteira. É a forma mais simples de encurtar a raiz do caminho.
4. Para trabalho da aplicação em lote, usar uma pasta local de caminho curto (por exemplo `C:\rnc\`) e publicar no SharePoint no fim.
5. Dentro de `_auditoria`, a aplicação usa nomes curtos desde a 0.4.0rc7 ([ADR-0026](adr/0026-caminhos-de-auditoria-curtos.md)). Com o nome `crl2026` mais longo (63 caracteres), a pasta de saída da conversão pode ter até 139 caracteres, ou 124 se for reauditar para uma pasta ao lado. Uma pasta de saída criada antes da 0.4.0rc7 não é lida para correções e decisões: converte-se para uma pasta nova.

### 2.2 Biblioteca SharePoint: colunas e vistas

A informação que sai do nome e das pastas (tipo de documento, âmbito por extenso, todas as entidades outorgantes, título, setores) passa a colunas de metadados na biblioteca de documentos que já usamos para o relatório. Não é preciso criar outra biblioteca: acrescentam-se colunas e criam-se vistas próprias, por exemplo «IRCT por âmbito» ou «IRCT por tipo», filtradas pela pasta `1_fontes/irct`. As colunas ficam vazias nos restantes documentos da biblioteca, sem efeito prático.

| Coluna | Tipo de coluna SharePoint | Origem |
|---|---|---|
| Chave do ficheiro | Linha de texto | cinco primeiros campos do nome (`2026_31_P_C_377`) |
| Nome | Linha de texto | nome `crl2026` atribuído |
| Obra | Linha de texto | código DGERT com 6 dígitos, ou `EP001-2026` (ver 4.7) |
| Versão | Linha de texto | só convenções que são versões: obra, data de publicação e C ou P (`027251-20260822C`, ver 4.7) |
| Versão abrangida | Linha de texto | extensões, adesões, retificações e deliberações (ver 4.8) |
| Âmbito | Escolha: Privado, SPE, Administração Pública | catálogo |
| Família | Escolha: convenção, extensão, adesão, cessação, acórdão, aviso | catálogo |
| Tipo de documento | Escolha: CCT, ACT, AE, ACEP, PE, … | `TipoSubTipoDoc` |
| Texto completo ou parcial | Escolha: C, P | catálogo (ver 4.7) |
| Ano, N.º BTE, Data BTE, SEQ | Número e Data | índice do BTE |
| Código IRCT | Linha de texto | `CodigoGEPDGERT` |
| Título | Várias linhas de texto | `Titulo` |
| Outorgantes | Várias linhas de texto | `Outorgantes`, todas as entidades |
| Setores | Várias linhas de texto | `SetoresAtividade` |
| CAE | Linha de texto | `CAE` (vazia no índice de 2026) |
| Altera ou abrange | Várias linhas de texto | `DocAlteradosPorEste`, todas as referências |
| Ligação ao PDF original | Hiperligação | `URLPDF` |

Os textos longos usam «Várias linhas de texto», porque «Linha de texto» aceita no máximo 255 caracteres.

### 2.3 Atualização automática dos metadados

Os metadados preenchem-se e atualizam-se a partir do ficheiro `0_gestao/catalogo/metadados_sharepoint.xlsx`, que a aplicação reescreve sempre que corre a nomeação (**Recolher PDFs**, **Organizar PDFs** ou `crl-md name`), com os documentos que já têm nome atribuído. O ficheiro tem uma tabela Excel chamada `IRCT`, com uma linha por documento e as colunas da secção 2.2.

**Via recomendada: fluxo Power Automate.** O fluxo liga cada ficheiro à sua linha pela chave do ficheiro, que é única porque inclui o ano e o SEQ. Usar a chave, e não o nome inteiro, evita que o fluxo falhe se uma sigla for corrigida.

1. O `metadados_sharepoint.xlsx` fica no mesmo site da biblioteca.
2. O fluxo lê as linhas da tabela `IRCT` (ação «Listar linhas presentes numa tabela», com paginação ativada, porque por omissão só lê 256 linhas).
3. Para cada linha, procura na biblioteca o ficheiro cujo nome começa pela chave (ação «Obter ficheiros (só propriedades)» com filtro).
4. Atualiza as colunas desse ficheiro (ação «Atualizar propriedades do ficheiro»).
5. Corre quando entra um ficheiro novo na pasta e uma vez por dia, para refletir correções feitas no catálogo.

Atualizar os metadados é sempre o mesmo gesto: voltar a correr a nomeação, que reescreve o Excel. Cada atualização cria uma nova versão do ficheiro no histórico do SharePoint, o que é normal e não altera o conteúdo.

**Alternativa sem Power Automate: colar na vista de grelha.** Abre-se a pasta em «Editar na vista de grelha», ordena-se a grelha e o Excel pelo nome do ficheiro, e colam-se as colunas em bloco. Funciona para algumas centenas de linhas e não precisa de permissões especiais. O risco é o desalinhamento: se faltar uma linha num dos lados, todas as seguintes ficam erradas sem aviso. Serve como recurso, não como rotina.

**Por confirmar.** Se o Power Automate está disponível no tenant e se as políticas da organização permitem ligar Excel e SharePoint num fluxo. Verificação: entrar em make.powerautomate.com com a conta institucional e criar um fluxo de teste com as ações acima; em caso de bloqueio, perguntar à informática. Uma terceira via, um script com PnP PowerShell ou Microsoft Graph, exige um registo de aplicação autorizado pela administração do tenant.

---

## 3. Ciclo de vida de um documento

Um IRCT entra uma vez e atravessa oito fases. O nome base mantém-se; mudam a extensão e a pasta.

| # | Fase | Quem | Entra | Sai | Fica em |
|---|---|---|---|---|---|
| 1 | Recolha e nomeação | Técnico de recolha, com a aplicação | índice XLSX do BTE | 1 PDF por IRCT, com nome `crl2026`, linha no catálogo e metadados | `1_fontes/irct/{FAMILIA}/` |
| 2 | Conversão | Aplicação | PDF de `1_fontes/irct/{FAMILIA}/` | Markdown, auditoria e relatório do lote | `2_processamento/texto/` |
| 3 | Conferência e entrega | Técnico | Markdown com avisos | correções, decisão humana e entrega do aprovado | `2_processamento/texto/_auditoria/` e `3_analise/corpus_aprovado/` |
| 4 | Importação | Técnico, com a aplicação | Markdown aprovado e XLSX de variáveis | documentos e variáveis no MAXQDA | `2_processamento/maxqda/` e `3_analise/master/` |
| 5 | Codificação | Técnico por tema | documentos no MAXQDA | export individual | `3_analise/mqex/` |
| 6 | Integração | Responsável de integração | MQEX da semana | master atualizado e linha no log | `3_analise/master/` |
| 7 | Entrega às peritas | Coordenação | master | XLSX por tema | `4_temas/{TEMA}/` |
| 8 | Redação | Perita | XLSX do tema | texto do capítulo | `5_redacao/` |

No `crl-app-cct`, as fases 2 a 4 são outras: extração, pré-codificação e empacotamento em QDPX, com o intermédio em memória (ver 3.1).

Cinco regras sustentam esta sequência.

A fase 1 é a única em que se atribui nome. Nas fases 2 a 4 o nome é herdado pela aplicação: o Markdown e a linha do XLSX de variáveis têm o nome do PDF, e é por esse nome que o MAXQDA associa as variáveis ao documento. Renomear a meio quebra a rastreabilidade sem produzir erro visível.

A conversão aceita todas as famílias (na janela, **Documentos a converter na pasta RNC**; na linha de comandos, `crl-md convert --familia`), e as variáveis MAXQDA cobrem cinco tipologias: convenções, adesões, portarias, avisos e decisões judiciais ([ADR-0024](adr/0024-variaveis-de-documento-maxqda.md)). Que documentos entram no estudo decide a equipa; as retificações e deliberações, por exemplo, não são convenções para estudo e têm subtipo próprio para as filtrar (ver 4.6).

Depois de integrado no master, o MQEX vai para `9_arquivo/`. Nunca permanece em `3_analise/mqex/`, para que essa pasta signifique sempre «por integrar».

Cada integração escreve uma linha em `logs_integracao/` com data, ficheiro, responsável, número de segmentos e conflitos resolvidos. É o que permite reconstruir o master a partir dos MQEX arquivados.

`1_fontes/` é de leitura apenas. Um PDF defeituoso regista-se no catálogo e trata-se a jusante, sem corrigir o original: as correções ao texto ficam na auditoria da conversão, com a versão anterior conservada.

### 3.1 Correspondência com as pastas da aplicação

Esta aplicação trabalha diretamente sobre a árvore do RNC: escolhe-se a pasta `RNC_Dados_AAAA` com **Criar / usar pasta RNC…**, ou `--workspace` na linha de comandos. A correspondência é esta:

| Pasta do RNC | O que a aplicação lá escreve ou lê | Comando ou botão |
|---|---|---|
| `1_fontes/indices_bte/` | lê os índices XLSX | **Recolher PDFs**, `crl-md collect --workspace …` |
| `2_processamento/recolha_original/` | PDF descarregados, com o nome de origem | **Recolher PDFs** |
| `1_fontes/irct/{FAMILIA}/` | cópia do PDF com o nome `crl2026`, verificada pelo SHA-256 | **Organizar PDFs**, `crl-md name --workspace … --aplicar` |
| `0_gestao/catalogo/` | registo, catálogo, `nomeacao.csv`, siglas pendentes e metadados | recolha e nomeação |
| `0_gestao/vocabularios/` | vocabulários copiados do pacote e diário de decisões de siglas (ver 7) | `crl-md init`, **Aprovar siglas pendentes…** |
| `2_processamento/texto/` | Markdown por documento e `_auditoria/` com relatórios, correções e decisões | **Construir Markdown**, `crl-md convert --workspace …` |
| `2_processamento/maxqda/` | XLSX de variáveis de documento, um por tipologia | nomeação, **Gerar variáveis MAXQDA (sem rede)**, `crl-md maxqda-variables` |
| `3_analise/corpus_aprovado/` | entregas de Markdown aprovado, com `conformidade.md` | **Entregar aprovados…**, `crl-md deliver` |
| `3_analise/comparacoes/` | uma pasta por convenção a comparar, com os dois PDF e os ficheiros da comparação | **Comparar versões…** ou os comandos `crl-md …-comparisons` e `crl-md compare` |

A pasta de saída da conversão pode ficar fora do SharePoint, numa pasta local de caminho curto (ver 2.1). Sem pasta RNC, a aplicação aceita ainda as pastas antigas `data/raw/` e `results/`, por compatibilidade.

**Nota sobre `precodificado/` e `qdpx/`.** Pertencem ao `crl-app-cct`, cujo `cct.pipeline_tema` vai do PDF ao QDPX numa só passagem, com o texto e as anotações em memória, e grava `projeto.qdpx`, `sugestoes_peritas.xlsx`, `relatorio.txt` e `manifest.json`. Esta aplicação não as cria nem as usa: entrega Markdown, que se importa diretamente no MAXQDA.

Cada conversão fica registada em `_auditoria/manifest.json`, com as opções, as versões, os hashes das entradas e saídas, as contagens e os problemas encontrados. O que fica no arquivo do RNC é a entrega importada no master e a respetiva `conformidade.md`.

---

## 4. Convenção de nomes

### 4.1 A regra (esquema `crl2026`)

```text
{ANO}_{NN}_{AMBITO}_{FAMILIA}_{SEQ}_{OBRA}[_{VERSAO}]_{SIGLA1}-{SIGLA2}

2026_31_P_C_377_027251_ACRAL-CESP.pdf
 │    │  │ │  │    │      └── primeira entidade empregadora e primeiro sindicato
 │    │  │ │  │    └── obra: a convenção, igual em todas as versões (ver 4.7)
 │    │  │ │  └── número sequencial do ano (o «377/2026» do índice)
 │    │  │ └── família: C, E, D, X, J ou V (ver 4.6)
 │    │  └── âmbito: P, S ou A (ver 4.3)
 │    └── número do boletim em que saiu
 └── ano de publicação
```

| Elemento | Conteúdo | Origem no índice do BTE | Exemplo |
|---|---|---|---|
| `ANO` | ano de publicação, 4 dígitos | `Ano` | `2026` |
| `NN` | número do boletim, 2 dígitos, sem o prefixo `BTE` | `NBTE` | `31` |
| `AMBITO` | P privado, S setor público empresarial, A Administração Pública (ver 4.3) | inferido, com vocabulário | `P` |
| `FAMILIA` | C convenção, E extensão, D adesão, X cessação de vigência, J acórdão, V aviso (ver 4.6) | `TipoSubTipoDoc` | `C` |
| `SEQ` | n.º sequencial do ano atribuído pela DGCP, 3 dígitos | `IDDocumento` (`377/2026` dá `377`) | `377` |
| `OBRA` | código DGERT com 6 dígitos; na Administração Pública `EP`, `CE` ou `CG` + n.º com 3 dígitos + ano (ver 4.7) | `CodigoGEPDGERT` ou título | `027251`, `EP001-2026` |
| `VERSAO` | só em extensões, adesões, retificações e deliberações: SEQ e ano da versão abrangida (ver 4.8) | `DocAlteradosPorEste` | `193-2025` |
| `SIGLA1-SIGLA2` | primeira entidade empregadora e primeiro sindicato, até 25 caracteres cada | `Outorgantes`, com a `lista_siglas_global` | `ACRAL-CESP` |

Regras de escrita:

1. Os campos separam-se por sublinhado (`_`). O hífen (`-`) só aparece dentro de um campo: entre as duas siglas e entre número e ano em `EP001-2026` e `193-2025`.
2. Só letras sem acentos, algarismos, `_` e `-`. Sem espaços, pontos, parênteses ou `+`.
3. Números com largura fixa, para que a ordenação alfabética coincida com a cronológica.
4. **Máximo de 63 caracteres**, que é o limite de nome de documento do MAXQDA: um nome mais longo é truncado na importação e quebra o cruzamento com as variáveis de documento. Quando não cabe, a aplicação encurta as siglas, nunca os campos numéricos, e assinala que o fez.
5. O tipo de documento (CCT, ACT, AE, ALT, RECT…) e as restantes entidades outorgantes não entram no nome. Ficam no catálogo e nas colunas da biblioteca (ver 2.2). Deixa de existir o sufixo `+N`.

Exemplos reais, do índice dos BTE 1 a 41 de 2026:

| Documento | Esquema anterior (`adr0022`) | Esquema `crl2026` |
|---|---|---|
| CCT, revisão global, 377/2026 | `2026_BTE_31_PRI_377_CCT_27251_ACRAL-CESP+3` | `2026_31_P_C_377_027251_ACRAL-CESP` |
| Alteração de CCT, 206/2026 | `2026_BTE_18_PRI_206_CCT-ALT_27069_ANIET-SETACCOP` | `2026_18_P_C_206_027069_ANIET-SETACCOP` |
| Alteração de AE do SPE, 18/2026 | `2026_BTE_01_SPE_018_AE-ALT_44980_STCP-SMTP` | `2026_01_S_C_018_044980_STCP-SMTP` |
| Acordo da Administração Pública, 34/2026 | `2026_BTE_03_APU_034_ACT_ACEP1-2026_JFVILANOVADEMILFONTES-STAL` | `2026_03_A_C_034_EP001-2026_JFVILANOVADEMILFONTES-STAL` |
| Portaria de extensão, 1/2026 | `2026_BTE_01_PE_001_0457-2025-1_27157_AAROEDSL-SETAAB` | `2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB` |
| Acordo de adesão, 33/2026 | `2026_BTE_02_AA_033_16517_IGCP-SBSTMS+2` | `2026_02_S_D_033_016517_121-2025_IGCP-SBSTMS` |

Medição sobre os 411 documentos desse índice: 42 caracteres em média (50 no esquema anterior), 61 no máximo, nenhum nome repetido.

O número sequencial é o atribuído pela DGCP, sem o ano, por decisão de compatibilidade: é o número pelo qual o próprio boletim cita o documento e pelo qual as cadeias de alteração o referem (`CCT-ALT.20250708.321/2025`). Quando o índice não traz `IDDocumento`, a linha fica marcada `por_confirmar` e o ficheiro não é escrito.

Os esquemas anteriores continuam disponíveis na aplicação (`crl-md name --esquema adr0022` ou `v4`). Um nome já atribuído noutro esquema é conservado, porque o nome não muda depois de atribuído; a passagem dos ficheiros existentes para `crl2026` faz-se uma única vez, com o comando `crl-md migrate-names` e uma tabela de correspondência (ver 10).

### 4.2 Nomes das outras famílias de ficheiro

| Família | Padrão | Exemplo |
|---|---|---|
| Índice BTE recebido | `AAAA_BTE_NN_indice.xlsx` | `2026_BTE_31_indice.xlsx` |
| BTE completo | `AAAA_BTE_NN.pdf` | `2026_BTE_31.pdf` |
| Variáveis de documento MAXQDA | `variaveis_maxqda_{LETRA}_{TIPOLOGIA}.xlsx` | `variaveis_maxqda_A_convencoes.xlsx` |
| Entrega de Markdown aprovado | pasta criada por **Entregar aprovados…** em `3_analise/corpus_aprovado/` | `documentos/` e `conformidade.md` |
| Lote QDPX (só `crl-app-cct`) | `RNC_AAAA_lote_NN.qdpx` | `RNC_2026_lote_03.qdpx` |
| Export individual MAXQDA | `AAAA_{TEMA}_{INICIAIS}_AAAAMMDD.mqex` | `2026_C9-SALARIOS_AF_20270315.mqex` |
| Projeto master | `RNC_Dados_AAAA_master.mqda` | `RNC_Dados_2026_master.mqda` |
| Export por tema | `AAAA_{TEMA}_{CONTEUDO}_AAAAMMDD.xlsx` | `2026_C9-SALARIOS_segcod_20270401.xlsx` |
| Capítulo | `{codigo_roteiro}_{titulo_curto}.docx` | `4_07_remuneracoes.docx` |
| Relatório consolidado | `RNC_Dados_AAAA_AAAAMMDD.docx` | `RNC_Dados_2026_20270930.docx` |
| Catálogo | `catalogo_irct_AAAA.csv` | `catalogo_irct_2026.csv` |

`{CONTEUDO}` pertence a um vocabulário fechado: `segcod` (segmentos codificados), `matriz` (matriz de códigos), `vardoc` (variáveis de documento), `quadros`, `graficos`.

A versão ativa de um capítulo não leva data, e é assim que se reconhece. As anteriores levam data e ficam em `9_arquivo/`.

### 4.3 Âmbito

O âmbito distingue três universos de negociação. O número sequencial do BTE não serve para isso, porque é uma série única que atravessa tudo.

| Valor no catálogo | Letra no nome | Conteúdo | Coluna Âmbito no SharePoint |
|---|---|---|---|
| `PRI` | `P` | Sector privado | Privado |
| `SPE` | `S` | Sector público empresarial: EPE, EM, SA de capitais públicos | SPE |
| `APU` | `A` | Administração Pública: ACT e ACEP ao abrigo da LTFP | Administração Pública |

No catálogo o âmbito escreve-se com três letras, porque o `PU` usado em 2025 significava «público empresarial» mas lia-se como «público». No nome basta uma letra; na coluna do SharePoint fica por extenso.

Esta aplicação converte documentos dos três âmbitos: o âmbito não filtra a conversão. Entra no nome, no catálogo, na coluna Âmbito e na variável `Natureza` do MAXQDA (`P` e `S` dão Privada, `A` dá Pública). No `crl-app-cct`, pelo contrário, a Administração Pública fica recolhida mas não é processada, e daí a coluna `processavel` do catálogo dessa aplicação.

O âmbito não consta do índice. A aplicação decide-o por esta ordem:

1. **Metadados do documento.** O regime explícito no título (acordo coletivo de empregador público) e as regras de tipologia dos avisos e deliberações públicas dão APU.
2. **Vocabulário da equipa** (`empregadores_ambito.csv`), procurado pelo primeiro empregador. Decide sem aviso.
3. **Tipo e forma jurídica.** O tipo `ACEP` dá APU; as formas `, EPE`, `, EM`, `, EIM` e «Empresa Municipal» dão SPE, sem aviso.
4. **Regra pelo nome.** Município, câmara, freguesia, universidade, politécnico ou direção-geral propõem APU, com aviso: o documento fica `por_confirmar` e não recebe nome até ser revisto, porque um falso APU muda o nome e a `Natureza`.
5. **Omissão.** PRI, registado como `omissao`.

A lista do INE não decide nem propõe: quando o empregador consta dela, fica uma informação no catálogo, sem alterar o âmbito (ver 4.3.1). A coluna `ambito_origem` do catálogo regista qual das vias decidiu.

Até à versão 4.0 o âmbito subdividia a pasta das convenções em `PRI/`, `SPE/` e `APU/`. A partir da versão 5.0 a pasta é plana: o âmbito está no terceiro campo do nome e na coluna Âmbito da biblioteca, e uma vista filtrada por âmbito substitui a subpasta.

#### 4.3.1 A lista do INE

O INE publica anualmente as **Entidades do Setor Institucional das Administrações Públicas**, 4.241 entidades em 2025, em doze subsectores do S.13 nos termos do SEC 2010. Está importada em `entidades_administracao_publica.csv`, incluída na aplicação.

O critério do INE é de contas nacionais: uma entidade integra o S.13 se for produtor não mercantil, o que se decide pelo teste dos 50% de cobertura dos custos por receitas de mercado. O critério do RNC é de regime laboral: são APU as entidades cujos trabalhadores estão sob a LTFP e cujos IRCT vão para a DGAEP. Os dois critérios divergem em ambos os sentidos.

| Entidade | Integra o S.13 | Âmbito no RNC |
|---|---|---|
| Metropolitano de Lisboa, E.P.E. | sim | SPE: trabalhadores sob o Código do Trabalho, AE publicado no BTE |
| Rádio e Televisão de Portugal, S.A. | sim | SPE |
| Infraestruturas de Portugal, S.A. | sim | SPE |
| TUB, Transportes Urbanos de Braga, E.M. | sim | SPE |
| CP, Carris, EPAL, Águas de Portugal | não | SPE: passam o teste de mercado |
| Empresa Metropolitana de Estacionamento da Maia, E.M. | não | SPE, processada a partir do BTE 31/2026 |

Se a lista decidisse, 174 entidades seriam classificadas como falsos APU. Por isso o [ADR-0019](adr/0019-lista-do-ine-como-sinal-de-ambito.md) a trata como sinal e nunca como decisão. Esta aplicação vai mais longe: a presença na lista fica registada como informação no catálogo («consta da lista do INE», com o subsector), sem alterar o âmbito nem bloquear o nome. A forma jurídica empresarial continua a dar SPE, e a ausência da lista não constitui sinal de nada. O subsector da lista de siglas alimenta a variável `SetorPublicoEmpresarial` do MAXQDA nos documentos com âmbito `S`.

Continua a fazer falta uma lista da DGAEP com as entidades cujos trabalhadores estão sob a LTFP, que responderia diretamente à pergunta do RNC.

### 4.4 Código IRCT

O `COD: (IRCT)` publicado no BTE é o identificador de acto de negociação da DGERT com um dígito de família antecedido: `27251` corresponde ao acto `7251` (contrato coletivo) e `47252` ao acto `7252` (acordo de empresa). Esse identificador é estável entre revisões da mesma convenção ao longo dos anos, o que foi verificado por cruzamento do índice do BTE 31/2026 com a folha «Negociação coletiva» do registo da DGERT: dos 1.860 actos do registo, 1.110 abrangem mais do que um ano, e o acto 6651 (AEVP com a FESAHT) vai de 2018 a 2026.

É isto que permite reunir toda a história de uma convenção com `ls 1_fontes/irct/*/*_027251_*` (todas as famílias, incluindo as extensões e adesões dessa convenção), e ligar o trabalho do RNC ao registo da DGERT através do acto de negociação. O catálogo desta aplicação guarda o código completo em `cod_irct` e, nas portarias e adesões, o da convenção de base em `cod_irct_base`; a coluna `acto_negociacao` existe só no catálogo do `crl-app-cct`.

Estão verificados dois dígitos de família, o `2` e o `4`. Os dígitos dos acordos coletivos de trabalho, portarias de extensão, acordos de adesão e decisões arbitrais não estão determinados, e a DGCP não publica a tabela. O `crl-app-cct` não os infere: um código de cinco algarismos cuja família não esteja verificada sai com `acto_negociacao` vazio, ficando o código completo na coluna `cod_irct`. Uma coluna vazia é visível; uma junção errada com o registo da DGERT não é.

### 4.5 Siglas

Duas situações distintas, com respostas distintas.

**Quantas siglas.** O nome leva duas: a primeira entidade empregadora e o primeiro sindicato. As restantes entidades ficam no catálogo e na coluna Outorgantes da biblioteca. A fonte única das siglas é a `lista_siglas_global`, com siglas até 25 caracteres.

**Siglas em falta.** Nem toda a entidade tem sigla na lista, sobretudo as empresas em acordos de empresa. Por decisão de 27/11/2026, a aplicação aceita por regra um rótulo derivado do nome (`EmpresaMetropolitana`, `APSolutionsGMBH`) e assinala-o como informação, sem bloquear; as entidades novas ficam em `siglas_novas.csv`. Para o substituir, acrescenta-se a sigla à lista antes de nomear, porque depois o nome não muda.

**Siglas por confirmar.** Quando a entidade está na lista com pendentes, ou o nome aponta para mais de uma sigla, o documento fica `por_confirmar`: não é nomeado nem convertido. A equipa decide na janela **Aprovar siglas pendentes…**, que lê `0_gestao/catalogo/siglas_pendentes.csv` e grava cada decisão, com o responsável, no diário `0_gestao/vocabularios/decisoes_siglas.csv`. O diário é o único ficheiro de siglas que a equipa escreve; o `siglas.csv` da pasta é gerado a partir da lista da aplicação e do diário. Fundamentação em [ADR-0027](adr/0027-siglas-fonte-unica-e-diario.md).

**Siglas duplicadas.** A regra seguinte foi aplicada pelo `crl-app-cct` ao construir o registo de organizações da DGERT (`siglas_organizacoes.csv`), que é uma das fontes da `lista_siglas_global`; esta aplicação não reconstrói esse registo. Das 2.403 organizações do registo, 391 siglas são pedidas por mais do que uma organização distinta. Decidir caso a caso produziria `SNM` num ficheiro e `SNMot` noutro consoante quem processasse o boletim, e um nome atribuído não muda. A desambiguação é feita por uma escada de candidatos, percorrida por ordem até encontrar um livre:

```text
1. SIGLA                         SNM
2. SIGLA + palavra distintiva    SNMotoristas
3. SIGLA + concelho da sede      SNMLisboa
4. SIGLA + 1.ª e 2.ª palavras
5. SIGLA + código DGERT          SNM14021       garantidamente único
```

Quatro propriedades tornam a regra utilizável. Só se altera o que colide, pelo que uma sigla usada por uma única organização permanece como está. Fica com o primeiro degrau a linhagem de código DGERT mais baixo, que é a mais antiga no registo, e não a primeira a ser processada, pelo que o resultado não depende da ordem. A unicidade ignora maiúsculas, porque em Windows e macOS `SNMotoristas` e `SNMOTORISTAS` designam o mesmo ficheiro. E uma sigla atribuída não é reatribuída: o construtor fixa o vocabulário anterior, e recalcular tudo exige `--reatribuir`.

O construtor falha, em vez de avisar, se restar um duplicado, porque a escada só termina em candidatos livres e um duplicado restante indica defeito na regra.

Gerações da mesma organização não constituem conflito: o SITESE mudou de nome seis vezes e continua a ser o SITESE. A linhagem lê-se dos dois primeiros componentes do código DGERT.

Medição sobre o export de 16/09/2026: 2.403 organizações, 2.009 siglas distintas à saída, 391 desambiguadas, nenhum duplicado. A coluna `sigla_base` guarda a sigla original e a `origem_sigla` regista a desambiguação. Fundamentação em [ADR-0017](adr/0017-regra-de-desambiguacao-de-siglas.md).

O exemplo `SNM` ilustra a regra sem ser uma saída real, porque no registo da DGERT o Sindicato Nacional dos Motoristas não tem acrónimo. Saídas reais: `ACE` dá `ACEAbrantes`, `AIM` dá `AIMoagem`, `AES` dá `AESines`, `ACIS` dá `ACISBeira`, e `AIT` dá `AITomate` e `AITLisboa` para duas associações distintas de industriais de tomate.

### 4.6 Famílias documentais

O BTE publica seis famílias de documento relevantes para o RNC.

| Família | Letra no nome | Pasta | Tipos | Natureza | Tem articulado |
|---|---|---|---|---|---|
| `convencao` | C | `convencoes/` | CCT, ACT, ACEP, ACCE, ACCG, AE, DA, e as suas alterações, retificações e deliberações | o articulado, e a decisão arbitral que o substitui | sim |
| `extensao` | E | `portarias_extensao/` | PE, PCT, PRT | ato do Governo que alarga o âmbito de uma convenção a quem não está filiado nas partes, ou fixa condições de trabalho | não |
| `adesao` | D | `acordos_adesao/` | AA | uma parte adere a convenção de que não era outorgante | não |
| `cessacao` | X | `cessacoes_vigencia/` | CES-VIG | aviso sobre a data de cessação da vigência de uma convenção | não |
| `acordao` | J | `acordaos/` | ACORDAO | acórdão (jurisprudência) publicado no BTE | não |
| `aviso` | V | `avisos/` | AVISO, AV | projeto de portaria, denúncia, caducidade | não |

Uma portaria de extensão tem dois ou três artigos sobre âmbito e produção de efeitos, sem cláusula de retribuição, de tempo de trabalho ou qualquer outra que o livro de códigos procure. Codificá-la como convenção produz contagens erradas sem produzir erro.

Cada família tem a sua pasta, plana, e a sua letra no nome. A letra permite distinguir à vista uma portaria de extensão da convenção que estende, que partilham a obra. O âmbito consta do nome de todos os ficheiros e já não subdivide nenhuma pasta.

Os avisos têm pasta própria e o ficheiro é conservado. As relações entre documentos ficam no catálogo e em `0_gestao/catalogo/relacoes_documentais.json` (ver 6.1).

Todas as famílias podem ser convertidas para Markdown, e cada uma tem o seu XLSX de variáveis MAXQDA (tipologias A a E, [ADR-0024](adr/0024-variaveis-de-documento-maxqda.md)). As retificações e deliberações recebem `Retificação` e `Deliberação` nos subtipos, para se poderem excluir do estudo. Que famílias entram na codificação decide a equipa; no `crl-app-cct`, só as convenções PRI e SPE entram no pipeline, e as restantes ficam recolhidas e catalogadas.

Um tipo que a aplicação não conheça é registado e consta do resumo da recolha, mas não é descarregado. Fundamentação da separação em pastas em [ADR-0018](adr/0018-familias-documentais-em-pastas-separadas.md).

### 4.7 Chave única: obra e versão

A chave única tem dois níveis, os mesmos que o ELI (European Legislation Identifier) e o Akoma Ntoso usam (modelo FRBR: obra, expressão, manifestação). Isso torna a correspondência direta, se a DGCP vier a publicar identificadores nesses formatos.

```text
Obra:    027251                     EP001-2026
Versão:  027251-20260822C           EP001-2026-20260122C
          │      │       └── C = texto completo; P = parcial
          │      └── data de publicação no BTE, AAAAMMDD
          └── obra
```

1. **Obra.** A convenção ao longo do tempo. Setor privado e SPE: o código DGERT com 6 dígitos (`27251` passa a `027251`; o zero à esquerda prevê crescimento e não altera o código). Administração Pública, sem código DGERT: `EP` + n.º do acordo coletivo de empregador público com 3 dígitos + ano (`EP001-2026`); acordos coletivos de carreira especial: `CE` com a mesma forma (`CE057-2025`); acordos coletivos de carreiras gerais: `CG` com a mesma forma (`CG001-2009`), regra aprovada a 03/12/2026 e aplicada desde 09/12/2026 ([issue #45](https://github.com/calvicius-af/crl-pdf-markdown/issues/45)). É o sexto campo do nome.
2. **Versão: data de publicação.** A versão identifica-se pela data do BTE em que foi publicada, no formato AAAAMMDD (decisão de 02/12/2026). Contam como versões o texto inicial, as revisões globais e as alterações, como tem sido prática. Retificações e deliberações de comissão paritária não são versões: ligam-se à versão que corrigem ou interpretam (ver 4.8).
3. **Completa ou parcial.** C quando a publicação traz o texto integral: texto inicial, revisão global ou alteração com texto consolidado. P nos restantes casos. No índice de 2026 há 146 versões C e 143 P. É este campo que permite encontrar a «versão completa anterior» para as comparações.
4. **Duas versões da mesma obra no mesmo dia.** Acontece quando o mesmo código DGERT cobre acordos paralelos com sindicatos diferentes, publicados no mesmo boletim. No índice de 2026 há dois casos: três alterações do código 44980 (STCP) a 08/01/2026 e duas do código 46363 (ADP Fertilizantes) a 15/01/2026. Nesses casos, e só neles, a chave acrescenta o SEQ antes da letra. A deteção considera todas as publicações conhecidas no índice, mesmo as ainda não descarregadas, para que a chave não mude quando a segunda for nomeada: `044980-20260108-018P`, `044980-20260108-019P`, `044980-20260108-021P`. Como publicações com a mesma data saem no mesmo boletim, e portanto no mesmo índice, a aplicação deteta sempre o caso no momento da nomeação.

**Porque a data e não um número de ordem.** Um número de ordem (`V012`) exige o histórico completo de cada convenção, que só temos para 2026, e obriga a renumerar se faltar uma publicação na base de dados. A data não depende do histórico, conhece-se no momento da publicação e continua a ordenar as versões cronologicamente. Reduz assim o risco de erro humano por uma retificação ou alteração não registada.

A versão não entra no nome do ficheiro: obtém-se da obra (no nome), da data do BTE (no índice) e do campo C ou P (no catálogo). A aplicação escreve-a na coluna «Versão» do catálogo e do `metadados_sharepoint.xlsx`.

**Correspondência com Akoma Ntoso e ELI.** O Akoma Ntoso identifica a versão pela data, depois de `@` ([convenção de nomes Akoma Ntoso 1.0, OASIS](https://docs.oasis-open.org/legaldocml/akn-nc/v1.0/akn-nc-v1.0.html)). Como a versão já é a data de publicação no BTE, a conversão é mecânica: `027251-20260822C` corresponde a `/akn/pt/act/cct/dgert/2026/027251/por@2026-08-22`. O modelo de URI do ELI usado pelo Diário da República não foi confirmado, nem se cobre o BTE; verificação na [página ELI do Diário da República](https://diariodarepublica.pt/dr/geral/ligacoes-interesse/identificador-europeu-legislacao-eli) e no [registo ELI de Portugal](https://eur-lex.europa.eu/eli-register/portugal.html).

**Publicitação pela DGCP.** A DGCP já usa no índice uma referência por publicação (`CCT.20250429.193/2025`). A chave acrescenta a convenção a que a publicação pertence; a data é a mesma que a DGCP já usa nessa referência. Sugere-se propor à DGCP duas colunas no índice, Obra e Versão.

### 4.8 Versão abrangida: extensões, adesões, retificações e deliberações

Uma portaria de extensão ou um acordo de adesão aplica-se a uma versão concreta da convenção; uma retificação ou uma deliberação de comissão paritária corrige ou interpreta uma versão concreta. Para que esta ligação sobreviva a uma perda de metadados, fica no próprio nome, a seguir à obra: o SEQ e o ano da publicação dessa versão no BTE.

O SEQ e o ano mantêm-se no nome, em vez da data, porque identificam a publicação sem ambiguidade, mesmo nos casos raros em que a mesma obra tem duas versões no mesmo dia (4.7, ponto 4). A referência do índice traz também a data (`CCT.20250429.193/2025`), pelo que a chave da versão abrangida (`027157-20250429…`) se obtém do catálogo.

```text
2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB.pdf
                 │      └── versão estendida: documento 193/2025 da DGCP
                 └── obra: convenção 027157
```

1. A referência vem da coluna `DocAlteradosPorEste` do índice (`CCT.20250429.193/2025`). Existe em todas as 119 extensões e adesões do índice de 2026.
2. Quando o documento refere mais de uma versão (12 dos 119 casos), o nome leva a mais recente; as restantes ficam no catálogo e na coluna «Altera ou abrange».
3. Na Administração Pública a referência pode vir como número do acordo no Diário da República e não como documento da DGCP. Nesse caso o nome não leva este campo e a aplicação assinala-o.

**Duas versões ativas da mesma convenção.** Se uma convenção for revista e uma entidade aderente não aderir à nova versão, a versão anterior continua a aplicar-se a essa entidade. A vigência trata-se por âmbito de aplicação, e não como um estado único da versão:

1. Cada versão tem uma vigência: em vigor; substituída; ou substituída com aplicação residual.
2. Uma versão fica «substituída com aplicação residual» quando existe uma versão mais recente, mas ainda há uma adesão ou extensão ligada a ela que não foi renovada. Calcula-se a partir dos nomes dos ficheiros E e D.
3. As versões ativas de uma obra são a mais recente e as que têm aplicação residual, cada uma com as entidades a que se aplica.
4. Nas comparações, a «versão completa anterior» procura-se na linha principal da obra; as versões residuais não interferem.

Esta regra é uma hipótese de trabalho: saber quando uma adesão caduca ou acompanha as revisões seguintes depende do texto do acordo de adesão e do regime do Código do Trabalho, e deve ser validado por quem acompanha o regime jurídico. A aplicação ainda não calcula a vigência.

---

## 5. Temas

Os temas, o `temas.csv` e os codebooks pertencem ao `crl-app-cct`. Esta aplicação não lê o `temas.csv` nem gera `4_temas/`; a regra de organização abaixo mantém-se para a equipa.

Os temas são um vocabulário e não uma arrumação. Vivem num único ficheiro, `vocabularios/temas.csv`, com as colunas `codigo_roteiro`, `descricao_roteiro`, `codigo_europeu`, `nivel`, `ativo_em`, `perita_responsavel` e `codebook`.

A razão é a transição em curso para o modelo europeu (Eurofound, OCDE, WageIndicator), que substitui os pontos do roteiro atual (4.5 a 4.20) por 12 macro temas (`C1_PROFISSOES` a `C12_TECNOLOGIA_VERDE`), com metadados de nível 1 e classificação de cláusulas de nível 3. Com os temas nos nomes das pastas, como estavam no SOP v1.0 e no README v1, a transição obrigaria a mexer em toda a árvore de ficheiros e em todas as ligações que dela dependem. Assim, mudar de modelo passa a ser editar um CSV. As séries históricas mantêm-se porque as duas colunas de código coexistem.

A coluna `codebook` liga o vocabulário à aplicação: um tema novo é um ficheiro YAML em `codebooks/`, nunca uma alteração ao código, e o `temas.csv` diz qual é o YAML de cada tema.

A única exceção é `4_temas/`, que usa o tema no nome por ser o ponto de entrega a pessoas externas. Cada perita recebe a sua pasta e não precisa de navegar o resto.

```text
4_temas/
├── C9-SALARIOS/
│   ├── 2026_C9-SALARIOS_segcod_20270401.xlsx
│   ├── 2026_C9-SALARIOS_matriz_20270401.xlsx
│   └── LEIAME.md          gerado: âmbito do tema, códigos, prazo, contacto
└── C10-TEMPO-TRAB/
```

Estas pastas são geradas a partir do `temas.csv` e nunca criadas à mão. Se no ano seguinte os temas forem outros, apagam-se e regeneram-se, sem afetar o resto da estrutura. Se um tema não consta do `temas.csv`, o que falta é a linha no `temas.csv`.

---

## 6. Catálogo

`0_gestao/catalogo/catalogo_irct_2026.csv` tem uma linha por documento e é escrito pela aplicação sempre que corre a nomeação (**Recolher PDFs**, **Organizar PDFs** ou `crl-md name --workspace RNC_Dados_2026`). Há um catálogo por ano de publicação. A chave de cada linha é a coluna `chave`, estável entre execuções.

As colunas vêm do índice do BTE e da nomeação:

1. **Identificação:** `chave`, `ano`, `num_bte`, `id_dgert`, `tipo`, `familia`, `titulo`, `cod_irct`, `url`, e a origem no índice (`indice`, `folha`, `posicao`).
2. **Convenção de base e portaria:** `cod_irct_base`, `portaria_dr`, `data_publicacao_dr`, `em_vigor`, cada uma com a respetiva origem quando foi inferida.
3. **Outorgantes:** `outorgantes` e `outorgantes_origem`.
4. **Relações:** `altera` e `alterado_por` (ver 6.1).
5. **Tipologia:** `familia_origem`, `tipo_documental`, `ambito_documental`, `regra_tipologia`, `tipologia_versao`, `tipo_acordo_base`, `referencia_acordo_base`, `texto_consolidado`, `operacao_documental`, `processo_irct` e `relacoes_documentais`.
6. **Nomeação:** `nome_canonico`, `estado_nomeacao`, `estado_proposta`, `motivo`, `sha256`, `ambito_origem` e `versao` (ver 4.7).

E uma coluna da equipa, `observacoes_equipa`.

Regerar o catálogo não apaga trabalho humano. As linhas anteriores são recuperadas pela `chave`, e as colunas que a aplicação não escreve, incluindo as que a equipa acrescente, são conservadas. Uma linha que deixe de aparecer no registo também é conservada. Um catálogo anterior sem a coluna `chave`, ou com chaves repetidas, faz a nomeação parar antes de copiar qualquer PDF, para não perder trabalho.

O resultado de cada nomeação, com os avisos, fica também em `0_gestao/catalogo/nomeacao.csv`. O catálogo alimenta a biblioteca SharePoint através do `metadados_sharepoint.xlsx` (ver 2.3): a fonte de verdade é um ficheiro regerável.

O catálogo do `crl-app-cct` (`python -m cct.catalogo`) tem outras colunas, como `processavel`, `acto_negociacao`, `relacao`, `materias_detectadas`, `sectores_a_classificar`, `pagina_inicio` e `pagina_fim`, e cinco colunas da equipa (`temas_atribuidos`, `tecnico`, `data_validacao`, `perita` e `observacoes`). As secções 6.2 e 6.3 descrevem essas colunas.

### 6.1 Relações entre documentos

A coluna de alterações do índice tem formato regular, `CCT-ALT.20250708.321/2025`, com tipo, data e sequencial do ano do documento alterado. A aplicação guarda-a em `altera`, e a coluna inversa do índice em `alterado_por`.

O dialeto técnico do índice parte esta cadeia em duas colunas, `DocAlteradosPorEste` e `DocAlteradosPorEste2`. A aplicação junta-as; ler apenas a primeira perderia metade da cadeia sem o assinalar.

Nas portarias de extensão e nos acordos de adesão, a convenção de base resolve-se a partir desta cadeia e fica em `cod_irct_base`; é o código que entra no campo OBRA do nome (ver 4.7). Nas cessações e nas operações sobre acordos da Administração Pública (alterações e deliberações), a coluna `relacoes_documentais` regista a relação (`altera`, `delibera_sobre`, `cessa_vigencia_de` ou `acordo_base`) e se o documento de destino foi encontrado no lote (`ligado`, `ambiguo` ou `fora_do_lote`). O conjunto fica também em `0_gestao/catalogo/relacoes_documentais.json`.

O que o documento faz à convenção a que se refere não se lê da coluna do índice, cujo formato é igual em todos os casos, mas do tipo do documento:

| Tipo | Significado |
|---|---|
| CCT-ALT, AE-ALT | revisão do próprio articulado |
| PE, PCT, PRT | alarga o âmbito da convenção a terceiros |
| AA | uma parte passa a estar abrangida |
| AVISO | menciona, sem produzir efeito |

Sem esta distinção, uma contagem de revisões de uma convenção incluiria portarias que nunca lhe alteraram o articulado. No `crl-app-cct`, esta distinção fica nas colunas `relacao` e `relacao_alvo`.

### 6.2 Sectores e matérias

A coluna dos sectores do índice mistura dois vocabulários. No BTE 31/2026, «VINHOS E BEBIDAS ESPIRITUOSAS», «VITICULTURA» e «COMÉRCIO POR GROSSO DE BEBIDAS» são sectores, enquanto «REMUNERAÇÕES» e «SUBSÍDIO DE REFEIÇÃO» são matérias reguladas.

Esta aplicação copia a coluna tal como vem para a coluna Setores da biblioteca. A classificação na CAE faz-se para o MAXQDA, pela tabela `maxqda_cae_setores.csv`, com uma linha por descritor do índice, que a equipa valida; enquanto a tabela estiver por preencher, as variáveis CAE ficam na folha `Revisao` do XLSX ([ADR-0024](adr/0024-variaveis-de-documento-maxqda.md)).

O `crl-app-cct` separa as matérias, que constituem um conjunto pequeno e fechado, o do livro de códigos, e trata como candidato a sector tudo o resto, em `sectores_a_classificar`. Reconhecem-se matérias e não sectores porque as matérias são estáveis e poucas, enquanto os sectores são abertos e acompanham a CAE.

### 6.3 Páginas

O nome que o BTE atribui ao PDF codifica o intervalo de páginas em dois blocos de quatro dígitos: `00260057.pdf` corresponde às páginas 26 a 57. O `crl-app-cct` extrai-o para as colunas `pagina_inicio` e `pagina_fim`, porque a coluna `PagVersaoEscrita` do índice vem vazia no dialeto técnico. Esta aplicação conserva o nome de origem do PDF em `2_processamento/recolha_original/` e no registo, mas não extrai as páginas para o catálogo.

---

## 7. Vocabulários controlados

Os vocabulários vêm dentro da aplicação, em CSV com separador `;` e UTF-8, versionados com o código (`src/crl_markdown/vocabularios/` no repositório). Ao abrir uma pasta RNC, a aplicação copia-os para `0_gestao/vocabularios/` quando ainda lá não estão, sem substituir os que a equipa editou. As siglas são a exceção: na pasta de trabalho são geradas pela aplicação e não se editam (ver 4.5).

| Ficheiro em `0_gestao/vocabularios/` | Conteúdo | Quem escreve |
|---|---|---|
| `decisoes_siglas.csv` | diário das decisões de siglas, com data e responsável | a equipa, na janela **Aprovar siglas pendentes…** |
| `lista_siglas_efectiva.csv`, `siglas.csv`, `siglas.manifest.json` | siglas em uso: a lista da aplicação mais o diário | a aplicação; não editar |
| `anteriores/` | versões anteriores das siglas geradas | a aplicação |
| `empregadores_ambito.csv` | empregadores com âmbito conhecido (ver 4.3) | a equipa; semente com 10 entradas, por completar |
| `entidades_administracao_publica.csv` | 4.241 entidades do sector institucional S.13 (INE, 2025) | cópia da aplicação |
| `siglas_organizacoes.csv` | 2.403 organizações do registo da DGERT, com sigla, lado, concelho e estado | cópia da aplicação (construída no `crl-app-cct`) |
| `tipologias_documentais.json` e `.md` | regras de família, tipo e âmbito dos avisos, deliberações e cessações | cópia da aplicação |
| `perfis_auditoria.json` e `.md` | o que a auditoria exige a cada tipologia | cópia da aplicação |
| `maxqda_subtipos.csv`, `maxqda_marcacoes_ipt.csv`, `maxqda_cae_setores.csv` | tabelas das variáveis MAXQDA ([ADR-0024](adr/0024-variaveis-de-documento-maxqda.md)) | a equipa; a tabela CAE vem só com o cabeçalho |

A fonte das siglas, `lista_siglas_global.csv`, não é copiada para a pasta: fica dentro da aplicação e serve de semente. Quando uma atualização traz uma lista nova, a aplicação volta a gerar as siglas da pasta e reaplica o diário, sem perder decisões. As decisões da estação passam para o repositório com `scripts/acrescentar_siglas.py --diario`. Detalhe no [README dos vocabulários](../vocabularios/README.md).

Uma tabela que a equipa edita na pasta não é substituída por uma atualização da aplicação, nem recebe as linhas novas que a versão do pacote traga. Recomenda-se que a nota de cada versão diga quando o pacote muda uma destas tabelas.

No `crl-app-cct` há ainda `siglas_ambiguas.csv`, `actos_negociacao.csv`, `tipos_documento.csv`, `estados.csv` e `temas.csv`, reconstruídos com `scripts/construir_vocabularios.py` e `scripts/construir_entidades_publicas.py`. Esses scripts não existem nesta aplicação; `actos_negociacao.csv` e `tipos_documento.csv` estão na pasta `vocabularios/` do repositório, mas a aplicação não os lê ([issue #40](https://github.com/calvicius-af/crl-pdf-markdown/issues/40)). Nesse registo, a coluna `origem_sigla` declara de onde veio cada sigla (`registo`, `derivada` ou `recurso`), e as de origem `recurso` não são carregadas como siglas confirmadas.

**Regra geral:** um valor que não conste do vocabulário acrescenta-se ao vocabulário, com data e responsável. É o que impede que «Teletrabalho», «teletrabalho» e «Tele-trabalho» coexistam como valores distintos.

---

## 8. Regras de higiene

1. Não editar ficheiros em `1_fontes/`. O que chegou de fora fica como chegou.
2. Uma versão ativa por documento. As anteriores vão para `9_arquivo/` com data no nome.
3. Não duplicar. Se um ficheiro é necessário em dois sítios, referencia-se o caminho.
4. Limpar antes de arquivar: `Thumbs.db`, `.DS_Store`, `~$*.docx`, atalhos `.url`.
5. Máximo de quatro níveis de pastas. Se parecer necessário um quinto, o que falta é um ficheiro-índice.
6. Nomes apenas com letras sem acento, dígitos, `_` e `-`. O sublinhado separa campos; o hífen separa itens dentro de um campo.
7. Sem dados pessoais nos nomes de ficheiro. As siglas são de organizações. As iniciais de quem valida aparecem nos `.mqex` e no log de integração.

### 8.1 Os dois dialetos do índice

A DGERT distribui o índice do BTE em dois formatos de cabeçalho, sem qualquer campo relevante em comum além de `Ano`, `CAE` e `Outorgantes`.

| Campo | Dialeto de rótulo (2025) | Dialeto técnico (2026) |
|---|---|---|
| tipo | `TIPO DE DOCUMENTO:` | `TipoSubTipoDoc` |
| código | `COD: (IRCT)` | `CodigoGEPDGERT` |
| boletim | `Nº DO BOLETIM:` | `NBTE` |
| ficheiro | `Página (criado)` | `NomePDF` |
| ligação | `Link para o documento (CRIADO)` | `URLPDF` |

A aplicação lê os dois: cada campo interno aceita os equivalentes de ambos os lados, e a comparação faz-se sobre o nome normalizado, sem acentos, pontuação nem maiúsculas, e não pela posição da coluna. Um cabeçalho desconhecido deixa a coluna vazia. Uma linha sem um campo essencial (ano, número do BTE, nome do PDF) consta do resumo como problema, e um índice sem colunas reconhecidas faz a recolha falhar.

### 8.2 Limites do registo da DGERT

O `data-export_….xlsx` não cobre a Administração Pública, o que foi verificado: zero registos com tipo ACEP; zero municípios, câmaras, freguesias, universidades ou politécnicos no registo de empregadores; as únicas categorias existentes são associação, federação, união e confederação de empregadores; e os 1.358 «Acordo coletivo de trabalho» são todos do privado, ao abrigo do artigo 2.º do Código do Trabalho e não da LTFP.

A razão é estrutural: um município não é uma associação de empregadores, e os IRCT da Administração Pública são depositados na DGAEP.

Daí três consequências. A tabela de siglas cobre bem o lado sindical, incluindo SINTAP, FESAP, FNSTFPS e STAL, que negoceiam também no privado, mas não tem empregadores públicos, que terão de ser acrescentados à medida que apareçam. Qualquer estatística de cobertura calculada a partir deste export respeita ao sector privado e público empresarial, e tem de o declarar. E processar a Administração Pública exigirá uma segunda fonte, do lado da DGAEP, para a qual o campo `APU` já está preparado.

A coluna `Ativa ou Extinta` do registo indica o estado de registo e não de atividade: há organizações marcadas «Activa» sem atividade registada há mais de dez anos. Para saber se uma organização está em atividade, usa-se a coluna `ultima_atividade`, que o `siglas_organizacoes.csv` transporta.

---

## 9. O que falta fazer

| # | Tarefa | Esforço | Depende de |
|---|---|---|---|
| 1 | Preencher e validar a tabela `maxqda_cae_setores.csv` (rascunho de 09/12/2026). Sem ela, as variáveis CAE ficam na folha `Revisao`. | 1 dia | equipa ([issue #37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37)) |
| 2 | Piloto de importação no MAXQDA 27: Markdown com títulos e tabelas e XLSX de variáveis das cinco tipologias. | meio dia | equipa ([issue #37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37)) |
| 3 | Confirmar a regra `CG` dos acordos coletivos de carreiras gerais (4.7) com o documento real, quando um índice o trouxer. A regra está aplicada desde 09/12/2026. | uma hora | número e ano do acordo real ([issue #45](https://github.com/calvicius-af/crl-pdf-markdown/issues/45)) |
| 4 | Verificar portarias de extensão e acordos de adesão com dados reais, em particular a convenção de base e a versão abrangida (4.8). | meio dia | índices de 2026 |
| 5 | Completar o `empregadores_ambito.csv` com os empregadores SPE e APU conhecidos, a começar pelas 174 entidades com forma empresarial em S.13. | 1 dia | equipa |
| 6 | Obter da DGCP a tabela de famílias do `COD: (IRCT)`, ou inferir os dígitos em falta (4.4). | meio dia com a tabela; 1 dia por inferência | DGCP, ou 3 a 4 índices do BTE |
| 7 | Migrar o ciclo anterior para esta estrutura (ver 10). | 2 a 3 dias | equipa |
| 8 | Renomear de uma vez os ficheiros já nomeados no esquema `adr0022`, com `crl-md migrate-names` (ver 10), antes da codificação no MAXQDA. | meio dia | decisão de calendário |
| 9 | Confirmar o Power Automate no tenant e criar o fluxo da secção 2.3 com cinco ficheiros de teste. | meio dia | informática, se houver bloqueio |
| 10 | Criar as colunas e as vistas da secção 2.2 na biblioteca. | meio dia | permissões já confirmadas para colunas |
| 11 | Calcular a vigência (4.8) quando houver índices dos anos anteriores. | a estimar | índices do BTE anteriores a 2026 |
| 12 | Completar o `temas.csv` a partir do `plano_transicao_livro_codigos_europeu.xlsx` (só `crl-app-cct`). Sem ele, `4_temas/` não se gera. | 1 dia | ficheiro que não está no repositório |

Nenhuma destas tarefas impede começar o ciclo de 2026. As tarefas 1 e 2 são as que faltam para usar as variáveis no MAXQDA; as tarefas 3, 6 e 12 dependem de informação que ainda não existe no projeto.

---

## 10. Migração do ciclo anterior

| Ciclo 2025 (SOP v1.0 e README v1) | Estrutura atual |
|---|---|
| `01_roteiro/` | `0_gestao/roteiro/` e `0_gestao/livro_codigos/` |
| `02_recolha/bte/` | `1_fontes/bte_completo/` |
| `02_recolha/convencoes/por_sigla/` | `1_fontes/irct/convencoes/` |
| `02_recolha/fontes_primarias/` | `1_fontes/externas/` |
| `03_analise/maxqda/` | `3_analise/master/` e `3_analise/mqex/` |
| `03_analise/comparacoes/` | `3_analise/comparacoes/` |
| `03_analise/temas_transversais/NN_tema/` | `4_temas/{CODIGO}/`, gerado a partir do `temas.csv` e não migrado |
| `04_redacao/` | `5_redacao/` e `6_relatorio/` |
| lista SharePoint de metadados | `0_gestao/catalogo/`, que a alimenta |

Na árvore da aplicação, o esquema de 2025 reunia tudo o que não era convenção numa única pasta `data/raw/bte/bte_AAAA/extensoes/`. Ao migrar, esses ficheiros separam-se pelo token de família do nome: `PE` para `portarias_extensao/`, `AA` para `acordos_adesao/` e `AV` para `avisos/`, onde o ficheiro é conservado (ver 4.6).

**Ficheiros de anos anteriores.** Os ficheiros já nomeados noutro esquema também passam para `crl2026`, incluindo os de anos anteriores, para que as versões a comparar se encontrem pelo mesmo esquema (decisão de 02/12/2026). Os dados de cada ano ficam em pastas de trabalho distintas (`RNC_Dados_2025/`, `RNC_Dados_2026/`), e o comando corre sobre uma de cada vez. Um projeto MAXQDA já codificado referencia os documentos pelo nome antigo: a tabela de correspondência permite refazer essa ligação, e a renomeação deve correr antes de nova codificação.

**Do esquema `adr0022` para `crl2026` (ciclo de 2026).** Os ficheiros de 2026 já nomeados no esquema `adr0022` (ou `v4`) passam para `crl2026` uma única vez, antes da codificação no MAXQDA. Até lá, a aplicação conserva o nome já atribuído e assinala a diferença. Faz-se com um comando próprio, em três passos:

```bash
# 1. simulação: não move nada; escreve a tabela proposta
crl-md migrate-names --workspace RNC_Dados_2026
#    rever 0_gestao/catalogo/correspondencia_nomes_crl2026_simulacao.csv

# 2. cópia de segurança da pasta de trabalho (ou trabalhar sobre uma cópia)

# 3. aplicação
crl-md migrate-names --workspace RNC_Dados_2026 --aplicar
```

O que o comando faz, ao aplicar:

1. Calcula o nome `crl2026` de cada documento já nomeado noutro esquema, com as mesmas regras e siglas do `crl-md name`. Um documento com sigla ou metadados por confirmar não é renomeado e fica assinalado na tabela.
2. Verifica cada PDF pelo SHA-256 do registo e recusa substituir um ficheiro existente. Dois documentos com o mesmo nome novo ficam ambos por renomear.
3. Escreve a tabela de correspondência `0_gestao/catalogo/correspondencia_nomes_crl2026.csv` antes de mover qualquer ficheiro, com o nome e o caminho antigos e novos, o SHA-256 e o estado de cada linha. Numa segunda execução, as linhas novas juntam-se às anteriores.
4. Move cada PDF para a pasta plana da sua família (`convencoes/PRI/` passa a `convencoes/`) e apaga as subpastas `PRI/`, `SPE/` e `APU/` que fiquem vazias. A instalação no destino é exclusiva: se outro processo criar entretanto um ficheiro com o nome novo, esse ficheiro é conservado e o documento fica por renomear.
5. Renomeia também as pastas de comparação (`3_analise/comparacoes/<nome>/`), o PDF atual e o Excel de comparação das versões até à 0.4.0rc11 que lá estejam, e atualiza as colunas `pasta` e `comparacao` do `pendentes.csv`.
6. Atualiza o registo (guardando o nome e o caminho anteriores), o catálogo e o `metadados_sharepoint.xlsx`.
7. Lista na tabela, sem os alterar, outros ficheiros da pasta de trabalho cujo nome comece pelo nome antigo (por exemplo, Markdown já convertido), para revisão manual.

Se a execução for interrompida, basta repeti-la: um PDF que já está no destino com o mesmo SHA-256 conta como renomeado, e o `pendentes.csv` é atualizado a partir da tabela de correspondência gravada. Um nome já importado no MAXQDA não muda com este comando; por isso deve correr antes da codificação.

---

## 11. Ferramentas

Na janela da aplicação, os botões do separador «Preparar e conferir» fazem o mesmo que os comandos abaixo. Os comandos usam o executável `crl-md` da instalação de desenvolvimento ([README](../README.md)).

| Comando | Botão na janela | Função |
|---|---|---|
| `crl-md init RNC_Dados_2026` | **Criar / usar pasta RNC…** | Cria as pastas em falta e copia os vocabulários (ver 7) |
| `crl-md collect --workspace RNC_Dados_2026` | **Recolher PDFs (usa internet)** | Lê os índices, descarrega os PDF e nomeia. Só liga à rede com `--confirmar-rede`, e só para anfitriões de uma lista fechada |
| `crl-md name --workspace RNC_Dados_2026` | **Organizar PDFs (sem rede)** | Atribui os nomes `crl2026`, arruma por família e escreve o catálogo, o `metadados_sharepoint.xlsx` e os XLSX de variáveis MAXQDA. Sem `--aplicar` apenas simula |
| (sem comando) | **Aprovar siglas pendentes…** | Decide as siglas que bloqueiam documentos e organiza de novo (ver 4.5) |
| `crl-md migrate-names --workspace RNC_Dados_2026` | (sem botão) | Renomeia de uma vez para `crl2026` os ficheiros nomeados num esquema anterior (ver 10). Sem `--aplicar` apenas simula |
| `crl-md convert --workspace RNC_Dados_2026 --familia convencao` | **Construir Markdown** | Converte os PDF da família para Markdown, com auditoria, em `2_processamento/texto/` |
| `crl-md maxqda-variables --workspace RNC_Dados_2026` | **Gerar variáveis MAXQDA (sem rede)** | Regenera os XLSX de variáveis sem renomear |
| `crl-md deliver --out … --destination …` | **Entregar aprovados…** | Entrega o Markdown aprovado com o relatório de conformidade |
| `crl-md prepare-comparisons`, `convert-comparisons`, `compare` e `mark-comparisons` | **Comparar versões…** | Comparação com a versão completa anterior e marcas para o MAXQDA ([ADR-0038](adr/0038-comparar-versoes-na-aplicacao.md)) |
| `crl-md doctor` | (sem botão) | Verifica a instalação e guarda instruções de reparação |

### 11.1 Processar um número do BTE

```bash
# 1. simulação da recolha: não liga à rede
crl-md collect --workspace RNC_Dados_2026

# 2. recolha efetiva (única fase que acede à rede); nomeia no fim
crl-md collect --workspace RNC_Dados_2026 --confirmar-rede

# 3. rever os avisos em 0_gestao/catalogo/nomeacao.csv e aprovar as siglas
#    pendentes na janela «Aprovar siglas pendentes…», que organiza de novo

# 4. repetir a nomeação sem rede, por exemplo depois de corrigir um vocabulário:
#    simular e aplicar (copia para 1_fontes/irct/ e escreve o catálogo,
#    o metadados_sharepoint.xlsx e os XLSX de variáveis MAXQDA)
crl-md name --workspace RNC_Dados_2026
crl-md name --workspace RNC_Dados_2026 --aplicar

# 5. converter para Markdown, família a família
crl-md convert --workspace RNC_Dados_2026 --familia convencao --models CAMINHO_DOS_MODELOS --offline
```

Depois da conversão, a conferência, a aprovação e a entrega fazem-se na janela (**Conferir / aprovar…** e **Entregar aprovados…**), como descreve o [guia de utilização](operacao/guia-utilizacao.md).

A nomeação não atribui nome a um documento cuja sigla dependa de heurística ou esteja por confirmar: o passo 3 mostra o que falta. Quem aceite o risco conscientemente, numa execução em lote já revista, usa `--aceitar-heuristicas` na recolha.

Os boletins processam-se por ordem crescente; o registo e o catálogo acumulam-se.

### 11.2 Estado verificado (BTE 31/2026, 14 documentos, esquema `adr0022`)

Registo histórico de 16/09/2026, feito com o `crl-app-cct` antes do esquema `crl2026`. As verificações atuais desta aplicação estão nos testes do repositório e no [issue #37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37).

| Verificação | Resultado |
|---|---|
| Linhas lidas do índice no dialeto técnico | 14 de 14 |
| Nomes canónicos gerados | 14 de 14 |
| Nomes com mais de 63 caracteres | nenhum; o mais longo tem 59 |
| Colisões de nome | nenhuma |
| Nomes aceites pelo `cct.localizador` | 14 de 14 |
| Relações de alteração processadas | 13 de 13 |
| Páginas extraídas do nome de origem | 14 de 14, contíguas de 26 a 179 |
| Retificações resolvidas sem catálogo acumulado | 4 de 4 |
| Âmbitos SPE detetados | 5, sendo 1 por regra e 4 por vocabulário |
| Siglas por recurso final | 4, a acrescentar à tabela antes de uso em produção |
| Sectores e matérias separados | 14 de 14, sem perda de itens |
| Siglas duplicadas no vocabulário após a regra | nenhuma, de 391 conflitos |
| Portarias, adesões e avisos | verificados contra índice de ensaio, não contra dados reais (tarefa 4) |

---

## Registo de alterações

**v5.2, 09/12/2026.** Revisão para a versão 0.4.0rc7 do `crl-pdf-markdown`:

1. O documento passa a dizer que aplicação descreve. As ferramentas e colunas que só existem no `crl-app-cct` (pré-codificação, QDPX, temas, construção do registo de siglas, colunas `processavel`, `acto_negociacao`, sectores e páginas) ficam assinaladas.
2. Ciclo de vida (3) e correspondência de pastas (3.1) segundo esta aplicação: conversão para Markdown, conferência e entrega, importação com as variáveis MAXQDA.
3. Âmbito (4.3): a conversão não filtra por âmbito; ordem de decisão atual; a lista do INE só acrescenta informação.
4. Siglas (4.5) com a janela de aprovação e o diário de decisões ([ADR-0027](adr/0027-siglas-fonte-unica-e-diario.md)); famílias (4.6) todas convertíveis, com variáveis MAXQDA; regra `CG` por implementar (4.7).
5. Catálogo (6), vocabulários (7), tarefas (9) e ferramentas (11) segundo esta aplicação; árvore (2) e colunas da biblioteca (2.2) acertadas com o que a aplicação escreve; caminhos curtos de auditoria (2.1).

**v5.1, 02/12/2026.** Decisões da coordenação de 02/12/2026:

1. A versão na chave única passa a ser a data de publicação no BTE, AAAAMMDD, em vez de um número de ordem: `027251-20260822C` em vez de `027251-V012C` (secção 4.7). Retificações e deliberações continuam a não ser versões. Nova coluna «Versão» no catálogo e no `metadados_sharepoint.xlsx` (2.2).
2. Comando `crl-md migrate-names` para renomear de uma vez os ficheiros nomeados no esquema `adr0022`, com simulação, tabela de correspondência e atualização dos metadados (secção 10).
3. Aprovada a letra V para a família dos avisos (4.6).

**v5.0, 30/11/2026.** Resposta ao limite de 260 caracteres do Windows nos caminhos sincronizados do SharePoint, aprovada pela coordenação a 30/11/2026:

1. Pastas planas: as convenções deixam de se dividir por âmbito (secção 2). Novas pastas `acordaos/`, `cessacoes_vigencia/` e `avisos/` na árvore, como a aplicação já cria.
2. Metadados em colunas da biblioteca SharePoint, atualizados por Power Automate a partir do `metadados_sharepoint.xlsx` que a aplicação escreve (secções 2.2 e 2.3).
3. Esquema de nomes `crl2026` (secção 4.1): boletim a seguir ao ano, âmbito e família com uma letra, obra com 6 dígitos ou `EP001-2026`, duas siglas sem `+N`, tipo de documento fora do nome.
4. Chave única em dois níveis, obra e versão, com texto completo ou parcial (4.7), e versão abrangida no nome de extensões, adesões, retificações e deliberações (4.8).
5. Retificações e deliberações não contam como versões, como tem sido prática.

**v4.0, 17/09/2026.** Documento renumerado, sem secções `bis` e `ter`. Registo de alterações condensado nesta secção, com a fundamentação de cada decisão remetida para os ADR. Corrigida a correspondência com as pastas da aplicação (ver 3.1): `1_fontes/bte_completo/` corresponde a `data/raw/bte/bte_<ano>/` e não a uma pasta `bte_completo` inexistente; `1_fontes/externas/` não tem pasta correspondente; e `2_processamento/texto/` e `precodificado/` não recebem ficheiros, porque o pipeline mantém o intermédio em memória. Corrigida a tabela de migração (ver 10). Secção «O que falta fazer» reduzida ao que efetivamente falta.

**v3.x, 16/09/2026.** Compatibilização com a AppCCT, integrada em [PR #43](https://github.com/calvicius-af/crl-app-cct/pull/43):

1. Convenção de nomes com sete campos, incluindo o número do boletim ([ADR-0016](https://github.com/calvicius-af/crl-app-cct/blob/main/docs/adr/0016-esquema-de-nomes-do-rnc.md)), limite de 63 caracteres e número sequencial da DGCP.
2. Código IRCT confirmado como estável entre revisões, com o método de verificação em 4.4. A v2.1 dava esta questão como bloqueante.
3. Retificações resolvidas a partir do título, sem necessidade de catálogo acumulado. A v2.1 dava esta questão como bloqueante.
4. Sectores e matérias separados por omissão, com o não reconhecido marcado para decisão humana. A v2.1 dava esta questão como bloqueante.
5. Siglas duplicadas resolvidas por regra determinística ([ADR-0017](adr/0017-regra-de-desambiguacao-de-siglas.md)).
6. Famílias documentais em pastas separadas, com apenas as convenções no pipeline ([ADR-0018](adr/0018-familias-documentais-em-pastas-separadas.md)).
7. Lista do INE importada como sinal de âmbito, nunca como decisão ([ADR-0019](adr/0019-lista-do-ine-como-sinal-de-ambito.md)).
8. Catálogo gerado pela aplicação, com testes, substituindo a ferramenta externa `catalogar_bte.py`.

**v2.1 e anteriores.** Convenção estabelecida em `README.Estrutura_RNC_2027.docx`: árvore por fase do trabalho, âmbito com três letras, código IRCT no nome, temas fora das pastas, pasta `9_arquivo/` explícita, máximo de quatro níveis.

---

## Documentos relacionados

| Documento | Conteúdo |
|---|---|
| [Organização e nomes neste fork](organizacao-rnc.md) | Resumo operacional destas regras |
| [Guia de utilização](operacao/guia-utilizacao.md) | Operação da aplicação |
| [ADR-0023](adr/0023-esquema-de-nomes-crl2026.md) | Esquema de nomes `crl2026` e o que fica nos metadados |
| [ADR-0024](adr/0024-variaveis-de-documento-maxqda.md) | Variáveis de documento para o MAXQDA |
| [ADR-0026](adr/0026-caminhos-de-auditoria-curtos.md) | Caminhos de auditoria curtos |
| [ADR-0027](adr/0027-siglas-fonte-unica-e-diario.md) | Siglas: fonte única, resolução por regra e diário |
| [ADR-0017](adr/0017-regra-de-desambiguacao-de-siglas.md) | Regra de desambiguação de siglas (`crl-app-cct`) |
| [ADR-0018](adr/0018-familias-documentais-em-pastas-separadas.md) | Famílias documentais em pastas separadas (`crl-app-cct`) |
| [ADR-0019](adr/0019-lista-do-ine-como-sinal-de-ambito.md) | Lista do INE como sinal de âmbito (`crl-app-cct`) |
| [ADR-0016](https://github.com/calvicius-af/crl-app-cct/blob/main/docs/adr/0016-esquema-de-nomes-do-rnc.md) | Esquema de nomes anterior, e o que se recusou (`crl-app-cct`) |
| [SPEC-0003](https://github.com/calvicius-af/crl-app-cct/blob/main/specs/0003-compatibilizacao-com-a-gestao-documental-do-rnc.md) | Compatibilização com a gestão documental do RNC (`crl-app-cct`) |
| [SPEC-0001 do `crl-app-cct`](https://github.com/calvicius-af/crl-app-cct/blob/main/specs/0001-recolha-e-nomeacao-do-bte.md) | Recolha e nomeação, antes dessa compatibilização |
| [Pastas do RNC no `crl-app-cct`](https://github.com/calvicius-af/crl-app-cct/tree/main/docs/rnc/pastas) | Um README por pasta principal da árvore |

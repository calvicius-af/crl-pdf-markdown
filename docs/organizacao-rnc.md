# Organização e nomes neste fork

Revisto para a versão 0.4.0rc7 (09/12/2026); comparações revistas para a 0.4.0rc12 (30/12/2026). Decisões em vigor:
[ADR-0023](adr/0023-esquema-de-nomes-crl2026.md) (nomes),
[ADR-0027](adr/0027-siglas-fonte-unica-e-diario.md) (siglas),
[ADR-0018](adr/0018-familias-documentais-em-pastas-separadas.md) (famílias) e
[ADR-0019](adr/0019-lista-do-ine-como-sinal-de-ambito.md) (âmbito).

Adotado em 13/10/2026 a partir do README RNC v4.0 fornecido em `docs`.
Código, ambiente Python e modelos são locais; os dados podem viver numa pasta
partilhada `RNC_Dados_AAAA`. AAAA é o ano dos dados, não o ano da publicação do relatório.

## Árvore operacional

```text
RNC_Dados_2026/
├── 0_gestao/
│   ├── catalogo/          registo_bte.jsonl, catalogo_irct_2026.csv, nomeacao.csv,
│   │                      metadados_sharepoint.xlsx, siglas_pendentes.csv
│   ├── vocabularios/      decisoes_siglas.csv (diário), siglas.csv gerado,
│   │                      tabelas MAXQDA e listas complementares
│   └── procedimentos/    guias da equipa; restantes pastas RNC conservadas
├── 1_fontes/
│   ├── indices_bte/       XLSX recebidos
│   ├── bte_completo/      boletins completos históricos
│   ├── externas/          registos de organizações e outras fontes
│   └── irct/
│       ├── convencoes/
│       ├── portarias_extensao/
│       ├── acordos_adesao/
│       ├── acordaos/
│       ├── cessacoes_vigencia/
│       └── avisos/
├── 2_processamento/
│   ├── recolha_original/  PDF com nome de origem, por ano e BTE
│   ├── maxqda/            XLSX de variáveis MAXQDA (criada ao gerá-los)
│   ├── texto/            Markdown por documento, com _auditoria separada
│   └── validacao/        relatórios metodológicos do lote
├── 3_analise/
│   ├── revisao_textual/   correções humanas, conservadas
│   ├── corpus_aprovado/  versões conferidas para importar
│   └── master/, mqex/, comparacoes/, logs_integracao/
├── 4_temas/
├── 5_redacao/
├── 6_relatorio/
├── 7_divulgacao/
└── 9_arquivo/
```

`init` cria as pastas em falta e copia vocabulários disponíveis sem substituir
ficheiros existentes. Não move dados legados nem altera as fontes de `docs`.
`collect --workspace` guarda downloads originais em `2_processamento/recolha_original`
e o registo em `0_gestao/catalogo`; `name --aplicar` copia os documentos com nome
canónico para `1_fontes/irct`, conferindo os hashes. Isto evita que as fontes
canónicas sejam escritas com nomes provisórios. As pastas de `1_fontes/irct`
são planas: desde 30/11/2026 deixaram de existir as subpastas `PRI/`, `SPE/` e
`APU/` dentro de `convencoes/`, e o âmbito passa a estar no nome e nos metadados.

As pastas `precodificado` e `qdpx` da árvore original não são criadas por este
fork, que entrega Markdown. As versões anteriores convertidas só para comparar ficam em
`2_processamento/comparacoes`, à parte das convenções do ano
([ADR-0038](adr/0038-comparar-versoes-na-aplicacao.md)). As outras fases do RNC são conservadas como destino
do trabalho da equipa, sem automatizar o MaxQDA ou a redação do relatório.

## Nome adotado

A decisão de 30/11/2026 adota o esquema `crl2026` como omissão em todos os
comandos e interfaces de nomeação. O nome tem no máximo 63 caracteres, o limite
do MAXQDA:

```text
{ANO}_{NBTE}_{ÂMBITO}_{FAMÍLIA}_{SEQ}_{OBRA}[_{VERSÃO ABRANGIDA}]_{SIGLA EMPREGADOR}-{SIGLA SINDICATO}
convenção:          2026_31_P_C_377_027251_ACRAL-CESP
alteração:          2026_18_P_C_206_027069_ANIET-SETACCOP
AE do SPE:          2026_01_S_C_018_044980_STCP-SMTP
ACEP:               2026_03_A_C_034_EP001-2026_JFVILANOVADEMILFONTES-STAL
portaria extensão:  2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB
acordo de adesão:   2026_02_S_D_033_016517_121-2025_IGCP-SBSTMS
```

1. ANO e NBTE: ano de publicação e número do BTE com 2 dígitos, sem `BTE`.
2. ÂMBITO: `P` privado, `S` setor público empresarial, `A` Administração Pública.
3. FAMÍLIA: `C` convenção, `E` extensão (PE, PCT, PRT), `D` acordo de adesão,
   `X` cessação de vigência, `J` acórdão, `V` aviso.
4. SEQ: número do documento no ano atribuído pela DGCP, com 3 dígitos.
5. OBRA: código DGERT com 6 dígitos (`27251` dá `027251`); na Administração
   Pública, `EP` + número do acordo com 3 dígitos + ano (`EP001-2026`), ou
   `CE057-2025` nos acordos coletivos de carreira especial, ou `CG001-2009` nos
   acordos coletivos de carreiras gerais (ADR-0023, issue #45).
6. VERSÃO ABRANGIDA: só nas famílias E e D e nas retificações e deliberações de
   comissão paritária; SEQ e ano da versão a que o ato se aplica (`193-2025`).
   Havendo várias, usa-se a mais recente e as restantes ficam nos metadados.
7. SIGLAS: primeira entidade empregadora e primeiro sindicato, ligadas por
   hífen. Deixa de existir o sufixo `+N`; as restantes entidades e o tipo de
   documento (CCT, ACT, AE, ALT...) passam aos metadados. Se o nome exceder 63
   caracteres, encurtam-se as siglas, nunca os campos numéricos.

Os cinco primeiros campos (`2026_31_P_C_377`) são a chave do ficheiro. A
aplicação escreve `0_gestao/catalogo/metadados_sharepoint.xlsx` (tabela «IRCT»,
uma linha por documento), que um fluxo Power Automate usa para atualizar as
colunas da biblioteca. As regras completas, incluindo a chave de obra e versão,
estão em [organização das pastas no SharePoint](README_Organizacao_pastas_sharepoint.md).

A versão de uma convenção identifica-se pela data de publicação no BTE
(decisão de 02/12/2026): `027251-20260822C`, ou seja obra, data AAAAMMDD e `C`
ou `P`. Retificações e deliberações não são versões. A aplicação escreve-a na
coluna `versao` do catálogo e na coluna «Versão» do `metadados_sharepoint.xlsx`.

Os ficheiros já nomeados em `adr0022` ou `v4` passam para `crl2026` uma única
vez com `crl-md migrate-names` (simulação) e `crl-md migrate-names --aplicar`.
O comando escreve `0_gestao/catalogo/correspondencia_nomes_crl2026.csv` antes
de mover qualquer PDF, esvazia as subpastas `PRI`, `SPE` e `APU` e atualiza o
registo, o catálogo, os metadados e as pastas de comparação.

O motor de nomes é único. Os esquemas anteriores continuam disponíveis por
`--esquema` (`crl2026`, `adr0022` ou `v4`), para compatibilidade. O esquema
`adr0022`, mais recente do PR #3 e omissão entre 13/10/2026 e 30/11/2026:

```text
convenção: ANO_BTE_NN_AMBITO_SEQ_TIPO_CODIRCT_SIGLA1-SIGLA2[+N]
2026_BTE_31_PRI_377_CCT_27251_ACRAL-CESP+3.pdf
portaria: ANO_BTE_NN_TIPO_SEQ_NNNN-AAAA_CODIRCT_SIGLA1-SIGLA2[+N]
2026_BTE_31_PE_401_0452-2025_27251_ACRAL-CESP.pdf
adesão: ANO_BTE_NN_AA_SEQ_CODIRCT_SIGLA1-SIGLA2[+N]
acórdão: ANO_BTE_NN_JUR_SEQ_CODIRCT_SIGLA1-SIGLA2[+N]
cessação: ANO_BTE_NN_CES-VIG_SEQ_CODIRCT_SIGLA1-SIGLA2[+N]
```

O esquema do README fornecido, `v4`:
`ANO_AMBITO_SEQ_TIPO_CODIRCT_BTE_NN_SIGLA1-SIGLA2-SIGLA3[+N]`.
Um nome já atribuído noutro esquema e o seu caminho são preservados. Uma
alteração apenas dos rótulos da cauda fica registada como proposta informativa,
sem renomear o PDF. Mudanças de esquema ou de campos estruturais continuam em
conflito para revisão.

Ano e BTE vêm do índice; SEQ vem obrigatoriamente de IDDocumento e tem de ter
o mesmo ano. Nunca se usa um ordinal interno como substituto. O código IRCT
é conservado sem retirar caracteres inválidos. Cada convenção exige uma única
identidade; nas outras famílias conserva-se o código associado explicitamente
em `CodigoGEPDGERT`, cruzando-o com referências exatas disponíveis. Códigos
contraditórios continuam pendentes. Um acordo de empregador público sem código
DGERT usa a referência publicada no título, sem inventar um código DGERT: no
`crl2026`, `EP` + número do acordo com 3 dígitos + ano (`EP001-2026`); no
`adr0022`, a referência tal como publicada (`ACEP12-2026`). O título explícito determina APU mesmo quando o tipo é ACT.
No esquema `adr0022`, as portarias usam número, ano e sufixo de série da
referência completa em `DocumentosEmVigor`: `457/2025/1` entra no nome como
`0457-2025-1`, e o quarto campo do nome usa a família PE/PCT. A data do DR e o
tipo original PE-ALT/PCT-ALT são conservados no catálogo.

As duas siglas representam a primeira entidade patronal e a primeira sindical;
no esquema `adr0022`, `+N` conta as restantes partes. Identificação incompleta
de um lado, partes retiradas dos dois lados explícitos do título, relações exatas e nomes
encurtados geram informação de proveniência, sem pedir confirmação. O limite
de 63 caracteres continua uma restrição do projeto; só os rótulos são encurtados.
Todas as partes e todas as relações continuam no catálogo.

Uma sigla documentada tem prioridade. Quando só existe uma proposta gerada pelo
programa, usa-se um rótulo documental derivado da denominação, assinalado como
tal; não se altera o vocabulário nem se promove a proposta a sigla oficial.
O IDDocumento conserva a identidade mesmo que organizações diferentes usem a
mesma sigla. Uma recusa humana explícita ou duas siglas contraditórias para a
mesma denominação continuam a bloquear a nomeação. As retificações herdam os
outorgantes da publicação referida pelo tipo e ID exatos, com indicação da origem.
PCT/PRT sem outorgantes convencionais usam um marcador do tipo na cauda.

Âmbito (no nome `crl2026`, `A` para APU, `S` para SPE e `P` para PRI): o regime
ACEP explícito no título determina APU; o vocabulário e formas
jurídicas empresariais explícitas determinam os restantes casos conhecidos.
PRI por omissão fica identificado no catálogo. A lista INE conserva um sinal
institucional informativo; não transforma por si só um AE em APU. Uma inferência
APU baseada apenas no nome do empregador continua pendente. A classificação
documental não equivale a aprovação do texto convertido.

Os recursos consolidados são incluídos no pacote. `init` copia-os da instalação
para `0_gestao/vocabularios`, independentemente da pasta de execução, e conserva
ficheiros existentes editados pela equipa. A simulação não altera o registo de
recolha nem degrada estados já atribuídos; o catálogo conserva observações da
equipa e regista separadamente o estado da nova proposta.

## Salvaguardas e pendências

- Propostas automáticas só entram como rótulos documentais identificados.
- Sem identidade publicada ou com códigos contraditórios ou PDF de hash
  divergente, fica `por_confirmar`.
- Não há renumeração interna nem substituição de outro PDF com o mesmo nome.
- PE, PCT, PRT, AA e acórdãos usam os metadados explícitos do índice. Relações
  exatas e metadados completos não exigem uma segunda confirmação humana.
  Avisos são documentos autónomos. Os avisos de alterações e deliberações
  públicas são classificados em APU; cessações têm família própria. Ver
  [critérios e contexto](../src/crl_markdown/vocabularios/tipologias_documentais.md).
- A referência de Portaria conserva o sufixo `/1` ou `/2`, sem truncagem.
- Recortes de boletins completos devem conservar PDF integral e páginas de origem;
  a automatização desse recorte não foi acrescentada nesta intervenção.
- `passed` significa ausência de alertas automáticos; só a revisão documentada
  promove um ficheiro para `3_analise/corpus_aprovado`.

Antes de promover uma corrida, copie a versão conferida e o relatório metodológico
com os hashes. Conserve a pasta da corrida: os relatórios históricos guardam hashes,
mas os links podem apontar para ficheiros posteriormente substituídos com `--overwrite`.

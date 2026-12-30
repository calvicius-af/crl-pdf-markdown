# Documentação do CRL — PDF para Markdown

Revisto para a versão 0.4.0rc12 (30/12/2026). As decisões ficam nos
[registos de decisão](adr/README.md), incluindo os ADR 0017, 0018, 0019 e 0022 trazidos do
`crl-app-cct` (issue #42). Cada guia indica a versão para a qual foi revisto; os registos
datados de `validacao`, `revisoes` e `desenvolvimento` são históricos (issue #46), com
exceção da [distribuição Windows](desenvolvimento/distribuicao-windows.md), que continua
em uso para cada candidato.

Este é o repositório de desenvolvimento do percurso índice → PDF → Markdown
validado para análise. `crl-app-cct` serve como contexto e origem de regras e
vocabulários; a pré-codificação não faz parte deste produto. Desde a 0.4.0rc12, a
comparação de versões de uma convenção e as marcas dessa comparação em QDPX fazem-se
aqui ([ADR-0038](adr/0038-comparar-versoes-na-aplicacao.md)).

As [correções de 16/10 e casos MAXQDA](validacao/correcoes-maxqda-2026-10-16.md)
registam a implementação e a validação posterior ao diagnóstico inicial.
A [hierarquia Markdown](operacao/hierarquia-markdown.md) define os níveis das
divisões, cláusulas e anexos.
O [seguimento de 27/10](desenvolvimento/reauditoria-seletiva-2026-10-27.md)
acrescenta seleção de reauditoria por família, regra e estado, com simulação
e proveniência verificadas num documento real. A
[investigação dos montantes](desenvolvimento/montantes-2026-10-27.md) corrige dois
defeitos do auditor e regista a reauditoria das 18 convenções selecionadas.

| Preciso de…                                                      | Documento                                                                                                      |
| ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Saber o que falta desenvolver e quando fica concluído            | [Especificação de fecho](../specs/0001-fecho-documental.md)                                                    |
| Organizar os dados e perceber o esquema de nomes adotado         | [Organização neste fork](organizacao-rnc.md)                                                                   |
| Consultar o documento de organização fornecido                   | [README RNC](README_Organizacao_pastas_sharepoint.md)                                                          |
| Instalar e atualizar na estação Windows                          | [Instalar e abrir no Windows](operacao/instalacao-windows.md)                                                  |
| Instalar num Mac com processador Apple                           | [Instalar e abrir no macOS](operacao/instalacao-macos.md)                                                      |
| Gerar e importar as variáveis de documento no MAXQDA             | [Tipologia e exemplos](maxqda/tipologia-e-exemplos.md) e [ADR-0024](adr/0024-variaveis-de-documento-maxqda.md) |
| Saber porque foi tomada uma decisão                              | [Registos de decisão](adr/README.md)                                                                           |
| Instalar sem internet e resolver falhas                          | [Instalação offline](operacao/instalacao-offline.md)                                                           |
| Operar a aplicação sem depender do autor                         | [Guia de utilização e ajuda](operacao/guia-utilizacao.md)                                                      |
| Comparar uma convenção com a versão completa anterior            | [Comparações](operacao/comparacoes.md)                                                                         |
| Perceber e atualizar as siglas                                   | [Vocabulários](../vocabularios/README.md)                                                                      |
| Consultar os resultados reais já medidos                         | [Validação](../VALIDACAO.md)                                                                                   |
| Saber o estado atual e a ordem das melhorias                     | [SPEC-0001](../specs/0001-fecho-documental.md) e issues abertos                                                |
| Consultar os bloqueios do lote de 16/10 (histórico)              | [Diagnóstico e issues de 16/10](validacao/diagnostico-lote-2026-10-16.md)                                      |
| Consultar a organização automática dos 411 documentos            | [Validação de 16/10/2026](validacao/organizacao-2026-10-16.md)                                                 |
| Distinguir avisos públicos, alterações, deliberações e cessações | [Contexto e vocabulário de tipologias](../src/crl_markdown/vocabularios/tipologias_documentais.md)             |
| Preparar o relatório metodológico                                | [Modelo de conformidade](validacao/modelo-conformidade.md)                                                     |
| Consultar a consolidação de 13/10/2026 (histórico)               | [Verificação de fecho](validacao/fecho-2026-10-13.md)                                                          |
| Consultar a primeira integração de 13/10/2026                    | [Registo da intervenção](validacao/integracao-2026-10-13.md)                                                   |

Para a linha 0.4, consulte o [instalador Windows completo](operacao/instalacao-windows.md)
e a [construção e aceitação da distribuição](desenvolvimento/distribuicao-windows.md).

A [revisão de preparação da primeira release de 10/11](revisoes/preparacao-primeira-release-2026-11-10.md)
avalia funcionalidades, riscos operacionais, desinstalação, atualização e manual,
com prioridades e critérios de aceitação propostos.

A [intervenção de preservação das revisões de 10/11](desenvolvimento/revisao-persistente-2026-11-10.md)
regista o diagnóstico, a implementação de revisão entre máquinas e os limites
da validação, incluindo a redução medida de falsos positivos.

A [recuperação do lote Windows recebido em 10/11](validacao/recuperacao-windows-2026-11-10.md)
confirma a conservação dos 324 documentos, a reconstrução do inventário e a
verificação dos originais por hash, distinguindo recuperação de aprovação humana.

A [revisão e consolidação de 27/10](revisoes/revisao-consolidacao-2026-10-27.md)
regista o achado de integridade corrigido, a relação entre PRs e as referências
históricas preservadas.

## Fontes fornecidas e como foram utilizadas

- `README_Organizacao_pastas_sharepoint.md`: árvore por fase, fontes imutáveis,
  catálogo, nomes `crl2026`, metadados SharePoint e vocabulários (versão 5.1).
- `data-export_2026-08-28-12_22_25 (1).xlsx`: organizações sindicais e patronais,
  negociação coletiva, greves, estatutos e eleições. As duas primeiras folhas
  alimentam as siglas; o restante descreve contexto histórico, não confirma por
  si só uma abreviatura nem a vigência de uma convenção.
- `Convenc_2025_Temas(LISTAS).csv`: listas independentes por coluna, sobretudo
  abreviaturas da equipa. Não foi tratada como tabela de relações entre cada
  empregador e o sindicato que aparece na mesma linha. Continha também sequências
  literais `\r\n`, tratadas apenas na leitura, sem alterar o original.
- `BTE31_2026_CRL.xlsx` e `BTE_2026_01_10_CRL_b.xlsx`: metadados de recolha,
  identidade documental e variantes de outorgantes.
- `copilot/`: contexto de um destino adicional de consulta. As instruções para
  agentes aí guardadas são documentos de referência, não instruções para executar
  operações nesta integração. A publicação em SharePoint/Copilot continua separada.

Os documentos fornecidos foram conservados. Referências antigas a pastas/ADR do
AppCCT no README RNC original são históricas; use `organizacao-rnc.md` para operar
este fork. O ensaio de QDPX de 02/10 é contexto e não valida importação direta de MD.

# Registos de decisão (ADR)

Revisto para a versão 0.4.0rc14 (31/12/2026).

As decisões de desenho e de domínio deste repositório ficam registadas aqui, com o
contexto necessário para as perceber mais tarde. A numeração própria começa em 0023 para
não colidir com os ADR 0001 a 0022 do `crl-app-cct`. Os ADR 0017, 0018, 0019 e 0022 do
`crl-app-cct` justificam regras ainda usadas e foram trazidos a 09/12/2026 (issue #42),
com uma nota de estado no início; os restantes ficam no
[repositório de origem](https://github.com/calvicius-af/crl-app-cct/tree/main/docs/adr).

| ADR                                                       | Decisão                                                  | Estado                           |
| --------------------------------------------------------- | -------------------------------------------------------- | -------------------------------- |
| [0017](0017-regra-de-desambiguacao-de-siglas.md)          | Siglas duplicadas resolvem-se por regra (`crl-app-cct`)  | Em vigor, completado pelo 0027   |
| [0018](0018-familias-documentais-em-pastas-separadas.md)  | Famílias documentais em pastas separadas (`crl-app-cct`) | Em vigor em parte (ver 0023)     |
| [0019](0019-lista-do-ine-como-sinal-de-ambito.md)         | Lista do INE como sinal de âmbito (`crl-app-cct`)        | Em vigor                         |
| [0022](0022-esquema-de-nomes-comum-as-tres-familias.md)   | Esquema de nomes comum às três famílias (`crl-app-cct`)  | Substituído pelo 0023            |
| [0023](0023-esquema-de-nomes-crl2026.md)                  | Esquema de nomes `crl2026` e o que fica nos metadados    | Aceite 03/12/2026; ACCG 09/12    |
| [0024](0024-variaveis-de-documento-maxqda.md)             | Variáveis de documento para o MAXQDA                     | Aceite 03/12/2026                |
| [0025](0025-rodar-paginas-tabelas-deitadas.md)            | Rodar páginas antes de reextrair tabelas deitadas        | Aceite 04/12/2026                |
| [0026](0026-caminhos-de-auditoria-curtos.md)              | Caminhos de auditoria curtos (SharePoint e MAX_PATH)     | Aceite 07/12/2026                |
| [0027](0027-siglas-fonte-unica-e-diario.md)               | Siglas com fonte única, resolução por regra e diário     | Aceite 26/11, 27/11 e 02/12/2026 |
| [0028](0028-comparacao-com-a-versao-completa-anterior.md) | Comparação com a versão completa anterior                | Aceite 27/11/2026, alterado pelo 0038 |
| [0029](0029-auditoria-sem-custo-quadratico.md)           | Auditoria sem custo quadrático e PDF interpretado uma vez | Proposto 09/12/2026              |
| [0030](0030-preambulo-so-quando-o-pdf-o-tem.md)          | Título «Preâmbulo» só quando o PDF o tem                 | Aceite 10/12/2026, por implementar |
| [0031](0031-reextrair-documento-com-correcao-ativa.md)    | Reextrair páginas de um documento já corrigido           | Aceite 10/12/2026; na rc8        |
| [0032](0032-pre-visualizacao-do-markdown-por-omissao.md)  | Pré-visualização do Markdown por omissão na conferência  | Aceite 10/12/2026; na rc8        |
| [0033](0033-perfil-documental-pelos-nomes-crl2026.md)     | Perfil documental pelos nomes `crl2026`, título como recurso | Proposto 10/12/2026          |
| [0034](0034-aplicacao-macos.md)                          | Aplicação macOS autónoma, alternativa à estação Windows  | Proposto 29/12/2026              |
| [0035](0035-ficheiro-preso-nao-interrompe-o-lote.md)     | Um ficheiro preso não interrompe o lote                  | Aceite 29/12/2026                |
| [0036](0036-conferencia-no-mac-e-conteudo-por-ler.md)    | Conferência no Mac e conteúdo por ler                    | Proposto 30/12/2026              |
| [0037](0037-reler-tabelas-e-fracoes-no-pdf.md)           | Reler tabelas e frações no PDF                           | Proposto 30/12/2026              |
| [0038](0038-comparar-versoes-na-aplicacao.md)             | Comparar versões de uma convenção na aplicação           | Proposto 30/12/2026; pontos 1 a 4 aceites |
| [0039](0039-uma-so-aplicacao-no-mac.md)                 | Uma só aplicação no Mac, atualizada por dentro           | Orientação aceite 30/12/2026; forma proposta |
| [0040](0040-respostas-por-alerta-e-nome-da-versao-anterior.md) | Uma resposta por alerta e nome próprio da versão anterior | Aceite 31/12/2026; forma dos pontos 1 a 3 proposta |

A SPEC-0004 do `crl-app-cct`, que acompanha o ADR-0022, está em
[specs](../../specs/0004-esquema-de-nomes-comum-as-tres-familias.md).

Cada ADR indica a data, o estado e os documentos que o aplicam. Uma decisão nova que
altere outra acrescenta um ADR e marca o anterior como substituído, sem o apagar.

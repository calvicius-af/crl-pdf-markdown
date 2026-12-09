# SPEC-0001 — Fechar o percurso documental PDF → Markdown

- Estado: em desenvolvimento; implementação integrada em main, aceitação pendente.
- Data: 13/10/2026; atualizada a 03/12/2026 e a 09/12/2026. Revista para a versão 0.4.0rc7.
- Decisões: [registos de decisão](../docs/adr/README.md) (ADR-0023 e seguintes). Trazidos do
  `crl-app-cct` (issue #42): [ADR-0017](../docs/adr/0017-regra-de-desambiguacao-de-siglas.md),
  [ADR-0018](../docs/adr/0018-familias-documentais-em-pastas-separadas.md),
  [ADR-0019](../docs/adr/0019-lista-do-ine-como-sinal-de-ambito.md),
  [ADR-0022](../docs/adr/0022-esquema-de-nomes-comum-as-tres-familias.md) e
  [SPEC-0004](0004-esquema-de-nomes-comum-as-tres-familias.md).
- Repositório responsável: `crl-pdf-markdown`.
- Origem: nota ditada e seis orientações adicionais de António Fula.
- Contexto: fork do `crl-app-cct`, que fornece regras e vocabulários.

Atualização de 16/10: o [diagnóstico do lote e roteiro de issues](../docs/validacao/diagnostico-lote-2026-10-16.md)
concretiza as lacunas de auditoria por tipologia, correção e nova auditoria.
O [inventário do repositório](../docs/desenvolvimento/repositorio-2026-10-16.md)
identifica a linha de consolidação. O estado desta especificação continua parcial.

Atualização de 03/12/2026 (versão 0.4.0rc6):

1. A consolidação (PR #4 e #18) entrou em main a 26/11/2026. Os issues #5 a #17
   foram fechados; os critérios de aceitação que faltam estão no
   [#37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37).
2. Desde então foram integrados: siglas resolvidas por regra, com pelo menos 90%
   automáticas no índice de teste `docs/BTE_2026_01_10_CRL_b.xlsx`, e bloqueio das pendentes antes da conversão (PR #21, #24); comparação
   com a versão completa anterior (PR #25); caminhos longos e revisão simplificada
   (PR #26, #29); esquema de nomes `crl2026`, pastas planas e metadados SharePoint
   (PR #30, #31, #33); versão pela data de publicação e `migrate-names` (PR #34);
   janela «Aprovar siglas pendentes…» e diário de decisões `decisoes_siglas.csv`
   sobre a semente do pacote (PR #35, #36).
3. Trabalho a implementar e propostas por aprovar têm issue próprio. A implementar:
   regra do ACCG (#45, implementada a 09/12/2026) e revisão da documentação (#46). Propostas por aprovar: fases
   seguintes da comparação (#39) e dos vocabulários (#40), versão portátil (#41) e
   sinalização de convenções diferentes das mesmas entidades (#44).

Atualização de 09/12/2026 (versão 0.4.0rc7):

1. Integrados: rotação de páginas com tabelas deitadas (PR #56, ADR-0025), caminhos de
   auditoria curtos (PR #59, ADR-0026) e XLSX de variáveis de documento para o MAXQDA
   nas cinco tipologias (spec #47, PR #55 e #60, ADR-0024).
2. ADR do `crl-app-cct` trazidos (#42); decisões de siglas e de comparação passadas a
   ADR (0027 e 0028).
3. Falta, para o MAXQDA, a tabela CAE preenchida pela equipa e o piloto de importação
   (#37).

Seguimento: [implementação e casos MAXQDA](../docs/validacao/correcoes-maxqda-2026-10-16.md),
incluindo perfis, correções versionadas, reauditoria, OCR dirigido e política
explícita de hierarquia. Os ensaios complexos MAXQDA e de estação continuam pendentes.

## Objetivo e fronteira do produto

Preparar um corpus de documentos publicados no BTE, a partir dos índices recebidos,
com nomes estáveis, texto Markdown legível e estrutura jurídica preservada,
evidência de fidelidade ao PDF e método documentado para análise qualitativa no MaxQDA.
O PDF publicado é a fonte de referência; o Markdown é uma representação derivada.

```text
Índice → recolha → nomeação/cópia → Docling → normalização → Markdown
       → controlos → revisão humana → corpus aprovado → MaxQDA
```

Preparação, revisão, importação e conformidade são etapas distintas. Não executar
pré-codificação, diacronia, LLM ou QDPX como requisito da preparação documental.
Copilot/SharePoint é um destino adicional futuro, sujeito às verificações próprias.

## Orientações incorporadas

| Origem       | Orientação                                                         | Concretização                                                                         |
| ------------ | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------- |
| Nota inicial | Retirar PDF a partir do ficheiro da DGCP                           | Recolha reconciliada por entrada, URL, ID e hash                                      |
| Nota inicial | Renomear e guardar noutra pasta                                    | Árvore RNC, nomes `crl2026` (desde 30/11), cópias verificadas e catálogo              |
| Nota inicial | Extrair e arrumar em Markdown                                      | Docling, regras jurídicas, cache e normalização conservadora                          |
| Nota inicial | Preservar capítulos, secções, cláusulas/artigos, números e alíneas | Inventário estrutural, marcadores originais e testes de regressão                     |
| Nota inicial | Enter antes de cláusulas; boa legibilidade                         | Pelo menos uma linha em branco antes de cada cláusula/artigo                          |
| Nota inicial | Máxima fidelidade e tabelas legíveis                               | Conteúdo, caracteres, ordem e células, com conferência dos casos de risco             |
| Nota inicial | Relatório de conformidade e ficha metodológica                     | Método por lote, controlos, revisões, limites e decisão                               |
| Orientação 1 | Estrutura segundo o README fornecido                               | init e organização por fase; adaptar saídas QDPX a Markdown                           |
| Orientação 2 | Adotar cedo a nomeação final                                       | name em simulação/aplicação; não gerar mais nomes provisórios canónicos               |
| Orientação 3 | siglas.csv consolidado                                             | Listas oficiais/equipa e complemento AppCCT, proveniência e ambiguidades              |
| Orientação 4 | Instalação offline suave e recuperável sem o autor                 | Pacote completo, lançador, integridade, isolamento local e instruções de reparação    |
| Orientação 5 | Docling predominante apesar da lentidão                            | Docling ACCURATE; cache auditada para reaplicar regras; sem troca silenciosa de motor |
| Orientação 6 | Falhas autocontidas e acessíveis                                   | Explicação + ação + documento/etapa + detalhe técnico arquivado                       |

## Estado real do fork

O fork já tinha Markdown estruturado, regras herdadas, JSON Docling persistente,
cache com hashes, auditoria do Markdown final, verificação de montantes e relatórios
por corrida. A especificação anterior, escrita no AppCCT, subestimava estas capacidades.
Esta versão substitui-a e concentra-se nas lacunas efetivas.

Nesta integração foram acrescentados árvore RNC, comandos init/name/doctor,
catálogo de nomeação, siglas consolidadas, relatórios de recolha, recuperação de
falhas de operação e ferramentas de pacote/instalação offline. Não se declara
concluída a validação de estação, a importação MaxQDA ou a revisão do corpus.

## Requisitos obrigatórios e aceitação

### RF-01 — Recolha e unidade documental

Cada entrada selecionada do índice tem desfecho: adquirida, existente, falhada,
excluída ou pendente, com motivo. Guardar índice/folha/linha, URL, ID, tamanho e
SHA-256. Uma resposta HTML não pode ser aceite como PDF. A rede requer autorização.
Preservar duplicados de catálogo que representem relações distintas; não apagar
silenciosamente entradas porque partilham conteúdo.

Um boletim completo não é uma convenção individual. Quando se recorta, guardar
referência ao boletim, páginas verificadas e hash próprio do recorte.

Aceitação: contagens reconciliadas com o índice; repetição sem duplicação ou
substituição de PDF diferente; erros por documento não impedem os restantes.
Recorte histórico automático continua por integrar no fork.

### RF-02 — Nomes estáveis e organização

Seguir [organização RNC](../docs/organizacao-rnc.md), baseada no documento fornecido.
Conservar nome de origem e atribuir nome canónico à entrada; extensões derivadas
herdam o mesmo nome base. Fonte canónica não é corrigida nem renomeada no meio
da análise. Siglas incertas, campos em falta e conflitos ficam explicitamente pendentes.

Aceitação: hash antes/depois igual; catálogo permite regressar ao PDF e ao índice;
nome já atribuído não muda automaticamente; revisões humanas não são sobrescritas.
Em 16/10, as 411 entradas do lote foram organizadas, incluindo PE/PCT, AA, JUR,
alterações/deliberações ACEP/ACCE e cessações. Metadados explícitos do índice e
relações exatas alimentam a nomeação; conflitos ficam pendentes. Organização
validada não equivale a qualidade de conversão aprovada.

Desde 30/11/2026 a nomeação por omissão é o esquema `crl2026`
(`2026_31_P_C_377_027251_ACRAL-CESP`), com pastas planas por família e metadados
para o SharePoint em `0_gestao/catalogo/metadados_sharepoint.xlsx`. A chave da
versão é a obra mais a data de publicação e `C` ou `P` (`027251-20260822C`); quando a
mesma obra tem duas versões publicadas no mesmo dia, leva também o SEQ
(`044980-20260108-018P`). A regra completa está em `nomeacao.desambiguar_versoes`. Nomes antigos
(`adr0022`) passam a `crl2026` com `crl-md migrate-names`, uma pasta anual de cada vez.

### RF-03 — Vocabulário de siglas

Conservar denominação, variantes históricas, código, lado, sigla, origem, estado
e fonte. Preservar desambiguações já fixadas quando sustentadas pelo registo.
As listas de empregadores/sindicatos são independentes, não pares por linha.
Correspondências aproximadas não confirmam identidade. Propostas não são
promovidas a siglas oficiais. Por decisão de automatização, rótulos derivados
podem identificar ficheiros com proveniência explícita, sem alterar esse estado
no vocabulário. Colisões e recusas humanas continuam pendentes.
Uma decisão humana tem responsável,
data e fonte; nova consolidação não pode apagar essas decisões.

Aceitação: CSV legível por Excel/aplicação, proveniência verificável e construção
repetível; teste de unicidade entre linhagens nas linhas documentadas. Regenerar
para ficheiro de proposta e comparar antes de alterar o CSV ativo.

Desde a 0.4.0rc6, a `lista_siglas_global` do pacote é a semente e as decisões da
equipa ficam só no diário `0_gestao/vocabularios/decisoes_siglas.csv`. A lista
efetiva e o `siglas.csv` são derivados e regerados quando a semente ou o diário
mudam. No índice de teste `docs/BTE_2026_01_10_CRL_b.xlsx`, as regras automáticas
resolvem pelo menos 90% das entidades (lista, equivalência, sigla literal ou regra); as restantes
são aprovadas na janela «Aprovar siglas pendentes…» antes da conversão.

### RF-04 — Docling e persistência

Docling é o motor principal, com reconstrução de tabelas ACCURATE e serviços
remotos/plugins externos desligados. Guardar exportação nativa, itens/geometria
JSON, Markdown final, relatórios, versões/opções e hashes. A cache auditada serve
para reaplicar regras, sem se passar por uma nova extração.

Aceitação: cada documento permite distinguir extração, normalização e renderização;
cache só reutilizada se PDF e extração conferirem; motor/versão registados.
PDFium e pdfplumber são auditores e referências auxiliares, não uma substituição
silenciosa do motor por razões de desempenho. Uma referência alternativa não
independente tem de ser assinalada.

### RF-05 — Fidelidade e estrutura jurídica

Arrumar significa reparar extração/apresentação, não reescrever o original.
Preservar palavras, pontuação, acentos, símbolos, valores, datas, remissões,
preâmbulos, assinaturas, notas de depósito, anexos e regulamentos. Manter títulos,
ordinais romanos/por extenso, rótulos sem número, `[Revogado.]` e irregularidades
autênticas. Não inferir números ou completar texto em falta.

Hierarquia efetiva: capítulo → secção → cláusula/artigo → número → alínea,
incluindo hierarquias locais dos anexos. Uma linha em branco precede cada
cláusula/artigo, exceto no início. Números/alíneas são parágrafos distinguíveis;
marcadores `1-`, `1.`, `a)` etc. conservam o designador original, sem bullets nem
renumeração pelo Markdown. UTF-8 sem BOM e quebras LF.

Aceitação: conteúdo e rótulos coincidem com a referência conferida; normalização
estável e regras justificadas; duvidoso fica para revisão. A introdução de
espaços/títulos não pode invalidar offsets: os nós atuais do fork referem-se ao
texto estruturado, não ao Markdown com marcação.

O relatório conserva normalizações de itens por página/nó e diferença entre
Markdown bruto/final, além dos nós e do texto de referência dos offsets.
O ciclo de correção manual com nova auditoria e histórico está implementado em
rascunhos separados e publicações imutáveis. A decisão e a entrega usam hashes da
revisão ativa. Editar diretamente o resultado, fora desse ciclo, invalida a
aprovação e a retoma. A aceitação documental alargada continua pendente.

### RF-06 — Tabelas

Preservar linhas, colunas, cabeçalhos, valores, categorias, unidades, períodos e
notas; conferir rotação, continuação multipágina, grelhas sem traços, células
fundidas/aninhadas e tabelas em imagem. Contagem de palavras não demonstra relações.
Onde Markdown não conseguir representar a estrutura, conservar grelha estruturada
e apresentação explícita validada; uma imagem auxilia a conferência, mas não
substitui texto pesquisável/codificável exigido.

Aceitação: células e relações relevantes coincidem com o PDF. Sobreposições,
montantes alterados e conteúdo em imagem sem transcrição ficam bloqueados até
resolução. OCR local só é aprovado depois de conferir sinais, dígitos e decimais.

### RF-07 — Controlo de qualidade e revisão

Medir conteúdo, caracteres críticos, estrutura, ordem, legibilidade e tabelas.
Os limiares herdados (cobertura ≥99,5%, excesso ≤0,5%, ordem ≥97%) são triagem,
não certificado de igualdade. Tokens não representam toda a pontuação/símbolos.
Referência indisponível ou falível tem de ser registada.

Manter os estados automáticos existentes `passed`, `review`, `blocked`. Acrescentar
decisão humana distinta — pendente/aprovado/rejeitado — com responsável, data,
hash e âmbito verificado. Não confundir com faixas temáticas do AppCCT.

Aceitação: zero defeitos críticos conhecidos por resolver no corpus aprovado;
documentos pendentes disponíveis para diagnóstico, mas separados do corpus
aprovado. Os comandos review/deliver e os botões da interface implementam decisões
por hash e entrega de documentos com revisão integral. Uma amostra não aprova
automaticamente o restante lote.

Plano inicial de revisão: todos os casos com OCR, imagens, erros, auditoria
indisponível ou divergência; no primeiro lote de aceitação, todas as tabelas,
rótulos e marcadores e leitura integral de cada classe difícil; amostra aleatória
reprodutível dos restantes. Registar população, tamanho, seleção e semente.
Se um defeito crítico surgir, suspender a classe afetada, corrigir e alargar a revisão.
Não alegar uma garantia estatística enquanto amostra/tolerância não forem definidas.

### RF-08 — Instalação offline e recuperação

Pacote completo por sistema/arquitetura/Python: aplicação, wheels transitivos,
versões fixadas, modelos, vocabulários, guias e manifesto. Instalar localmente
por utilizador, mesmo a partir de uma partilha; sem compilação, privilégios admin
ou pedidos de rede. Verificar integridade, conservar instalação anterior e usar
o Python correto no lançador. OCR deve ter todos os modelos locais se for utilizado.

Aceitação: pessoa com baixas competências digitais instala e abre seguindo o
guia; erro dá instrução específica e relatório para apoio; teste real Windows
3.13, unidade mapeada/UNC, pacote só de leitura, caminhos com espaços e rede desligada.
Ferramentas foram preparadas; estes gates de estação continuam pendentes.

### RF-09 — Falhas documentadas e acessíveis

Em instalação, recolha, nomeação, extração, cache, controlo e exportação: registar
operação, documento/linha/página quando conhecidos, data, erro, versões/opções,
estado dos resultados e recuperação. Conservar traceback para apoio sem exigir
que a analista o interprete. Nenhum resultado antigo deve parecer sucesso atual.

Formato de mensagem: «O que aconteceu», «O que fazer agora», «Se continuar» e
localização do relatório. Linguagem concreta; próximos passos executáveis sem o autor.
Mensagens desconhecidas não recebem uma causa inventada: a proposta de recuperação
é uma tentativa e a evidência técnica continua disponível.

Aceitação: provocar falhas de ficheiro, permissão, modelos, dependência, timeout,
PDF inválido e escrita do relatório; verificar instruções e arquivo. Os caminhos
já cobertos foram implementados, mas falhas anteriores ao Python e impossibilidade
de escrita em todas as localizações têm limites explícitos nos guias.

### RF-10 — MaxQDA e conformidade metodológica

Demonstrar importação direta de Markdown na versão usada pela equipa, incluindo
títulos, separação de cláusulas, marcadores, tabelas, pesquisa e seleção/codificação.
Se MD não cumprir, documentar uma representação derivada como decisão própria;
não reintroduzir automaticamente QDPX. O ensaio QDPX de 02/10 não comprova a
importação direta e continua não aprovado.

Relatório por lote: fontes/seleção, passos, ambiente/modelos, hashes, regras,
controlos/fórmulas/limiares, revisão/amostra, alterações, totais reconciliados,
importação testada, limitações e decisão. Usar o [modelo](../docs/validacao/modelo-conformidade.md).
O relatório documenta conformidade metodológica, não certificação jurídica.

Aceitação: tudo é sustentado por artefactos/decisões reais; verificações em falta
permanecem em falta; conclusão declara a extensão da fidelidade demonstrada.
A entrega gera conformidade.json/Markdown com hashes, resultados e revisões reais.
Fontes/seleção do índice e ensaio MAXQDA do lote precisam ainda de integrar o
relatório completo; não são inferidos de uma aprovação textual.

## Ordem para concluir

Estado em 09/12/2026. Do passo 1 da ordem original, a nomeação `crl2026` e a migração
estão implementadas; a validação nos índices reais continua por fazer. O passo 4
(alterações rastreáveis e decisão humana) está implementado. Os restantes dependem de
ensaios fora do CI.

1. Concluir o teste em Windows (revisão e aprovação) com a rc7 (#37).
2. Validar nomes e metadados nos índices reais e fechar os casos de PE/AA, variantes
   de siglas e âmbito; casos não previstos nos issues #44 e #45.
3. Prova de importação no MaxQDA com amostras representativas (#37).
4. Gerar o XLSX de variáveis de documento: implementado a 09/12/2026 (spec #47,
   ADR-0024); falta preencher a tabela CAE e validar no piloto (#37).
5. Resolver os bloqueios Docling remanescentes do corpus, com regras gerais e testes.
6. Validar pacote offline na estação e ensaiar recuperação por alguém que não seja o autor;
   avaliar a versão portátil (#41).
7. Gerar relatório metodológico a partir dos dados efetivos e realizar o ensaio integral.

## Questões a fechar

- MAXQDA 27.0.0: importação direta e codificação simples demonstradas; falta
  concluir o perfil e a conferência de estruturas jurídicas/tabelas complexas.
- Campos/identidade da convenção de base para PE/AA e representação de portarias
  com referências como `457/2025/1`. Em parte respondido pelo esquema `crl2026`
  (E e D levam a versão abrangida no nome).
- Variável de âmbito regional (ADR-0024), preenchida mais tarde.
- Quem confirma siglas/âmbito e quem aprova cada lote; amostra e tolerância de revisão.
- Âmbito documental efetivo, incluindo APU, anexos digitalizados e boletins históricos.
- Confirmação da proveniência/organismo do índice: a nota refere DGCP, os ficheiros
  e código histórico também usam DGERT. Conservar a evidência sem harmonização inventada.

## Definição de conclusão

- [ ] Índice e desfechos reconciliados; originais e recortes rastreáveis.
- [ ] Nomes finais confirmados, incluindo famílias previstas para o corpus.
- [ ] Siglas e âmbito pendentes tratados, sem junções aproximadas.
- [ ] Markdown fiel, estruturado e legível, com tabelas conferidas.
- [ ] Corpus de regressão aprovado e nenhum defeito crítico conhecido no corpus entregue.
- [ ] Alterações e revisão humana documentadas e preservadas entre execuções.
- [ ] Instalação e recuperação offline demonstradas na estação, sem intervenção do autor.
- [ ] Falhas localizadas e explicadas com próximos passos claros.
- [ ] Importação e codificação demonstradas no MaxQDA da equipa.
- [ ] Relatório metodológico por lote, com evidência, limitações e decisão de utilização.

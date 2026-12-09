# ADR-0027: Siglas com fonte única, resolução por regra e diário de decisões

1. Estado: aceite; implementado (PR #21, #22, #24, #35 e #36).
2. Datas das decisões: 26/11/2026, 27/11/2026 e 02/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc7.
4. Registado a 09/12/2026 (issue #46). Até aqui, estas decisões só estavam no
   [README dos vocabulários](../../vocabularios/README.md) e no [README](../../README.md).
5. Completa o [ADR-0017](0017-regra-de-desambiguacao-de-siglas.md), que continua em vigor.

## Contexto

As siglas entram no nome `crl2026` de cada ficheiro ([ADR-0023](0023-esquema-de-nomes-crl2026.md)).
Até 26/11/2026 havia várias listas de siglas (DGERT, INE, listas do CRL de 2025), editadas
em sítios diferentes, e a nomeação pedia confirmação humana para muitas entidades. Um
documento com sigla por confirmar não é nomeado nem convertido. Com intervenção manual
frequente, o lote de 2026 ficava parado à espera de decisões que, em grande parte, uma
regra estável resolve.

Na estação, a equipa não deve editar ficheiros derivados: uma actualização da aplicação
tem de trazer a lista nova sem apagar as decisões já tomadas.

## Decisão

1. **Fonte única** (26/11/2026). `src/crl_markdown/vocabularios/lista_siglas_global.csv`
   é a fonte única das siglas. O `siglas.csv` (raiz e pacote) é gerado a partir dela por
   `scripts/gerar_siglas_da_lista_global.py` e não se edita à mão; um teste garante que
   coincide com o que a lista gera.
2. **Conflitos na lista** (27/11/2026):
   1. o mesmo nome com várias siglas: fica a da entidade activa, as extintas saem; se
      todas estão extintas, saem todas; uma entidade `Desativada` não entra;
   2. freguesias com nomes semelhantes levam o distrito na sigla, ou o concelho quando o
      distrito coincide (`JF-LOUSA-BRAGANCA`, `JF-TRAVASSOS-FAFE`);
   3. a sigla tem até 25 caracteres depois de normalizada (antes, 20).
3. **Resolução por regra** (27/11/2026). Cada entidade de um nome tem uma origem:
   `lista`, `equivalencia`, `literal`, `regra`, `por_confirmar` ou `derivada`. As quatro
   primeiras não pedem intervenção. Uma entidade fora da lista recebe por regra um rótulo
   derivado do nome (`AguasNorte`), aceite sem revisão para ser estável.
4. **Meta de automatização** (27/11/2026). As regras resolvem pelo menos 90% das
   entidades do índice de teste. A intervenção humana que falta fica sinalizada antes da
   conversão para Markdown, em `siglas_pendentes.csv`, e bloqueia só esses documentos.
5. **Semente e diário** (02/12/2026). A lista do pacote é a semente. A equipa só escreve
   no diário `0_gestao/vocabularios/decisoes_siglas.csv`, pela janela
   «Aprovar siglas pendentes…». A `lista_siglas_efectiva.csv`, o `siglas.csv` e o
   `siglas.manifest.json` da pasta de trabalho são derivados da semente mais o diário e
   regerados quando algum hash muda; a versão anterior fica em
   `0_gestao/vocabularios/anteriores/`.
6. **Decisões que deixam de se aplicar** não se perdem em silêncio: ficam em
   `diario.nao_reaplicadas` no manifesto, a aplicação avisa ao abrir a pasta e o script
   `acrescentar_siglas.py` termina com código 2.

## Consequências

1. No índice completo de 2026, a medição de 27/11/2026 deu 252 de 285 entidades com
   sigla da lista (88,4%); as restantes receberam rótulo por regra, sem bloqueio. O teste
   `tests/test_siglas_por_regra.py` exige pelo menos 90% resolvidas por regra no índice
   de teste do repositório (`docs/BTE_2026_01_10_CRL_b.xlsx`).
2. Um rótulo derivado por regra identifica o ficheiro, mas não passa a sigla oficial; as
   entidades novas ficam em `siglas_novas.csv` para integrar na lista.
3. As decisões da estação chegam ao repositório com
   `scripts/acrescentar_siglas.py --diario`.
4. Continua por decidir se o âmbito (PRI, SPE, APU) passa a ser lido da mesma lista
   (issue #40). Hoje vem de `empregadores_ambito.csv` e
   `entidades_administracao_publica.csv`.

## Onde se aplica

1. `src/crl_markdown/nomeacao.py` (origens das entidades, rótulos por regra).
2. `src/crl_markdown/siglas_lista.py` e `src/crl_markdown/siglas_decisoes.py` (semente,
   diário e derivados).
3. `src/crl_markdown/siglas_app.py` (janela «Aprovar siglas pendentes…»).
4. `scripts/gerar_siglas_da_lista_global.py` e `scripts/acrescentar_siglas.py`.
5. [README dos vocabulários](../../vocabularios/README.md).

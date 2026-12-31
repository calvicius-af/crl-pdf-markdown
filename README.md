# CRL — PDF para Markdown

Revisto para a versão 0.4.0rc14 (31/12/2026). As decisões estão nos
[registos de decisão](docs/adr/README.md).

Para utilizar no Windows, o procedimento da linha 0.4 é um **instalador único
offline**, com Python, bibliotecas e modelos incluídos. Consulte
[instalar e abrir no Windows](docs/operacao/instalacao-windows.md).
Num Mac com processador Apple, consulte
[instalar e abrir no macOS](docs/operacao/instalacao-macos.md).
A versão **0.4.0rc14** pede uma resposta por alerta, separa o que foi corrigido à mão dos falsos
alarmes e dá nome próprio às versões anteriores das comparações
([ADR-0040](docs/adr/0040-respostas-por-alerta-e-nome-da-versao-anterior.md)). A versão
**0.4.0rc13** instala-se no Mac como uma só aplicação, atualizada por dentro com um
ZIP pequeno ([instalar no macOS](docs/operacao/instalacao-macos.md)). Desde a
0.4.0rc12, compara as revisões globais e os textos «/ texto consolidado» com a versão
completa anterior, na janela ou por comandos, e gera as marcas das cláusulas alteradas para o MAXQDA
([ADR-0038](docs/adr/0038-comparar-versoes-na-aplicacao.md)).
A versão **0.4.0rc11** lê pelos traços do PDF as tabelas que o Docling baralha (deitadas,
com células que ocupam várias linhas ou com o algarismo dos milhares noutra célula) e
escreve as frações com «/» ([ADR-0037](docs/adr/0037-reler-tabelas-e-fracoes-no-pdf.md)).
No Windows, espera também pelas pastas presas ao criar uma entrega
([ADR-0035](docs/adr/0035-ficheiro-preso-nao-interrompe-o-lote.md)).
A versão **0.4.0rc10** corrige o que se viu ao conferir 411 documentos no Mac: recupera
fórmulas e títulos que o Docling deixava de fora, conserva as leituras de OCR anteriores,
mostra as tabelas numa grelha e explica como aprovar um documento com alertas
([ADR-0036](docs/adr/0036-conferencia-no-mac-e-conteudo-por-ler.md)). Num lote já
convertido, use **Reauditar lote**; não é preciso converter de novo.
A versão **0.4.0rc9** não interrompe o lote por causa de um ficheiro preso, lista os
documentos por converter e reconhece a pasta de trabalho a partir de uma subpasta
([ADR-0035](docs/adr/0035-ficheiro-preso-nao-interrompe-o-lote.md)). Converta para uma
pasta de saída nova: a impressão digital da conversão muda.
A versão **0.4.0rc8** torna a auditoria depois do Docling mais rápida, com o
mesmo resultado ([ADR-0029](docs/adr/0029-auditoria-sem-custo-quadratico.md)); muda a
impressão digital da conversão, por isso converta para uma pasta de saída nova.
Traz também as correções pedidas no teste da rc7 (spec #66): o perfil documental pelos
nomes `crl2026` ([ADR-0033](docs/adr/0033-perfil-documental-pelos-nomes-crl2026.md)),
os anúncios de cláusulas alteradas, e, na conferência, o filtro **Decisão**, o primeiro
aviso selecionado, os passos para desbloquear, a vista formatada do Markdown
([ADR-0032](docs/adr/0032-pre-visualizacao-do-markdown-por-omissao.md)), a pesquisa, o
salto para página, o progresso de **Guardar e verificar** e a reextração de páginas num
documento já corrigido ([ADR-0031](docs/adr/0031-reextrair-documento-com-correcao-ativa.md)).
Ver o [guia de utilização](docs/operacao/guia-utilizacao.md).
A versão **0.4.0rc7** junta à 0.4.0rc6 (janela **Aprovar siglas pendentes…**) a
rotação de páginas com tabelas deitadas ([ADR-0025](docs/adr/0025-rodar-paginas-tabelas-deitadas.md)),
os caminhos de auditoria curtos para o SharePoint
([ADR-0026](docs/adr/0026-caminhos-de-auditoria-curtos.md)) e os XLSX de variáveis
de documento para o MAXQDA ([ADR-0024](docs/adr/0024-variaveis-de-documento-maxqda.md)).
Aplica-se a uma instalação 0.4.0rc3 ou posterior com um pacote de atualização,
sem reinstalar. Os caminhos curtos mudam a impressão digital da conversão: converta
para uma pasta de saída nova.
A entrega oficial depende da construção e do
[ensaio de aceitação numa estação CRL](docs/desenvolvimento/distribuicao-windows.md),
acompanhado no [issue #37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37).
Os comandos abaixo destinam-se ao desenvolvimento e à preparação técnica.

Variante de [crl-app-cct](https://github.com/calvicius-af/crl-app-cct), com o
histórico Git preservado, dedicada à importação direta de documentos no MAXQDA.

```text
PDF → Docling → regras de estrutura e leitura do AppCCT → Markdown
                                                       → completude e diagnóstico
```

A versão 0.2 recuperou o núcleo de extração, legibilidade e auditoria do projeto
original. A aplicação não executa pré-codificação nem comparação temática. O único QDPX que gera é
o das cláusulas alteradas entre duas versões de uma convenção.
O formato documental de trabalho é Markdown; os dados de auditoria ficam à parte.

## Organização RNC e fecho do desenvolvimento

O desenvolvimento deste percurso pertence a este fork; o AppCCT é contexto e fonte
de regras/vocabulários. A [especificação de fecho](specs/0001-fecho-documental.md)
reúne a nota sobre fidelidade documental e as seis orientações adicionais.
O [índice de documentação](docs/README.md) identifica guias, fontes e pendências.
A especificação tem o estado atual e a ordem para concluir; os
[issues abertos](https://github.com/calvicius-af/crl-pdf-markdown/issues) registam o
trabalho decidido e a aceitação pendente. O
[diagnóstico de 16/10](docs/validacao/diagnostico-lote-2026-10-16.md) e o
[inventário Git](docs/desenvolvimento/repositorio-2026-10-16.md) são registos históricos.

A árvore segue as fases do README RNC fornecido. Desde 30/11/2026, a nomeação
por omissão é o esquema `crl2026`: `2026_31_P_C_377_027251_ACRAL-CESP`. Os
esquemas anteriores (`adr0022`, de 13/10/2026, e `v4`) continuam disponíveis por
`--esquema`. Nomes já atribuídos são conservados.
Ver [árvore e nomes](docs/organizacao-rnc.md) e
[organização das pastas no SharePoint](docs/README_Organizacao_pastas_sharepoint.md).

```powershell
.venv\Scripts\python.exe -m crl_markdown init C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown collect --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown name --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown name --workspace C:\Dados\RNC_Dados_2026 --aplicar
.venv\Scripts\python.exe -m crl_markdown convert --workspace C:\Dados\RNC_Dados_2026 --models C:\modelos-docling --offline
```

Após criar a árvore, copie os índices para `1_fontes/indices_bte`. A recolha acima
simula; autorize descargas com `--confirmar-rede` apenas quando pretende ligar ao BTE.
Campos essenciais em falta, colisões e recusas humanas ficam pendentes no catálogo.
O [siglas.csv](siglas.csv) consolidado tem fontes e estados. Rótulos derivados para
identificação dos ficheiros têm proveniência e não se tornam siglas oficiais;
ver [organização e regras](docs/organizacao-rnc.md) e o
[guia de utilização](docs/operacao/guia-utilizacao.md).

Na interface, **Criar / usar pasta RNC…** prepara a árvore e preenche entrada/saída.
**Recolher PDFs**, **Organizar PDFs (sem rede)**, **Conferir / aprovar…** e
**Entregar aprovados…** cobrem preparação, conferência e entrega.
As decisões são vinculadas aos hashes; a entrega inclui relatório metodológico.
A janela de conferência inclui ocorrências, correções versionadas, nova auditoria
e OCR dirigido. A CLI permite reauditar uma seleção por família, regra e estado,
com simulação prévia (`reaudit --dry-run`); ver o
[percurso de seleção](docs/operacao/guia-utilizacao.md#reauditar-uma-seleção-pela-linha-de-comandos). A aprovação exige uma versão sem erros por resolver e uma decisão
humana atual. Ver o [percurso de correção](docs/operacao/guia-utilizacao.md#corrigir-reauditar-e-decidir-na-gui)
e a [hierarquia Markdown](docs/operacao/hierarquia-markdown.md).
O caminho antigo `data/`/`results/` continua disponível para compatibilidade;
`--workspace` é o caminho recomendado para novos lotes.

As revisões globais e as alterações «/ texto consolidado» são comparadas com a versão
completa anterior, cláusula a
cláusula e alínea a alínea, em **Comparar versões…**. A versão anterior passa pela mesma
extração e pode ser conferida. Cada comparação produz uma tabela, um documento de leitura
e um relatório técnico; as cláusulas alteradas podem ser marcadas no MAXQDA. Os comandos
equivalentes são `prepare-comparisons`, `convert-comparisons`, `compare` e
`mark-comparisons`. Ver [comparações](docs/operacao/comparacoes.md) e o
[ADR-0038](docs/adr/0038-comparar-versoes-na-aplicacao.md).

O [pacote técnico offline](docs/operacao/instalacao-offline.md) continua disponível
para o apoio preparar a distribuição. A instalação numa estação Windows e a importação
direta no MaxQDA continuam gates de aceitação por realizar. Docling mantém-se
como único motor principal de conversão, com cache auditada e auditores auxiliares.

## Instalar para desenvolvimento

Candidato em preparação: **0.4.0rc14**. A preparação e os gates de entrega
estão em [distribuição Windows](docs/desenvolvimento/distribuicao-windows.md).
Os pacotes 0.3.1rc2 e o [guia técnico anterior](docs/operacao/testar-pacote-offline.md)
exigiam Python pré-instalado e não satisfazem o critério da instalação autónoma.

Python 3.11 a 3.13; as estações do CRL usam Windows com Python 3.13. Instalar o
Python de python.org com a opção «tcl/tk and IDLE», necessária à interface
gráfica. No macOS, só há pacotes do PyTorch para Apple Silicon com macOS 14 ou
superior; usar Python arm64.

O ficheiro `requirements/runtime.txt` fixa as versões testadas do Docling, do
PyTorch e das restantes dependências diretas. Usá-lo sempre como `-c`: sem ele,
cada instalação nova recebe a versão mais recente do Docling, que ninguém testou.
Criar o `.venv` num disco local, não numa unidade de rede.

No Windows (PowerShell, a partir da pasta do projeto):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -e . -c requirements\runtime.txt
.venv\Scripts\python.exe -m crl_markdown convert documento.pdf --out results
.venv\Scripts\python.exe -m crl_markdown convert data\pdfs --out results
.venv\Scripts\python.exe -m crl_markdown.app
```

No macOS e no Linux:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -e . -c requirements/runtime.txt
.venv/bin/python -m crl_markdown convert documento.pdf --out results
.venv/bin/python -m crl_markdown convert data/pdfs --out results
.venv/bin/python -m crl_markdown.app
```

Não é preciso ativar o `.venv`: chamar o Python dele diretamente garante que se
usa o interpretador onde as dependências foram instaladas. A conversão é
processada localmente, com serviços remotos e plugins externos desativados. O
OCR está desligado por omissão; usar `--ocr` para digitalizações.

A pesquisa de PDFs inclui subpastas, preservadas na saída. Saídas existentes
requerem `--overwrite`. Uma falha não interrompe os restantes documentos.

## Modelos Docling sem rede

O Docling precisa de modelos (layout, tabelas e, com `--ocr`, o RapidOCR). Sem
`--models`, descarrega-os do Hugging Face na primeira conversão, o que falha
numa rede que bloqueie esse acesso. Nas estações, preparar os modelos uma vez
numa máquina com rede e copiar a pasta inteira:

```powershell
.venv\Scripts\python.exe -m crl_markdown models download --dest C:\caminho\modelos-docling
.venv\Scripts\python.exe -m crl_markdown models verify --folder L:\partilha\modelos-docling
.venv\Scripts\python.exe -m crl_markdown convert data\pdfs --out results --models L:\partilha\modelos-docling --offline --timeout 900
```

```bash
.venv/bin/python -m crl_markdown models download --dest /caminho/modelos-docling
.venv/bin/python -m crl_markdown models verify --folder /caminho/modelos-docling
.venv/bin/python -m crl_markdown convert data/pdfs --out results --models /caminho/modelos-docling --offline --timeout 900
```

O `download` escreve `manifesto_modelos.json`, com o tamanho e o SHA-256 de cada
ficheiro e a versão do Docling. O `verify` confirma a cópia contra o manifesto, e
a conversão repete essa verificação antes de começar: um ficheiro em falta,
alterado ou a mais interrompe a corrida com uma mensagem, em vez de falhar em
cada documento. Descarregar com a mesma versão do Docling que as estações usam
(`requirements/runtime.txt`). `models inventory --folder` reescreve o manifesto
de uma pasta preparada de outra forma.

No macOS, os ficheiros `.DS_Store` criados pelo Finder são ignorados, incluindo
quando constam de manifestos antigos. Não fazem parte dos modelos e podem mudar
ao abrir a pasta. Os restantes ficheiros continuam sujeitos à verificação de
integridade; não reescrever o manifesto para ocultar alterações nos modelos.

O OCR usa sempre o RapidOCR com o modelo de português. Não se usa a escolha
automática do Docling, que depende do que está instalado e não do que está na
pasta, e que em modo offline podia ir buscar modelos à rede. Por isso, `--ocr`
com `--offline` exige `--models` com os modelos do OCR, e a conversão recusa-se
a começar sem eles.

## Recolha dos documentos do site do BTE

A recolha foi adaptada de `cct/recolha.py` do projeto original, commit
`9faa8fef3c73d4a853e0c2f6592ce69ac42b7709`. Parte dos índices Excel da DGERT,
com os cabeçalhos de 2025 ou 2026, e descarrega os PDFs individuais das ligações
indicadas. Copiar os índices para `data/raw/indices/` antes de executar:

```powershell
.venv\Scripts\python.exe -m crl_markdown collect --indices data\raw\indices
.venv\Scripts\python.exe -m crl_markdown collect --indices data\raw\indices --confirmar-rede
.venv\Scripts\python.exe -m crl_markdown convert data\raw\bte\bte_2026\convencoes --out results\bte
```

```bash
.venv/bin/python -m crl_markdown collect --indices data/raw/indices
.venv/bin/python -m crl_markdown collect --indices data/raw/indices --confirmar-rede
.venv/bin/python -m crl_markdown convert data/raw/bte/bte_2026/convencoes --out results/bte
```

O primeiro comando simula e escreve o catálogo, sem pedidos de rede. O segundo
ativa as descargas; também pode usar-se a variável `CRL_RECOLHA_REDE=1`
(no PowerShell, `$env:CRL_RECOLHA_REDE = "1"`). A rede fica limitada
a HTTPS nos três anfitriões oficiais reconhecidos pelo projeto original. URLs e
redirecionamentos externos são recusados. Na cloud, permitir esses anfitriões nas
configurações de rede; a conversão requer também modelos locais ou acesso ao
Hugging Face.

Os PDFs mantêm o nome de origem em `data/interim/recolha/ANO/NUMERO/`. O catálogo
`data/registo/registo_bte.jsonl` conserva tipo, título, outorgantes, código IRCT,
URL, estado e SHA-256. Uma segunda corrida não volta a pedir os ficheiros cujo
hash local coincide. Conservar os índices e o catálogo com os PDFs. A escrita é
atómica; falhas e linhas inválidas ficam reportadas e fazem o comando terminar
com código 1. Um PDF local sem hash registado não é substituído por conteúdo
diferente. Ano, número BTE e nome do PDF são obrigatórios, fornecidos no índice
ou derivados da ligação. Índices vazios ou não reconhecidos também falham.

Usar `--destino` e `--registo` para outras pastas; `--familias` seleciona
`convencao,extensao,adesao,acordao,aviso`; `--limite 5` limita documentos pedidos e
`--pausa 1` controla o intervalo entre documentos. Tipos desconhecidos são
registados e reportados, mas não descarregados. Os caminhos por omissão são
relativos à pasta de trabalho. Executar da raiz deste repositório.

Este mecanismo não descobre novos boletins nem descarrega os índices sozinho:
segue o comportamento do original, baseado em índices fornecidos pela equipa.
Também não recorta documentos de boletins históricos completos. A conversão e
auditoria mantêm os comandos existentes.

### Nomes do RNC

No fim de cada recolha, com ou sem rede, os PDFs recolhidos são copiados para
`data/raw/bte/bte_ANO/` com o nome do esquema do RNC (`crl2026` por omissão;
`adr0022` e `v4` por `--esquema`). O Markdown herda o nome do PDF. As pastas por
família são planas: as convenções deixaram de ter subpastas `PRI`, `SPE` e `APU`.

| Família              | Pasta                | Exemplo                                                 |
| -------------------- | -------------------- | ------------------------------------------------------- |
| Convenção            | `convencoes`         | `2026_31_P_C_377_027251_ACRAL-CESP`                     |
| Portaria de extensão | `portarias_extensao` | `2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB`       |
| Acordo de adesão     | `acordos_adesao`     | `2026_02_S_D_033_016517_121-2025_IGCP-SBSTMS`           |
| Acordo (APU)         | `convencoes`         | `2026_03_A_C_034_EP001-2026_JFVILANOVADEMILFONTES-STAL` |

O nome tem até 63 caracteres (limite do MAXQDA) e os campos
`{ANO}_{NBTE}_{ÂMBITO}_{FAMÍLIA}_{SEQ}_{OBRA}[_{VERSÃO ABRANGIDA}]_{SIGLA EMPREGADOR}-{SIGLA SINDICATO}`:

1. ano e número do BTE com 2 dígitos, sem o prefixo `BTE`;
2. âmbito numa letra: `P` privado, `S` setor público empresarial, `A` Administração Pública;
3. família numa letra: `C` convenção, `E` extensão (PE, PCT, PRT), `D` acordo de
   adesão, `X` cessação de vigência, `J` acórdão, `V` aviso;
4. SEQ, o número do documento no ano atribuído pela DGCP, com 3 dígitos;
5. obra: o código DGERT com 6 dígitos (`027251`), ou, na Administração Pública,
   `EP` + número do acordo e ano (`EP001-2026`), `CE` nos acordos coletivos de
   carreira especial (`CE057-2025`) e `CG` nos acordos coletivos de carreiras
   gerais (`CG001-2009`, issue #45);
6. versão abrangida, só nas extensões, adesões, retificações e deliberações de
   comissão paritária: SEQ e ano da versão a que o ato se aplica (`193-2025`);
7. as siglas da primeira entidade empregadora e do primeiro sindicato. As
   restantes partes e o tipo de documento (CCT, ACT, AE...) ficam nos metadados;
   deixou de existir o sufixo `+N`.

Os cinco primeiros campos (`2026_31_P_C_377`) são a chave do ficheiro, que liga
cada documento à linha de `0_gestao/catalogo/metadados_sharepoint.xlsx`.

Cada versão de uma convenção tem também uma chave, que não entra no nome: obra,
data de publicação no BTE (AAAAMMDD) e `C` ou `P` (texto completo ou parcial),
por exemplo `027251-20260822C`. Quando a mesma obra tem duas versões no mesmo
dia, acrescenta-se o SEQ (`044980-20260108-018P`). Fica na coluna «Versão» do
catálogo e do `metadados_sharepoint.xlsx`.

Os PDFs já nomeados num esquema anterior conservam o nome até à renomeação
única para `crl2026`, feita com `crl-md migrate-names --workspace PASTA`
(simulação) e `--aplicar`. O comando guarda a tabela de correspondência em
`0_gestao/catalogo/correspondencia_nomes_crl2026.csv` e atualiza o registo, o
catálogo e os metadados.

A nomeação escreve também os XLSX de variáveis de documento para o MAXQDA, um por
tipologia (convenções, adesões, portarias, avisos, decisões judiciais), em
`2_processamento/maxqda/`, com o nome `crl2026` de cada ficheiro e as folhas `Revisao`
e `Proveniencia`. Para os regenerar sem renomear: `crl-md maxqda-variables --workspace
PASTA`, ou o botão **Gerar variáveis MAXQDA (sem rede)** da janela. As tabelas da
equipa (`maxqda_subtipos.csv`, `maxqda_marcacoes_ipt.csv`, `maxqda_cae_setores.csv`)
ficam em `0_gestao/vocabularios/`. Regras no ADR-0024 e na spec #47. A tabela CAE
do pacote só tem o cabeçalho: é preenchida pela equipa (issue #37).

Um nome atribuído não muda. Por isso, um documento com dados incertos fica
`por_confirmar` e não é copiado: siglas adivinhadas, âmbito proposto por regra
ou pela lista do INE, outorgantes lidos do título, ou o código da convenção de
base lido da cadeia de alterações do índice. Sem código de base, ou sem número e
ano da portaria, nunca há nome. O `siglas.csv` da pasta de trabalho tem
prioridade sobre o do pacote, mas é gerado pela aplicação e não se edita à mão
(ver abaixo).

As siglas vêm da `src/crl_markdown/vocabularios/lista_siglas_global.csv`, a fonte
única e a única cópia da lista no repositório, através do `siglas.csv` gerado a
partir dela ([ADR-0027](docs/adr/0027-siglas-fonte-unica-e-diario.md)). Cada
entidade que entra num nome tem uma de seis origens (decisão de 2026-11-27):

1. `lista`: o nome está na lista;
2. `equivalencia`: o nome está na lista com outra grafia (forma jurídica no fim,
   texto entre parênteses, palavras de ligação, «União das freguesias de A e B»
   em vez de «Freguesia de A e B»), e essa grafia aponta para uma só sigla.
   Se apontar para mais de uma, ou para um nome pendente da lista (como
   «Freguesia de Mosteiro»), fica `por_confirmar`;
3. `literal`: a sigla está escrita no nome («SITESE - Sindicato...»);
4. `regra`: entidade fora da lista, com um rótulo derivado do nome
   («Águas do Norte» dá `AguasNorte`). É aceite sem revisão, para ser estável;
5. `por_confirmar`: a entidade está na lista com pendentes ou é ambígua;
6. `derivada`: sigla adivinhada sem regra aceite (só com um `siglas.csv` antigo).

As quatro primeiras não pedem intervenção. O resumo de cada recolha mostra a
percentagem de entidades resolvidas assim; um teste garante pelo menos 90% no
índice de 2026 do repositório.

Cada recolha escreve dois ficheiros ao lado do registo (`data/registo/`):

1. `siglas_novas.csv`: entidades fora da lista que receberam sigla por regra
   (origens `literal` e `regra`), já com as colunas da lista global e os
   documentos onde aparecem. Não bloqueiam nada;
2. `siglas_pendentes.csv` (`nome;sigla;decisao;id_entidade;documentos;atencao`): siglas
   que bloqueiam documentos, os mais frequentes primeiro. Estes documentos ficam
   `por_confirmar`: não são copiados para a árvore RNC e, por isso, não são
   convertidos para Markdown. A coluna `atencao` assinala a mesma sigla
   sugerida para entidades diferentes.

Na aplicação, use **Aprovar siglas pendentes…**, no separador «Preparar e
conferir». A janela lista as entidades do `siglas_pendentes.csv` da pasta de
trabalho (`0_gestao/catalogo/`), com a sigla sugerida, os documentos bloqueados
e o aviso de sigla repetida. Confirma-se ou corrige-se a sigla de cada uma, e
«Aplicar decisões e organizar» regista cada decisão, com o responsável, no
diário `0_gestao/vocabularios/decisoes_siglas.csv` e a organização dos PDFs corre
de novo. O diário é a única coisa que a equipa escreve. A lista que vem com a
aplicação é a semente; a `lista_siglas_efectiva.csv`, o `siglas.csv` e o
`siglas.manifest.json` da pasta são gerados de semente mais diário e não se
editam. O manifesto guarda o hash das duas fontes: quando uma actualização traz
semente nova, ou o diário muda, ou alguém edita o `siglas.csv`, a aplicação
regera-os ao abrir a pasta e volta a aplicar o diário, sem perder decisões. A
versão anterior fica sempre em `0_gestao/vocabularios/anteriores/<data e hora>/`.
Para passar as decisões da estação para o repositório:
`python scripts/acrescentar_siglas.py --diario decisoes_siglas.csv --siglas siglas.csv --siglas src/crl_markdown/vocabularios/siglas.csv`.

Fora da aplicação, corrigir a `sigla` se for preciso e escrever `aprovar` em
`decisao`. Depois:

```text
python scripts/acrescentar_siglas.py --novas data/registo/siglas_novas.csv --decisoes data/registo/siglas_pendentes.csv --siglas 0_gestao/vocabularios/siglas.csv
```

O script acrescenta as entidades novas à lista (com `id_entidade` `NOM-NNNN`),
aplica as decisões aprovadas e regera o `siglas.csv` indicado. Cada decisão
aplica-se à entidade do `id_entidade` ou, sem ele, à do nome com a mesma grafia
exata (Mosteiro e Mosteirô são entidades diferentes), ou à que tem esse nome
como rótulo CRL. Se a sigla aprovada já é de outra entidade, o nome entra como
rótulo dessa entidade e o registo genérico fica desativado, para a sigla nunca
ficar em duas entidades. Um nome fora da lista cuja sigla aprovada já é de uma
só entidade entra também como rótulo dela. Repetir a recolha
nomeia os documentos desbloqueados. Um nome já atribuído não muda.
`--aceitar-heuristicas` nomeia também os documentos pendentes, depois de rever
o resumo. `--nomes` muda a pasta de destino e `--sem-nomear` desliga este passo.

## Utilização com Microsoft Copilot

Ver [a análise de viabilidade](docs/copilot/viabilidade.md), as
[instruções para o agente](docs/copilot/instrucoes-agente.txt) e o
[protótipo de skill](docs/copilot/skill-bte/SKILL.md). O caminho proposto é recolher,
converter e conferir fora do Copilot, depois disponibilizar o corpus aprovado
como conhecimento do agente, preferencialmente em SharePoint. Skills do Agent
Builder existem em preview Frontier; a disponibilidade no II precisa de ser
confirmada. Os scripts dessas skills não têm rede nem instalação de pacotes.

## Regras recuperadas do projeto original

As regras estão em `src/crl_markdown/legacy/`, portadas do commit `53fd77c`.
São usadas efetivamente pelo conversor Markdown, não apenas guardadas como arquivo.

- Ordem de leitura por página, coluna e posição, corrigindo blocos deslocados.
- Limpeza de mobiliário do BTE e reparação de translineação.
- União de referência e título: `Cláusula 1.ª - Área e âmbito`.
- Reconhecimento de capítulos, secções, artigos, anexos, ordinais por extenso,
  cláusulas prévias e texto consolidado, com salvaguardas contra remissões falsas.
- Proteção de títulos longos, linhas de tabela e datas de outorga.
- Preservação dos marcadores legais: `1-`, `2-`, `a)`, `g)`, incluindo marcadores
  em campo separado e números colados ao texto. Não acrescenta balas sobre eles.
- Identificação do preâmbulo e separação das assinaturas, incluindo blocos a meio
  do documento. Os rótulos acrescentados são excluídos da medição de completude.

As divisões de palavras como `ex - ceção` ou `tabe- la` são reparadas antes da
renderização, apenas quando a palavra unida existe na referência independente do
PDF. Os hífenes de palavras compostas e os marcadores legais são preservados.
Sem referência legível, estas reparações não são aplicadas.

Os cabeçalhos, datas da edição e rodapés reconhecidos do BTE são retirados da
referência antes da medição; as citações do boletim no corpo mantêm-se. Resíduos
que permaneçam no Markdown continuam a ser sinalizados. Um pequeno objeto
gráfico centrado nos primeiros 7,5% da altura da página é tratado como logótipo
apenas quando a página tem identificação textual do BTE e a área é inferior a
0,5% da página. Figuras no corpo ou sem esse contexto continuam a gerar avisos.

A exportação nativa `DoclingDocument.export_to_markdown()` fica guardada para
comparação. O documento final é construído a partir dos itens estruturados do
Docling, aplicando as regras acima. Números como `7.` são escapados em Markdown
para que o importador mostre o número original sem o renumerar.

As tabelas usam `table_cells` diretamente: grelhas retangulares, células unidas
emitidas uma só vez e continuações vazias. A versão `.grid` do Docling pode apagar
células quando existem spans sobrepostos. A nova via preserva todos os textos
nesses casos e marca `TABLE_OVERLAP` como erro, pois a posição continua duvidosa.
Grelhas que o Docling confundiu com título e números de uma cláusula são
recuperadas como texto, segundo uma regra estreita testada no caso APSolutions.

## Completude e qualidade

Cada conversão mede o conteúdo visível do **Markdown final** contra uma leitura
independente do PDF com PDFium, reutilizando os controlos do AppCCT:

- Cobertura e excesso de palavras, incluindo as contagens de palavras repetidas.
- Ordem de leitura, trechos em falta e páginas afetadas, palavras invertidas,
  resíduos de cabeçalhos/rodapés e sinais de tabelas colapsadas.
- Comparação de montantes com vírgulas e separadores de milhares, auditada também
  pela geometria das palavras do pdfplumber para não confundir nível e salário.
- Auditoria cruzada de tabelas, anexos remuneratórios, cláusulas sem corpo e
  posição da nota de depósito, com exceções comprovadas para retificações.

A completude herdada considera cobertura de pelo menos 99,5%, excesso até 0,5%
e ordem de pelo menos 97% como requisitos para `OK`; cobertura abaixo de 97%
produz `FALHA`. A perda ou alteração de montantes e a sobreposição de células
produzem erros mesmo quando a cobertura global é elevada.

PDFium pode não ler corretamente certas páginas rodadas; nesses casos, o controlo
herdado usa pdfplumber e identifica as páginas no relatório. A medição dessas
páginas deixa de ser independente. Se não existir camada textual de referência,
a completude do OCR fica por comprovar e é sinalizada como erro.

`quality_status` tem três valores: `passed`, `review` e `blocked`. Os dois últimos
pedem revisão; `blocked` identifica erros que impedem considerar a extração
validada. O Markdown continua disponível como rascunho para conferência, e o
comando termina com código 1 quando existem erros. `--strict` também faz os avisos devolverem código 2.
Informações sobre retificações legítimas não contam como falhas.

## Relatório consolidado por corrida

Todas as execuções, pela linha de comandos ou pela interface gráfica, produzem
um relatório resumido do lote em `_auditoria/diagnostico.md`. A interface inclui o botão
**Abrir relatório do lote**; a linha de comandos mostra o caminho no fim.

- Índice de todos os PDFs, incluindo subpastas, com estado, cobertura, ordem de
  leitura, número de tabelas e contagem de erros e avisos.
- Resumo das regras acionadas e número de documentos afetados.
- Ações de revisão por documento, agrupando ocorrências repetidas da mesma regra.
  A versão completa, com cada linha e mensagem, fica em `_auditoria/detalhes.md`.
- Na versão completa: evidências de completude, palavras e montantes em falta ou excedentes,
  trechos e contextos, perdas por página, referências alternativas, resíduos
  e palavras invertidas, mesmo quando o veredicto global é `OK`.
- Falhas de conversão e documentos não processados numa execução interrompida,
  sem apresentar um Markdown antigo como resultado da tentativa atual.
- Hashes, versões, opções e indicação de reutilização da extração Docling.

`relatorio.txt` conserva o inventário de ocorrências para pesquisa rápida;
`manifest.json` conserva os dados completos de todos os documentos e as datas UTC.
Cada corrida fica arquivada em `_auditoria/corridas/<id>/`, enquanto os
ficheiros diretamente em `_auditoria/` correspondem à corrida mais recente.
Uma nova corrida conserva os relatórios anteriores; os documentos e as auditorias
individuais podem ser substituídos com `--overwrite`, por isso os links dos
relatórios antigos podem apontar para ficheiros entretanto atualizados. Os hashes
arquivados permitem identificar essa diferença.

## Saídas e nova renderização

```text
results/documento.md                                    ← documento para conferência/importação
results/_auditoria/diagnostico.md                       ← resumo e ações de revisão do lote
results/_auditoria/detalhes.md                          ← evidências e ocorrências completas
results/_auditoria/relatorio.txt                        ← inventário de todas as ocorrências
results/_auditoria/manifest.json                        ← dados e proveniência da corrida
results/_auditoria/corridas/<id>/                       ← relatórios de corridas anteriores
results/_auditoria/documentos/documento.docling.md      ← exportação Markdown nativa
results/_auditoria/documentos/documento.docling.json    ← itens e geometria Docling
results/_auditoria/documentos/documento.qualidade.json  ← métricas, estrutura, alertas e hashes
results/_auditoria/documentos/documento.qualidade.md    ← diagnóstico legível
results/_auditoria/correcoes/<chave>/                   ← correções versionadas (chave de 16 caracteres)
```

Os nomes dentro de `_auditoria/correcoes`, `ocorrencias` e `versoes` são curtos,
para caberem no limite de 260 caracteres do Windows e na sincronização do
SharePoint ([ADR-0026](docs/adr/0026-caminhos-de-auditoria-curtos.md)). Uma
reauditoria sem destino indicado vai para a pasta irmã `<original>_reauditoria_01`,
`_02` e seguintes. A pasta de saída deve ter até 139 caracteres, ou 124 se for
reauditar ao lado.

Com uma pasta de entrada com subpastas, os Markdown repetem as subpastas e os
ficheiros de auditoria de cada documento ficam em `_auditoria/documentos/`, com
as mesmas subpastas. Os relatórios do lote são escritos logo no início e
atualizados depois de cada documento: uma corrida interrompida deixa o
diagnóstico do que foi feito, com o estado `interrompida`. Repetir a corrida
com a mesma pasta de saída retoma-a: um documento já convertido a partir do
mesmo PDF (mesmo SHA-256) é reaproveitado sem nova extração; um PDF diferente
com saída existente continua a exigir `--overwrite`. As conversões feitas com
versões antigas, que tinham `_auditoria` em cada pasta, passam os seus ficheiros
de auditoria para `_auditoria/documentos/`. A partir da 0.4.0rc7, as extrações
anteriores não são reaproveitadas e as correções e decisões de pastas antigas não
são lidas (ADR-0026): converta para uma pasta nova. O mesmo vale ao passar da rc7
para a rc8 (ADR-0029). Na interface, fechar a janela durante uma conversão
pede confirmação.

O Docling corre num processo separado, com os modelos carregados uma vez e
renovado a cada 25 documentos. Uma falha numa biblioteca em C (uma violação de
acesso no Windows, que fechava a janela sem mensagem) leva só esse processo: a
corrida regista-a, repete o documento num processo novo e, se voltar a falhar,
marca-o como `falhou` e segue para o seguinte. Cada corrida acrescenta a
`_auditoria/progresso.log` a hora e o documento em curso, e
`_auditoria/falha_nativa.log` guarda o rasto de cada falha nativa.

Importar apenas o documento final, excluindo `_auditoria`. Os relatórios conservam
os hashes do PDF, do Markdown e dos itens Docling. É possível reaplicar novas
regras a uma extração guardada, sem voltar a carregar os modelos:

```powershell
.venv\Scripts\python.exe -m crl_markdown convert data\pdfs --out results\nova --docling-cache results\anterior
```

```bash
.venv/bin/python -m crl_markdown convert data/pdfs --out results/nova --docling-cache results/anterior
```

O comando verifica os hashes do PDF e da cache, e mede novamente a completude.
Não substitui uma nova extração quando o problema está no reconhecimento Docling.

## Linting e testes

O lint Python verifica a estrutura CommonMark, tabelas, títulos separados,
balas sobre numeração legal, HTML, imagens e Unicode danificado. O normalizador
alinha tabelas e separa títulos e parágrafos. O markdownlint-cli2 verifica as
regras selecionadas de títulos, espaçamento e integridade de tabelas,
sem exigir renumeração de listas nem comprimento máximo de linhas.

```bash
.venv/bin/python -m crl_markdown lint results
npm ci
npx markdownlint-cli2 'results/**/*.md'
.venv/bin/python -m pip install -e '.[dev]' -c requirements/runtime.txt -c requirements/dev.txt
.venv/bin/python -m pytest
.venv/bin/python -m ruff check src tests scripts
npm run lint:md
```

Foram recuperados onze ficheiros de testes do projeto original, cobrindo regras
estruturais, marcadores Docling, sanidade, tabelas, recortes, colunas, numeração e
completude. Foram excluídos os testes exclusivos das fases removidas; os contratos
com o novo pipeline Markdown têm testes próprios.

O CI executa os testes sintéticos e com objetos reais docling-core em Linux,
Windows e macOS, com Python 3.11 e 3.13, sem descarregar modelos nem PDFs. Um job
à parte faz a instalação completa em Windows e macOS com Python 3.13 e as versões
de `requirements/runtime.txt`, e confirma que o conversor arranca. A suite real verifica os 14
PDFs identificados por SHA-256 no manifesto do corpus anterior, com atenção aos
casos ACIBARCELOS, Empresa Metropolitana, IBERCOURIER, AWP, APSolutions e CARRISTUR.

```bash
CRL_TEST_CORPUS=/caminho/pdfs \
CRL_TEST_CACHE=/caminho/extracoes-docling \
CRL_TEST_MODELS=/caminho/modelos-docling \
.venv/bin/python -m pytest
```

As expectativas estruturais vêm do corpus anterior. Os limites de regressão
não certificam completude: os testes também exigem que as falhas conhecidas de
tabelas permaneçam bloqueadas. Não existe uma aprovação automática de documentos
ambíguos só para obter uma suite verde. Ver os resultados em `VALIDACAO.md`.

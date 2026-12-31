# Preparar os documentos e resolver problemas

Revisto para a versão 0.4.0rc14 (31/12/2026), com a lista de documentos por converter
(ADR-0035), as correções da janela de conferência
pedidas no teste da rc7 (spec #66), a reextração de páginas num documento já corrigido
(ADR-0031), a pré-visualização do Markdown (ADR-0032) e o perfil documental pelos nomes
`crl2026` (ADR-0033). Mantém a rotação de páginas do ADR-0025, os caminhos de auditoria
curtos do ADR-0026 e as variáveis MAXQDA do ADR-0024.

## Utilização normal

1. Abra o lançador CRL instalado. Clique em **Criar / usar pasta RNC…** e escolha
   a pasta `RNC_Dados_2026` (ou a do ano em análise).
2. Coloque os índices recebidos em `1_fontes/indices_bte` e clique em
   **Recolher PDFs (usa internet)**. As pastas ficam preenchidas; os originais vão
   para `1_fontes/irct/convencoes`, sem subpastas por âmbito.
   Portarias, adesões e acórdãos são organizados nas respetivas pastas de IRCT.
   Se os PDFs já foram recolhidos, clique em **Organizar PDFs (sem rede)** para
   repetir a nomeação com as regras atuais, conservando originais e nomes já
   atribuídos. O resultado e eventuais conflitos constam de
   `0_gestao/catalogo/nomeacao.csv`; o catálogo anual conserva as fontes dos dados.
   Documentos com a sigla de uma entidade por confirmar ficam **por siglas pendentes**
   (é o nome deste estado, diferente de «Bloqueado por erros» na conferência), e a
   mensagem do fim da organização diz quantos são. Clique
   em **Aprovar siglas pendentes…**, confirme ou corrija cada sigla e aplique as
   decisões. A lista de siglas da pasta é atualizada e os PDFs são organizados
   de novo (ver «Siglas por confirmar» no LEIA-PRIMEIRO).
3. Mantenha os modelos locais/offline. Ative OCR apenas para digitalizações.
   Em **Documentos a converter na pasta RNC**, escolha a família ou **Todos os
   documentos IRCT**. As alterações/deliberações ACEP e ACCE fazem parte das
   convenções APU; as cessações têm seleção própria. O catálogo de relações
   indica se as publicações de base foram encontradas ou estão fora do lote.
4. Clique em **Construir Markdown** e aguarde. Docling pode demorar; não feche
   a janela durante a extração.
5. Clique em **Abrir relatório do lote**. Comece pelos documentos «Bloqueado por
   erros» e «Falhou». A secção «Documentos sem Markdown» diz o que ficou por
   converter e porquê; a mesma lista está em `_auditoria/por_processar.csv`. Para os
   completar, repita a conversão da mesma pasta, sem substituir as saídas: os
   documentos já convertidos são reaproveitados. «Sem alertas automáticos» também exige a revisão prevista no método.
6. Clique em **Conferir / aprovar…**. Abra PDF, Markdown e evidências. Registe
   o seu nome, o âmbito efetivamente conferido e a resolução dos avisos.
   Documentos bloqueados por erros não podem ser aprovados; a janela diz que ações os
   desbloqueiam.
   Este botão só funciona depois da conversão; não revê a nomeação dos PDFs.
7. Clique em **Entregar aprovados…** e escolha `3_analise/corpus_aprovado`.
   É criada uma nova entrega com `documentos/`, `conformidade.md` e
   `conformidade.json`. Só entram aprovações integrais com hashes atuais.
8. Importe os ficheiros de `documentos/` no MAXQDA. Conserve o relatório junto
   da entrega e registe a versão e o resultado da importação.

Se o texto ou a auditoria mudar, é necessária uma decisão sobre a versão atual.
Não altere o JSON nem o Markdown final para desbloquear o documento: use o editor
de correções, que conserva o original e cria uma publicação auditada separada.

## Corrigir, reauditar e decidir na GUI

1. Para aplicar regras atualizadas a uma conversão existente, selecione a sua
   **Pasta de saída** e clique em **Reauditar lote (sem nova extração)**.
   A operação verifica a cache e cria uma pasta nova. O campo de saída passa a
   apontar para essa nova corrida quando termina; a anterior fica conservada.
   As decisões e as correções passam quando o texto é exatamente o mesmo e não há
   alertas novos, com o nome e a data de quem decidiu. No fim, uma mensagem indica
   as que têm de ser repetidas e porquê; a lista fica em `_auditoria/passagem.json`.
2. Abra **Conferir / aprovar…**. O nome de quem revê fica guardado neste
   computador e aparece no topo da janela; altere-o se outra pessoa rever.
   Filtre pela **Decisão** (por omissão, **Por decidir**: só o trabalho que falta;
   também **Aprovado**, **Rejeitado** ou **Todas**), pelo estado de qualidade, pela
   família (as opções «Só: …» isolam, por exemplo, as deliberações ou as
   retificações dentro das convenções) ou pelo tipo de problema (**Texto**, **Números e sinais**, **Tabelas** ou
   **Imagens**) e use **Anterior** e **Seguinte** para percorrer os documentos. A lista
   mostra só os alertas que pedem ação; o primeiro fica selecionado e a sua descrição
   aparece logo por baixo. A linha de estado diz a qualidade, o tipo de documento e
   de onde a aplicação o soube (o catálogo do BTE ou o nome do ficheiro) e a decisão atual, com o
   responsável e a data.
3. Se o Markdown tem um erro, clique em **Corrigir (PDF e Markdown lado a lado)**
   ou faça duplo clique no alerta. Abre uma janela com a página do PDF à
   esquerda e o Markdown à direita, posicionado na linha do alerta quando ela é
   conhecida. O Markdown abre numa **vista formatada**, só de leitura, com títulos,
   listas e tabelas; clique em **Editar Markdown** para corrigir o código, e em
   **Ver formatado** para voltar. A escolha fica guardada neste computador. As linhas
   longas quebram à largura do painel; a quebra é só visual e não muda o ficheiro.
   Para localizar o erro, escreva um termo em **Procurar** (ou Ctrl+F) e use
   **Seguinte** e **Anterior**; a pesquisa não distingue maiúsculas nem acentos. No
   painel do PDF, escreva o número em **Ir para a página**. Corrija e clique em
   **Guardar e verificar**: a aplicação reaudita a cópia e o original é conservado.
   Enquanto verifica, a janela mostra uma barra de progresso e não pode ser fechada;
   fecha sozinha no fim. Se a verificação falhar, o erro aparece nessa janela e o
   texto editado fica como estava.
4. Clique em **Responder aos alertas…** para dizer o que fez em cada alerta. Selecione um
   ou vários, escolha a resposta, escreva a nota e use **Aplicar aos selecionados**:
   **Corrigido à mão**, se alterou essa parte e o alerta continua porque o texto já não é
   o da leitura automática (por exemplo, uma tabela refeita); **Falso alarme**, se o
   Markdown já estava certo. A nota é opcional; sem nota fica um texto padrão. Pode voltar
   à janela para mudar uma resposta. Se nada precisou de correção, **Mais opções** >
   **Marcar todos os alertas como falso alarme…** responde a todos de uma vez.
   Cada resposta fica no histórico com o responsável, a página e a gravidade original.
5. Clique em **Aprovar** ou **Rejeitar**. A decisão fica gravada nesse momento. Aprovar
   declara que conferiu o documento e é a decisão que **Entregar aprovados…** aceita;
   esse botão, na janela principal, só cria a pasta de entrega, quando quiser. Se
   ainda houver erros por resolver, abre-se a janela das respostas: responda a todos os
   alertas e use **Gravar e aprovar**. Depois de registar, a
   janela passa ao documento seguinte e, com o filtro **Por decidir**, o documento
   decidido sai da lista. Uma correção publicada depois da aprovação põe o documento
   outra vez em **Por decidir**, porque a aprovação era de outra versão.

Para desbloquear um documento **bloqueado por erros**, corrija com **Corrigir (PDF e
Markdown lado a lado)** e **Guardar e verificar**. Se algum alerta continuar, ou se o
Markdown já estava certo, use **Responder aos alertas…**. O texto de estado repete estes
passos.
6. Em **Mais opções** ficam as ações menos frequentes: abrir o PDF ou o
   Markdown na aplicação predefinida do sistema, o relatório do documento,
   **Aprovar todos os documentos sem alertas desta lista** (aprovação em lote,
   em nome de quem revê, que não altera decisões já registadas),
   **Reler páginas com OCR**, **Rodar páginas e reextrair (tabela deitada)**, o
   histórico de ocorrências e a troca de cópias de revisão com outra pessoa. O
   OCR serve para tabelas ou texto que no PDF são uma imagem. Relê só as páginas
   indicadas (a aplicação propõe as que têm figuras ou tabelas por ler), conserva as
   que já releu e diz quantas tabelas encontrou em cada uma. O resultado entra na
   conferência e na entrega; o ficheiro da pasta de saída conserva a extração original.
   Os valores lidos de uma imagem ficam com um aviso, por não haver texto no PDF que os
   confirme. O OCR
   troca o texto, mas não endireita uma tabela impressa deitada (90 graus): para
   essa, use **Rodar páginas e reextrair**. A janela sugere o sentido pela direção
   do texto da página; o OCR é opcional e só serve se o texto do PDF estiver mal.
   No fim, as duas opções dizem se o Markdown mudou. Se ficou igual, experimente o
   outro sentido ou corrija a tabela à mão (ADR-0025).
   Num documento que já tem uma correção ativa, a aplicação pergunta se a quer pôr
   de lado (ADR-0031). Se aceitar, as páginas são reextraídas a partir da extração
   original, nesta mesma pasta; a correção posta de lado fica guardada na pasta da
   revisão e registada no **Histórico de ocorrências…**, com o seu nome e a data. As
   correções que ainda forem precisas têm de ser refeitas. Se a reextração falhar, a
   correção volta a ser a versão ativa. Na linha de comandos, é a opção
   `ocr-pages --por-de-lado-correcao`.
7. Os avisos que descrevem só a forma da saída (células unidas, tabelas com
   mais de oito colunas e itens de lista sem marcador) ficam registados como
   informação e não pedem revisão.

As correções ficam em `_auditoria/correcoes`, com publicações imutáveis e
referência para a versão ativa em `_auditoria/versoes`. O relatório do lote é o
retrato da corrida original; cada correção tem a sua auditoria. A janela de
conferência e a entrega verificam a versão ativa e os seus hashes.

Os nomes dentro de `_auditoria` são curtos para caberem no limite de 260 caracteres
do Windows e na sincronização do SharePoint (ADR-0026): cada documento tem uma chave
de 16 caracteres, e dentro de cada correção os ficheiros chamam-se `doc.*` (o nome
real está no `revision.json`). Mantenha a pasta de saída perto da raiz da biblioteca:
com o nome `crl2026` mais longo, a pasta de saída pode ter até 139 caracteres, ou 124
se for reauditar para uma pasta ao lado. As pastas de saída criadas antes desta
alteração não são lidas para correções e decisões: converta para uma pasta nova.

Consulte a [hierarquia Markdown](hierarquia-markdown.md) e os
[perfis de auditoria](../../src/crl_markdown/vocabularios/perfis_auditoria.md).

Não selecione «Substituir saídas existentes» se houver correções humanas nessa
pasta. Prefira uma saída nova por lote. Uma cache Docling verificada permite
reaplicar regras mais depressa, mas uma nova extração é necessária quando o erro
está no reconhecimento dos itens.

## Retomar trabalho anterior e transferir uma revisão

A conferência e a entrega consultam os documentos do histórico da pasta de saída,
incluindo as corridas anteriores em `_auditoria/corridas`. Converter um documento
isolado na mesma pasta não deve retirar os documentos anteriores da conferência.
O relatório do último lote continua a representar apenas essa execução.
Ao reabrir a aplicação, é retomada a última pasta de revisão desse projeto.
**Lotes recentes…** dá acesso às pastas anteriores e à principal configurada,
sem alterar a configuração das cinco pastas nem apagar resultados indisponíveis.
Se a última tentativa de um documento falhou, a conferência pode apresentar a
versão anterior, identificada como tal, desde que a sua integridade seja válida.

Para voltar a uma pasta usada anteriormente, clique em **Retomar revisão noutra
pasta…** e escolha a pasta Markdown que contém `_auditoria`. Não escolha uma
subpasta de `corridas`: os respetivos manifestos referem-se aos artefactos da
pasta de saída original.

Para procurar trabalho que deixou de aparecer numa versão anterior:

1. Na máquina onde trabalhou, conserve a pasta original e faça uma cópia completa
   da saída Markdown, incluindo a pasta `_auditoria` e todas as suas subpastas.
2. Em `_auditoria/corridas/*/manifest.json` ficam os índices das corridas
   anteriores. Os relatórios `documentos/*.qualidade.json` guardam as ocorrências;
   `correcoes` guarda os rascunhos/publicações, `versoes` as referências ativas e
   `revisoes` as decisões humanas. Algumas subpastas só existem se foram usadas.
3. Copie também os PDFs originais, caso estejam noutra localização. Não altere
   ficheiros JSON para corrigir caminhos nem reconverta sobre a única cópia.
4. Na máquina de destino, abra a cópia por **Retomar revisão noutra pasta…**.
   Se os originais não forem encontrados, escolha a saída no campo respetivo e
   use **Localizar PDFs do lote…**, indicando a pasta com os PDFs copiados.
5. A associação confirma o conteúdo por SHA-256 e guarda referências locais por
   máquina. Reabra a conferência. Os relatórios e as aprovações anteriores não
   são reescritos para alterar os caminhos.

Ao fechar um editor ou a janela de conferência/aplicação, as alterações por guardar
pedem Guardar, Descartar ou Cancelar. Guardar uma correção ou notas não equivale
a aprovar o documento. Notas recuperadas não assinalam conferência integral.
Para retomar uma correção ainda não publicada, indique o mesmo responsável e
use **Criar / editar correção**; a aplicação oferece o rascunho da mesma base.

Uma gravação de rascunho recusa alterações concorrentes que detete, conservando
o texto no editor. Copie esse texto antes de fechar para reconciliar as versões.
Uma nova extração com substituição é recusada quando o documento tem correções
ou decisões humanas; use uma saída nova.

## Rever em máquinas diferentes e incorporar o trabalho

Conserve uma pasta principal do corpus. Na conferência dessa pasta:

1. Indique o responsável e use **Preparar cópia para outra pessoa…**. Guarde as
   edições antes de continuar. É criada uma pasta nova com os documentos,
   auditorias, correções, decisões e PDFs verificados. Entregue a pasta completa;
   não é preciso instalar modelos para conferir ou editar texto já extraído.
2. A outra pessoa abre a cópia por **Retomar revisão noutra pasta…**, identifica-se
   no campo de responsável e trabalha normalmente. A recuperação de notas mostra
   o autor anterior, mas não atribui esse nome à pessoa que abre a aplicação.
3. Para distribuir trabalho em paralelo, atribua documentos diferentes a cada
   pessoa. As cópias podem partir da mesma base. Não substitua a pasta principal
   por uma das cópias nem use o Explorador para sobrepor ficheiros de duas revisões.
4. Depois de fechar a aplicação na máquina de revisão, devolva a pasta completa.
   Na pasta principal, use **Importar revisão recebida…**. As alterações são
   comparadas com a base de onde a cópia partiu, conservando autoria e histórico.
5. Alterações em documentos diferentes podem ser incorporadas. Revisões
   incompatíveis do mesmo documento são recusadas; conserve ambas as pastas,
   compare os textos e crie uma nova correção na principal com a reconciliação
   descrita nas notas. Não escolha uma versão apenas pela data do ficheiro.

Uma cópia de revisão destina-se à conferência, correção e OCR dirigido. Se for
usada para uma nova conversão que substitua o corpus base, a importação é recusada.
Uma atualização das regras na pasta principal pode exigir nova cópia de revisão.
Os modelos para OCR dirigido têm de ser selecionados na máquina que o executa;
o pacote de revisão não inclui modelos nem Python.

As decisões têm uma cadeia de proveniência. Uma decisão registada depois de
abrir a conferência exige reabrir o documento antes de registar outro parecer.
Se uma sobreposição manual/sincronização originar dois ramos de decisão, a entrega
é bloqueada. **Reconciliar decisões…** permite uma nova decisão identificada,
com notas e conferência da versão atual, conservando os pareceres anteriores.

A importação conserva um registo e os ficheiros anteriores. Uma falha tratável
repõe as alterações aplicadas. Se houver interrupção do processo, use **Recuperar
importação interrompida…** na janela principal, com a pasta de saída selecionada.
A recuperação recusa-se a substituir alterações posteriores que detete.

Este mecanismo não depende de escrita simultânea numa partilha. Uma pasta
sincronizada não garante bloqueios entre computadores; use as cópias de revisão
e a importação explícita. O comportamento de partilhas Windows reais continua
a precisar de ensaio na infraestrutura do CRL.

## Histórico das ocorrências

**Histórico de ocorrências…** conserva as observações por versão, mesmo quando
uma regra deixa de emitir o alerta. As situações são distintas:

- **Pendente:** o alerta existe na versão atual.
- **Resolvida por conferência humana:** há uma resolução registada para a versão.
- **Ausente na versão atual — por confirmar:** a reauditoria deixou de emitir o
  alerta; isto não o dá automaticamente como resolvido.
- **Fonte alterada — exige nova conferência:** o PDF mudou, invalidando a
  confirmação anterior para essa fonte.
- **Versão atual por verificar:** faltam originais ou há uma falha de integridade;
  o histórico continua visível, mas não pode ser confirmado como atual.

No topo da janela aparecem as correções postas de lado para reextrair páginas, com
quem o fez, a data e a revisão onde o texto corrigido ficou guardado.

Para uma ocorrência ausente, **Confirmar resolução histórica…** exige responsável
e evidência da conferência atual. Não permite dispensar um erro que continue na
auditoria atual. Uma alteração posterior da versão exige reconfirmação.
Na reauditoria para uma pasta nova, o histórico é transportado e as evidências
humanas anteriores ficam num ZIP por documento em `_auditoria/historico-anterior`;
não se ativam aprovações antigas automaticamente. Sem destino indicado, a pasta nova
fica ao lado da original com o nome `<original>_reauditoria_01`, `_02` e assim por
diante; reauditar uma reauditoria não acumula sufixos.

A reauditoria pela GUI considera o inventário histórico. Na CLI, acrescente
`--history` para selecionar também documentos de corridas anteriores. A opção
`--dry-run` conserva a simulação e a proveniência da seleção.

## Reauditar uma seleção pela linha de comandos

Para investigar um padrão sem repetir o lote inteiro, selecione os documentos
pelas ocorrências e estados da corrida anterior. Comece por simular:

```powershell
.venv\Scripts\python.exe -m crl_markdown reaudit --out results\anterior --family convencoes --rule AMOUNTS --status blocked --dry-run
.venv\Scripts\python.exe -m crl_markdown reaudit --out results\anterior --destination results\montantes --family convencoes --rule AMOUNTS --status blocked
```

No macOS/Linux, use `.venv/bin/python` e caminhos com `/`.

- `--family`: primeira subpasta do caminho relativo no manifesto, como
  `convencoes`, `portarias_extensao` ou `acordaos`. Use `.` para PDFs na raiz.
  O filtro de pasta não reclassifica a tipologia nem o âmbito documental.
- `--rule`: código exato de uma regra presente no manifesto, como `AMOUNTS`
  ou `TABLE_OVERLAP`.
- `--status`: estado automático `passed`, `review` ou `blocked`.
- `--document`: caminho relativo exato de um PDF, incluindo as subpastas.
- `--dry-run`: apresenta JSON com critérios, documentos selecionados, corrida
  e hash do manifesto de origem; não lê a cache/PDF nem escreve resultados.

Repita uma opção para aceitar qualquer dos seus valores: `--rule AMOUNTS
--rule TABLE_OVERLAP`. Opções diferentes cruzam-se: família **e** regra **e**
estado **e**, quando indicado, documento. Um valor desconhecido ou uma seleção
vazia dá erro antes de criar a pasta de destino. Documentos sem extração completa
não podem ser reauditados; use o filtro de estado para selecionar os já convertidos.

A reutilização exige que os hashes do PDF e da extração coincidam com o manifesto
selecionado e com a cache. Uma cache substituída ou sem essa identidade falha
nesse documento, mesmo quando o seu relatório individual é internamente consistente.

A seleção usa o retrato registado da corrida anterior, sem incorporar decisões
ou correções humanas posteriores. Todos os controlos atuais são aplicados aos
documentos selecionados, mesmo que uma regra usada no filtro tenha deixado de
produzir ocorrências. A operação reaplica as regras à extração Docling guardada;
para trabalhar sobre uma correção humana, use **Reauditar correção guardada**.

O manifesto e os relatórios da nova corrida conservam a proveniência, os filtros
e a dimensão da seleção. Uma corrida parcial não representa o corpus inteiro e
não aprova os documentos. Os originais e as decisões anteriores são conservados.
A GUI mantém o comando de reauditoria do lote completo; estes filtros de execução
estão disponíveis na CLI.

## Recolha e nomeação: preparação inicial pelo apoio

Os comandos abaixo funcionam a partir da raiz da aplicação ou da pasta de recursos
instalada. No Windows, o apoio usa o Python cujo caminho consta de `instalacao.json`;
os exemplos usam um `.venv` de desenvolvimento. O registo identifica cada download.

```powershell
.venv\Scripts\python.exe -m crl_markdown init C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown collect --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown collect --workspace C:\Dados\RNC_Dados_2026 --confirmar-rede
.venv\Scripts\python.exe -m crl_markdown name --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown name --workspace C:\Dados\RNC_Dados_2026 --aplicar
.venv\Scripts\python.exe -m crl_markdown convert --workspace C:\Dados\RNC_Dados_2026 --models C:\modelos-docling --offline
```

Depois de `init`, copie apenas os índices BTE para `1_fontes/indices_bte`;
o export de organizações fica em `1_fontes/externas`. Não ponha esse export na
pasta de índices: é um registo diferente e a recolha avisará que não o reconhece.
Simular não descarrega; descarregar exige `--confirmar-rede`. `name` simula;
`name --aplicar` copia. Consulte `0_gestao/catalogo/nomeacao.csv` para pendências.
Os nomes seguem o esquema `crl2026` (por exemplo, `2026_31_P_C_377_027251_ACRAL-CESP`);
`--esquema adr0022` ou `--esquema v4` usa um esquema anterior. Nomes já atribuídos
não mudam com `name`.

Para passar de uma vez para `crl2026` os PDFs nomeados num esquema anterior,
faça primeiro uma cópia de segurança da pasta RNC e corra:

```powershell
.venv\Scripts\python.exe -m crl_markdown migrate-names --workspace C:\Dados\RNC_Dados_2026
.venv\Scripts\python.exe -m crl_markdown migrate-names --workspace C:\Dados\RNC_Dados_2026 --aplicar
```

O primeiro comando só simula e escreve
`0_gestao\catalogo\correspondencia_nomes_crl2026_simulacao.csv`, para rever.
O segundo renomeia, guarda a tabela de correspondência em
`0_gestao\catalogo\correspondencia_nomes_crl2026.csv` e atualiza o catálogo e o
`metadados_sharepoint.xlsx`. Deve correr antes de importar os documentos no MAXQDA.

No fim de cada nomeação aplicada, escreve também em `2_processamento\maxqda\` um XLSX
por tipologia (`variaveis_maxqda_A_convencoes.xlsx`, `_B_adesoes`, `_C_portarias`,
`_D_avisos` e `_E_decisoes_judiciais`), com as variáveis de documento para importar no
MAXQDA 27 (Variáveis, Importar variáveis de documento; folha `Variaveis`). Na janela, o
botão **Gerar variáveis MAXQDA (sem rede)** faz o mesmo que o comando abaixo e diz, no
fim, a pasta dos ficheiros e quantas linhas ficaram em `Revisao`. Só entram documentos cujo PDF nomeado existe com esse nome
e com o conteúdo registado; um nome repetido fica na folha `Revisao`, que lista o que
ficou por resolver. A folha `Proveniencia` dá a origem de cada valor. Para o voltar a
gerar sem renomear nada, com as mesmas opções `--registo`, `--siglas`, `--ambitos` e
`--esquema` usadas na nomeação:

```powershell
.venv\Scripts\python.exe -m crl_markdown maxqda-variables --workspace C:\Dados\RNC_Dados_2026
```

Para utilizar siglas corrigidas na pasta RNC, acrescente
`--siglas C:\Dados\RNC_Dados_2026\0_gestao\vocabularios\siglas.csv` ao comando `name`.
Pode também indicar `--ambitos` para o vocabulário confirmado da equipa. Se o XLSX
estiver aberto no Excel, a nomeação fica guardada e a mensagem de erro dá o comando
`maxqda-variables` já com estas opções; feche o Excel e corra-o tal como aparece.

A equipa mantém três tabelas em `0_gestao\vocabularios\`, criadas na primeira
abertura da pasta e nunca substituídas pela aplicação. São relidas em cada geração:

1. `maxqda_subtipos.csv`: sufixo do título (convenções) ou início do título (avisos)
   para `SubTipo_conv` e `SubTipo_conv_Reg`;
2. `maxqda_marcacoes_ipt.csv`: uma linha por documento a marcar como `IPT`, com o
   `IDDocumento` (`49/2026`) e `IPT` na coluna `SubTipo_conv`. Prevalece sobre o título;
3. `maxqda_cae_setores.csv`: cada descritor de `SetoresAtividade` com `CAE_sec`,
   `CAE_div` e `EtiquetaCAE_rev4`. Só contam as linhas com `sim` na coluna `validado`;
   um descritor validado sem secção é «não classificante» e é ignorado.

Edite-as no Excel guardando como «CSV (separado por ponto e vírgula)»; a aplicação lê
o ficheiro em UTF-8 ou na codificação do Excel em Windows. Um CSV gravado com `,` é
ignorado e a mensagem final avisa. O que as tabelas não resolvem fica vazio
e aparece na folha `Revisao` de cada XLSX, com o motivo.

## Ler o relatório e agir

| Situação                               | Próximo passo                                                                                 |
| -------------------------------------- | --------------------------------------------------------------------------------------------- |
| Falhou                                 | Leia «O que fazer» no relatório; confirme ficheiro, modelos, acesso e instalação.             |
| Bloqueado por erros                    | Confira no PDF; corrija e verifique, ou responda aos alertas; depois aprove.                  |
| Por siglas pendentes                   | Use **Aprovar siglas pendentes…**; as decisões aplicam-se e a organização continua.           |
| Rever                                  | Confira as páginas e os avisos. Registe o resultado mesmo quando o aviso for falso positivo.  |
| Sem alertas automáticos                | Aplique a amostragem/revisão definida no método; não equivale a aprovação humana.             |
| Sigla por confirmar                    | O apoio verifica o nome no CSV, confirma a fonte e regista a decisão antes de repetir `name`. |
| Outra família documental               | Escolha a família na GUI; consulte o catálogo para a classificação e as relações com a base.  |
| PDF antigo aparece depois de uma falha | Consulte o manifesto da tentativa atual; não use o resultado antigo como se fosse novo.       |

Se o problema continuar, entregue ao apoio informático o relatório resumido,
`manifest.json`, o ficheiro de falha JSON/TXT quando existir e o nome do PDF.
Os relatórios contêm caminhos e excertos documentais: partilhe-os pelo canal de
apoio definido pela organização. O apoio deve reproduzir com um documento e
registar a correção como teste de regressão.

Para verificar o ambiente sem descarregar:

```powershell
.venv\Scripts\python.exe -m crl_markdown doctor --models C:\modelos-docling --out C:\Dados\assistencia
```

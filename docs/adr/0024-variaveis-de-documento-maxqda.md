# ADR-0024: Variáveis de documento para o MAXQDA

1. Estado: aceite; implementado (spec #47). Tipologia A com as variáveis de
   identificação no issue #48; restantes variáveis e tipologias nos issues #49 a #54.
   Falta o piloto de importação no MAXQDA 27 (issue #37).
2. Datas das decisões: 26/11/2026, 27/11/2026, 03/12/2026 e 09/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc6, com a implementação dos issues #48 (04/12/2026) e
   #49 a #54 (09/12/2026); revisto para a 0.4.0rc7 com o ACCG (issue #45, 09/12/2026).

## Contexto

O terceiro produto da aplicação é um XLSX com as variáveis de cada documento, para
importar no MAXQDA, à semelhança do ficheiro de 2025. A análise e as perguntas estão em
`docs/maxqda/analise-variaveis-documento.md` e `docs/maxqda/tipologia-e-exemplos.md`.

## Decisão

1. Um XLSX por tipologia, para o MAXQDA 27; âmbito `PRI` por omissão, `SPE` e `APU`
   menos frequentes (26/11/2026).
2. `ACC` é o acordo coletivo de carreira da Administração Pública, com as mesmas
   variáveis das restantes convenções (27/11/2026).
3. As variáveis de conteúdo (`Num_trab_abrangidos`, `Vigencia_conv`, `Eficacia`,
   `Prazo_denuncia`, `Renovacao_auto`, `Vigencia_tab_sal`, `Sobrevigencia`) ficam fora dos
   ficheiros gerados (03/12/2026).
4. A tabela de correspondências junta `outra` a `outras` (03/12/2026).
5. Retificações e deliberações repetem o valor em `SubTipo_conv_Reg` (`Retificação`,
   `Deliberação`). Não são convenções para efeitos de estudo (03/12/2026).
6. Convenção sem sufixo e sem documento alterado: `1ª Convenção`. Um ACEP sem sufixo é
   sempre primeira convenção. Um ACT, CCT ou AE sem sufixo mas com documento alterado
   recebe `1ª Convenção A_rever` (03/12/2026).
7. Instrumento parcelar e transitório: `IPT` em `SubTipo_conv` e `SubTipo_conv_Reg`,
   reconhecido pelo título e, nos restantes casos, por marcação manual. `IPT` prevalece
   sobre o sufixo de alteração do título (03/12/2026).
8. Avisos sobre ACEP, ACCE e ACCG usam as categorias das alterações: `Alteração`,
   `Alterações`, `Alteração e texto consolidado` e `Alteração / texto consolidado`.
   O aviso de cessação de vigência recebe `AV-CES` (Aviso-Cessação) (03/12/2026).
   Os avisos publicados como tal no índice entram no XLSX D (Avisos). Por exemplo, o
   documento 039/2026 entra no D com o nome já atribuído da família `C` do `crl2026`.
9. Nos ACEP sem `CodigoGEPDGERT`, a variável de código fica vazia (03/12/2026).
   Proposta de 09/12/2026 (issue #45), já aplicada no código e por confirmar pelo
   António: o mesmo nos acordos de carreira reconhecidos pela tipologia documental
   (`Tipo_conv` `ACC` com acordo de base ACCE ou ACCG), que também são depositados na
   DGAEP e não têm código DGERT. Até 09/12/2026 iam para `Revisao`. Um `ACC` sem essa
   classificação continua a ir para `Revisao`.
10. `Natureza` e `SetorPublicoEmpresarial` são variáveis independentes, como em 2025.
    `SetorPublicoEmpresarial` recebe `Central` nas entidades `SEE`, `Local` nas `SEL` e
    `SPE` nas `SER`, em vez de `Regional` (03/12/2026).
11. O âmbito regional será uma variável própria, aplicável ao SPE e ao setor não
    empresarial, preenchida mais tarde; a definição fica para depois (03/12/2026).

## Decisões de implementação (04/12/2026, issue #48)

Propostas na implementação da tipologia A. Ficam em vigor até serem confirmadas ou
alteradas pela equipa; as marcadas com «piloto» confirmam-se na importação de teste no
MAXQDA 27 (spec #47, decisão de teste 5).

1. Ficheiro `2_processamento/maxqda/variaveis_maxqda_A_convencoes.xlsx`, junto das
   restantes saídas automáticas. Folhas `Variaveis` (a primeira, a que se importa),
   `Revisao` e `Proveniencia`.
2. Grupo do documento `Convencoes_AAAA`, com o ano de publicação (piloto).
3. `Num_BTE` e `Ano_pub` como números; `Data_pub` como data do Excel no formato
   `DD/MM/AAAA`, e não como texto como em 2025, para permitir filtros por intervalo
   (piloto). `IDDocumento`, `TipoSubTipoDoc` e `CodigoGEPDGERT` como texto.
4. `Tipo_conv` pelo prefixo do tipo publicado (`CCT` dá `CC`, `AE` dá `AE`, `ACT` dá
   `AC`); `ACEP` quando a tipologia documental já o reconheceu ou, sem ela, quando o
   título diz «empregador público» em qualquer ponto (história 7; tolera a gralha
   «cmpregador» do 130/2026); `ACC` nos acordos de carreira (decisão 2). A
   `Proveniencia` regista a regra aplicada. Um ACEP reconhecido só pelo título, por
   qualquer das expressões, e não pela tipologia documental (por exemplo com uma regra
   de tipologia da equipa), vai também para `Revisao`, porque o âmbito do nome
   `crl2026` pode não ser `A`. As exceções de código e de `Doc_base` dos ACEP seguem o
   `Tipo_conv` exportado: um CCT com «empregador público» no título continua `CC` e
   precisa de código.
5. `Doc_base` com o ID da publicação referida em `DocAlteradosPorEste` (`295/2025`),
   lido com o mesmo parser da nomeação (`CCT.193/2025` e `(193/2025)`). Com várias
   referências, fica a mais recente e a `Proveniencia` diz quantas havia.
   Nos ACEP que alteram um acordo publicado no Diário da República não há ID do BTE: a
   célula fica vazia, sem revisão, só quando a referência identifica o acordo
   (`Acordo Coletivo de Trabalho n.º 11/2021`), lida com o mesmo parser da tipologia
   documental (`tipologias.RE_ACORDO`). Uma referência incompleta, com o ano mal
   terminado (`11/20210`), ou em documento que não é ACEP, vai para `Revisao`.
6. Um documento só entra no XLSX quando a nomeação o verifica sobre todo o registo
   (ver a decisão 8). Os que ela não confirma vão para `Revisao`, fora do XLSX, com o
   motivo da nomeação: sem nome `crl2026`, nome proposto diferente do atribuído, PDF de
   origem ou de destino em falta ou com SHA-256 diferente do registado, PDF nomeado
   guardado com outro nome de ficheiro, nomes repetidos no lote. Ao exportar, o PDF de
   destino tem de existir já com o nome a importar: o original descarregado não chega,
   porque o MAXQDA importa o ficheiro nomeado. O nome do ficheiro é o nome do documento
   no MAXQDA, por isso um nome repetido é sinalizado mesmo com o mesmo conteúdo ou em
   pastas de família diferentes, e nenhum dos documentos com esse nome entra no XLSX.
7. Vão também para `Revisao`, sem interromper o lote, os valores de identificação que a
   nomeação rejeitaria: `Num_BTE` fora de 1 a 99; `IDDocumento` que não seja `SEQ/AAAA`
   com SEQ maior do que zero e o ano do registo; `Data_pub` que não seja uma data
   completa (`AAAA-MM-DD` ou `DD/MM/AAAA`, hora opcional) ou uma data nativa; datas e
   `Ano_pub` fora de 1900 a 2100. E ainda: convenções que não são ACEP sem
   `CodigoGEPDGERT`; códigos múltiplos ou inválidos; referências de
   `DocAlteradosPorEste` que não são do BTE nem de um acordo do Diário da República. Sem
   data válida, `Ano_pub` vem do ano do registo, e a `Proveniencia` di-lo.
8. Os avisos publicados como `AVISO`, mesmo quando a nomeação os trata como convenção
   (039/2026), não entram no XLSX A (decisão 8).

9. **Uma só decisão de exportação (04/12/2026).** O XLSX só é produzido por
   `naming.execute_records(export_only=True)`, que corre a verificação da nomeação sobre
   todo o registo sem copiar nem escrever mais nada. A nomeação aplicada chama-a no fim,
   depois do registo, do catálogo e dos metadados; `crl-md maxqda-variables` chama-a com
   as mesmas siglas e âmbitos. O gerador não volta a verificar ficheiros.

   *Contexto.* Nas revisões do PR 55 apareceram, uma a uma, divergências entre a
   exportação automática e a regeneração (PDF em falta, PDF substituído, caminho para
   outro ficheiro, ID alterado no registo, PDF ilegível de outra tipologia). A causa
   comum era haver duas decisões: a da nomeação, que ficava só no relatório da
   execução, e uma verificação parcial repetida no gerador. Com uma só decisão, cada
   caso passa a ser tratado pela regra que a nomeação já aplica.

   *Consequência.* Uma pasta de trabalho noutro caminho, com PDF e registo com caminhos
   antigos, falha na nomeação e no XLSX da mesma maneira.

## Decisões de implementação (09/12/2026, issues #49 a #54)

Propostas na implementação das restantes variáveis e tipologias. Como as anteriores,
ficam em vigor até serem confirmadas ou alteradas pela equipa; as marcadas com «piloto»
confirmam-se na importação de teste no MAXQDA 27. As decisões 4 (repetição de
`1ª Convenção A_rever` em `SubTipo_conv_Reg`), 5 (`PE-ALT` e `PCT-ALT` com `Alteração` e
`Revisão Parcial`) e 7 (`Natureza`) foram confirmadas por António Fula a 09/12/2026.
Depois da revisão do PR 60, no mesmo dia, António Fula decidiu também: `A_rever` só nos
ACT, CCT e AE (decisão 4); uma marcação de IPT inválida não apaga o subtipo (decisão 6);
o limite de 63 caracteres é regra (decisão 13); `SubTipo_conv` é obrigatória em todas
as tipologias (decisão 2); `SetorPublicoEmpresarial` fica como está (decisão 8).

1. **Ficheiros e grupos.** Um XLSX por tipologia em `2_processamento/maxqda/`
   (`variaveis_maxqda_A_convencoes.xlsx` a `variaveis_maxqda_E_decisoes_judiciais.xlsx`),
   escritos todos em cada geração, mesmo vazios. Grupos `Adesoes_AAAA`, `Portarias_AAAA`,
   `Avisos_AAAA` e `DecisoesJudiciais_AAAA` (piloto).
2. **Colunas.** Pela ordem: identificação; `Tipo_conv`, `SubTipo_conv`,
   `SubTipo_conv_Reg`; `Natureza`, `SetorPublicoEmpresarial`; entidades; CAE;
   `CodigoGEPDGERT`, `Doc_base`; `Portaria` só nas portarias. O XLSX E não tem
   `Natureza`, setor, entidades nem CAE (tabela 3.2). `Amb_Geografico` e paralelos não
   entram (spec #47, decisão 7). `SubTipo_conv` e `SubTipo_conv_Reg` estão em todos os
   XLSX, mesmo quando ficam vazias (adesões, portarias de extensão, acórdãos e outros
   documentos não negociais, que não têm subtipo): a coluna é obrigatória para
   interoperabilidade com outras tabelas semelhantes (António Fula, 09/12/2026).
3. **Tabela de subtipos.** Um só CSV editável, `maxqda_subtipos.csv`, com a coluna
   `tipologia`. Nas convenções compara-se o texto depois do último ` - ` do título; nos
   avisos, o início do título depois de `Aviso n.º N/AAAA -`. A comparação ignora acentos,
   maiúsculas e o espaço à volta da barra; a expressão mais longa ganha.
4. **Ordem das regras nas convenções.** Marcação manual; `IPT` no título; `Retificação`
   e `Deliberação` pelo tipo publicado (`RECT`, `DELI`); tabela de subtipos; sem sufixo.
   «Sem sufixo» quer dizer tipo publicado sem segmento de subtipo (`CCT`, `AE`, `ACT`) e
   último segmento do título que não fala de alteração, revisão, consolidação,
   retificação ou deliberação; nos restantes casos, sem correspondência, o subtipo fica
   vazio e vai para `Revisao`. `1ª Convenção` e `1ª Convenção A_rever` repetem-se em
   `SubTipo_conv_Reg` (em 2025, `1ª Convenção` também se repetia). `A_rever` aplica-se só
   aos ACT, CCT e AE, onde há dúvida sobre se é primeira convenção. Um acordo de carreira
   (`ACC`) sem sufixo com documento alterado fica com subtipo vazio e vai para `Revisao`
   (António Fula, 09/12/2026).
5. **Subtipos fora das convenções.** Adesões e acórdãos: vazio, sem revisão (não se
   aplica). Portarias: `PE` sem marcador vazio; `PE-ALT` e `PCT-ALT` dão `Alteração` e
   `Revisão Parcial`. Avisos: as categorias de alteração dão `Revisão Parcial` em
   `SubTipo_conv_Reg`, a deliberação dá `Deliberação`, e a cessação `AV-CES` nos dois.
6. **Marcação manual de IPT.** `maxqda_marcacoes_ipt.csv`, com as colunas
   `IDDocumento`, `SubTipo_conv` (só `IPT` é aceite) e `nota`. Uma marcação para um
   documento que não está no registo, que não é convenção ou com ID inválido vai para
   `Revisao` do XLSX A e não é aplicada. Uma marcação com outro valor que não `IPT` é
   ignorada: o subtipo continua a ser decidido pelo título e pelo sufixo, e a marcação
   fica sinalizada em `Revisao` (António Fula, 09/12/2026).
7. **Natureza.** Do âmbito do nome `crl2026`: `P` e `S` dão `Privada`, `A` dá `Pública`.
   Segue 2025, em que as empresas do SPE com contrato de trabalho privado eram `Privada`.
8. **SetorPublicoEmpresarial.** Só quando o nome tem âmbito `S`. O subsetor vem da coluna
   `ambito_subsetor` da lista de siglas (a efectiva da pasta de trabalho ou, sem ela, a do
   pacote), para o primeiro outorgante patronal que lá esteja pelo nome ou, quando a
   grafia do índice difere, pela sigla patronal do nome (só se essa sigla tiver um único
   subsetor). Sem subsetor, fica vazio e vai para `Revisao`. Com âmbito `P` ou `A` fica
   vazio, mesmo que a lista tenha subsetor (caso da TAP, resposta 20). Mantido por António
   Fula a 09/12/2026, por alterações nos procedimentos.
9. **Entidades.** As siglas são lidas do próprio nome do ficheiro e associadas ao lado
   (patronal ou sindical) dos outorgantes que a nomeação escolheu. Uma sigla encurtada
   no nome fica encurtada na variável. Portarias de condições de trabalho e avisos sem
   outorgantes (marcador de tipo no nome) ficam sem entidades e sem revisão.
10. **CAE.** A tabela `maxqda_cae_setores.csv` tem uma linha por descritor de
    `SetoresAtividade`; só contam as linhas com `validado = sim`, e uma linha validada
    sem secção é um descritor não classificante. Todos os descritores do documento têm
    de estar validados; secções diferentes são ambíguas; várias divisões da mesma secção
    deixam `CAE_div` vazio. `CAE_div` é número, como em 2025. O pacote traz a tabela só
    com o cabeçalho: até a equipa a preencher, as três variáveis vão para `Revisao`.
    Quando o índice tiver `CAE` (vazia em 2026, formato por confirmar), aceita-se a
    letra da secção ou a divisão de dois dígitos no início, com a etiqueta da tabela.
11. **Portaria.** Número e ano no Diário da República (`457/2025`, `12-A/2025`), lidos de
    `DocumentosEmVigor` ou do título com a mesma regra da nomeação.
12. **Código e `Doc_base` dos avisos.** Num aviso sobre um acordo do setor público (ACEP,
    ACCE, ACCG), a ausência de código e a referência a um acordo do Diário da República
    não vão para `Revisao`, como no ACEP (decisão 9). Nas restantes tipologias, um
    documento sem código vai para `Revisao`.
13. **Limite de texto (regra).** Um valor de texto com mais de 63 caracteres (fora do
    grupo, do nome e de `TipoSubTipoDoc`) vai para `Revisao`, sem corte. É regra, e não
    só proposta, porque valores longos podem causar problemas com o comprimento dos
    caminhos de ficheiro (António Fula, 09/12/2026; ver também o ADR-0026).
14. **Janela.** O botão **Gerar variáveis MAXQDA (sem rede)** chama
    `variaveis_maxqda.gerar_e_resumir`, a mesma função de `crl-md maxqda-variables`, e
    mostra a pasta e o número de linhas em `Revisao`. Como o comando, inicializa antes a
    pasta de trabalho, para que uma pasta antiga receba as tabelas da equipa em falta
    (em vez de usar sem aviso as do pacote). Qualquer erro chega à janela.
15. **Tabelas gravadas pelo Excel.** As três tabelas leem-se em UTF-8 ou em cp1252 (o
    que o Excel grava em Windows), com o mesmo leitor das siglas
    (`nomeacao.ler_texto_csv`). Uma tabela gravada com `,` como separador é ignorada, com
    uma linha em `Revisao` e um aviso na mensagem final.

## Consequências

1. O gerador pode avançar com estas regras (especificação no issue #47).
2. Fica por decidir a variável regional, sem bloquear o gerador.
3. Os XLSX são escritos no fim de cada nomeação aplicada (`crl-md name --aplicar` e botões
   da janela), mesmo quando o lote fica todo pendente, e nunca numa simulação. Pode ser
   regenerado sem renomear com `crl-md maxqda-variables --workspace PASTA`. Se o XLSX
   estiver aberto no Excel, a nomeação e o catálogo ficam guardados e a mensagem dá o
   comando completo, com a configuração da nomeação que difere da omissão (`--registo`,
   `--siglas`, `--ambitos`, `--esquema`), para que a regeneração dê o mesmo XLSX. A pasta
   de nomeados da janela não entra no comando: só conta para documentos ainda sem nome,
   que nunca entram no XLSX.
4. A nomeação e a regeneração usam caminhos estendidos na inicialização da pasta, na
   leitura do registo, das siglas, dos âmbitos, da tipologia e do catálogo, na
   verificação dos PDF e na escrita. O caminho guardado no registo fica sem prefixo.
5. Os estados em que um PDF tem nome atribuído e a leitura das referências do BTE têm
   uma só definição em `nomeacao.py`, partilhada pela nomeação, pelas comparações e pelo
   gerador.

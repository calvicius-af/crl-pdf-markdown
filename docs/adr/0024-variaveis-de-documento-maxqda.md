# ADR-0024: Variáveis de documento para o MAXQDA

1. Estado: aceite; implementação em curso (issue #47). Tipologia A com as variáveis de
   identificação implementada no issue #48.
2. Datas das decisões: 26/11/2026, 27/11/2026 e 03/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc6, com a implementação do issue #48 (04/12/2026).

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

## Consequências

1. O gerador pode avançar com estas regras (especificação no issue #47).
2. Fica por decidir a variável regional, sem bloquear o gerador.
3. O XLSX A é escrito no fim de cada nomeação aplicada (`crl-md name --aplicar` e botões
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

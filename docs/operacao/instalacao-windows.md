# CRL — instalar e abrir no Windows

Revisto para a versão 0.4.0rc12 (30/12/2026).

## O que receber

Um ficheiro `CRL-VERSAO-windows-x64-offline.exe` fornecido pela equipa, com
número de versão. Contém Python, interface gráfica, bibliotecas e modelos,
incluindo OCR. Não é necessário instalar Python, descarregar modelos ou escrever
comandos. O computador precisa de Windows 10/11 x64; a autorização para executar
o programa e as permissões de instalação devem ser confirmadas na estação do CRL.

## Instalar e converter o primeiro PDF

1. Faça duplo clique no instalador. Escolha uma pasta local onde possa instalar
   e acompanhe a barra de progresso. Se o Windows ou as regras do CRL impedirem
   a execução, contacte o apoio; não precisa de alterar essas regras.
   Se o instalador indicar uma incompatibilidade de pasta, escolha uma pasta
   local sem acentos onde tenha permissão. O instalador verifica isto antes de copiar.
2. Abra o atalho **Abrir CRL**, no ambiente de trabalho ou no menu Iniciar.
3. Na configuração inicial, escolha a pasta de trabalho RNC, os índices Excel,
   os PDFs originais, os PDFs nomeados e o Markdown. Podem estar em locais
   diferentes, incluindo `L:`. As escolhas ficam guardadas para as próximas vezes.
4. Prima **PDF…**, escolha o PDF de teste e prima **Construir Markdown**.
   Para digitalizações, ative **OCR**. Aguarde pela indicação de conclusão.
5. Abra a pasta Markdown escolhida e confira o documento e o relatório do lote.
   Os avisos de revisão não equivalem a falhas de instalação.

Para mudar as pastas, use **Configurar pastas…**. O programa não move documentos
já nomeados quando muda uma pasta; conserva os nomes e localizações registados.
Para recolher documentos novos do BTE é necessária Internet; a conversão de
PDFs existentes usa apenas modelos locais.

As ferramentas de recolha, organização, conferência, entrega e reauditoria estão
no separador **Preparar e conferir**. A área **Atividade** tem deslocamento
vertical; pode ler mensagens anteriores sem a aplicação o levar novamente ao fim.

Na conversão e na reauditoria, a percentagem conta documentos já processados.
Na recolha, conta os registos do índice indicado; na organização, apresenta
separadamente a conferência do catálogo e a aplicação dos nomes. A contagem
e a estimativa recomeçam ao mudar de fase, mantendo o tempo total decorrido.
O PDF que ainda está em curso não recebe uma percentagem inventada. O tempo
decorrido é atualizado enquanto o programa trabalha; o tempo restante é uma
estimativa calculada depois do primeiro documento e pode variar com o tamanho
dos PDFs, o OCR e os controlos de qualidade. Num único PDF, a estimativa pode
permanecer «a calcular» até terminar. As operações sem contagem disponível mantêm
o indicador de atividade e o tempo decorrido.

## Siglas por confirmar

Um documento cuja entidade tem a sigla por confirmar não é organizado nem
convertido. Depois de «Recolher PDFs», abra **Aprovar siglas pendentes…** no
separador «Preparar e conferir»:

1. seleccione uma entidade e confira a sigla sugerida e os documentos que ela
   bloqueia;
2. corrija a sigla se for preciso (só letras sem acentos, algarismos e hífenes,
   até 25 letras e algarismos) e carregue em «Aprovar com esta sigla»;
3. escreva o seu nome em «Responsável» e carregue em «Aplicar decisões e
   organizar».

Cada decisão fica em `0_gestao/vocabularios/decisoes_siglas.csv`, o único
ficheiro de siglas que a equipa escreve. O `siglas.csv` e a
`lista_siglas_efectiva.csv` dessa pasta são gerados pela aplicação a partir da
lista que ela traz e desse diário: não os edite. A versão anterior fica em
`0_gestao/vocabularios/anteriores`, e os PDFs desbloqueados são organizados
logo a seguir. Depois de uma actualização, a aplicação volta a gerar as siglas
da pasta com a lista nova e as decisões já tomadas. Pode depois construir o Markdown.

## Atualizar sem reinstalar

Quando a correção muda só o código da aplicação, recebe dois ficheiros
pequenos em vez do instalador: `CRL-atualizacao-<versão>.zip` e
`Atualizar CRL.cmd`.

1. Feche a aplicação CRL.
2. Guarde os dois ficheiros na mesma pasta (por exemplo, Transferências).
3. Faça duplo clique em `Atualizar CRL.cmd`. A janela indica a instalação
   encontrada e termina com «Atualização aplicada». Não precisa de
   administrador: só muda a pasta da aplicação no seu perfil.
4. Abra a aplicação pelo atalho Abrir CRL. O título mostra a versão nova.

Depois da primeira atualização, as seguintes também podem ser aplicadas na
janela principal, em **Aplicar atualização…** (existe desde a 0.4.0rc4).

Se `Atualizar CRL.cmd` falhar por falta de permissão de escrita, como aconteceu
numa estação com a 0.4.0rc5 a 02/12/2026, use **Aplicar atualização…** na janela e
escolha o ZIP. Se também falhar, guarde o relatório para o apoio. A versão
portátil, sem instalação em C:, está em estudo (issue #41).

A atualização confirma os hashes de todos os ficheiros e recusa-se a avançar se
as bibliotecas instaladas não forem as do ensaio; nesse caso é preciso o
instalador completo. A versão anterior fica guardada ao lado e pode ser reposta
pelo apoio com `python\python.exe -I -m crl_markdown.atualizacao --reverter`,
na pasta da aplicação.

## Pastas de saída com nome longo

As pastas sincronizadas do SharePoint têm nomes longos. A aplicação usa caminhos
estendidos em todas as operações (desde a 0.4.0rc4), mas a sincronização, o
Explorador do Windows e o Office continuam limitados a 260 caracteres. Por isso, a
partir da 0.4.0rc7 os nomes dentro de `_auditoria` são curtos (ADR-0026):

1. mantenha a pasta de saída perto da raiz da biblioteca, com até 139 caracteres,
   ou 124 se for reauditar para uma pasta ao lado;
2. converta para uma pasta de saída nova depois de instalar a 0.4.0rc7: as
   correções e decisões de pastas criadas antes não são lidas; faça o mesmo depois
   de instalar a 0.4.0rc8, a 0.4.0rc9, a 0.4.0rc10 ou a 0.4.0rc11, que mudam a impressão digital da conversão
   (ADR-0029 e ADR-0035);
3. os nomes dos PDF seguem o esquema crl2026 (até 63 caracteres) em pastas sem
   subpastas de âmbito, desde a 0.4.0rc5.

Se aparecer o código `CRL-CAMINHO-LONGO`, escolha uma pasta de saída mais
curta (por exemplo `C:\CRL\texto`) e entregue o relatório ao apoio.

## Se alguma coisa falhar

A mensagem explica o próximo passo. Prima **Guardar relatório para o apoio**,
escolha onde guardar o ZIP e entregue-o ao apoio informático. O relatório contém
versão, erro técnico e registos da operação; pode conter caminhos e nomes dos
documentos. Não inclui os PDFs. Não precisa de ler tracebacks nem alterar
ficheiros do programa. Se `L:` não estiver disponível, confirme no Explorador
que consegue abrir a pasta ou escolha uma origem local.
No instalador, o mesmo botão guarda um relatório TXT da instalação.

## Avisos de segurança e rede

O Windows pode apresentar uma verificação de segurança ou reputação do
SmartScreen/Defender ao descarregar ou executar o instalador e os seus
componentes. A consulta cloud desse mecanismo pertence ao Windows. O instalador
CRL já contém Python, bibliotecas e modelos e não executa pip na estação.
O candidato atual não tem assinatura digital do editor; a adoção institucional
precisa da assinatura/validação de distribuição que o CRL aprove. A assinatura
também não garante a ausência de todos os avisos de reputação.

Se uma política impedir a execução, entregue a mensagem e o relatório ao apoio.
Não é necessário alterar as proteções do Windows para preparar os modelos.
Na conversão instalada, o processo local bloqueia ligações de rede feitas pelas
bibliotecas Python; a recolha de PDFs do BTE é uma operação separada que usa
Internet e está identificada como tal na interface. Ficheiros em pastas de
OneDrive/SharePoint podem precisar de estar disponíveis localmente antes do ensaio
sem Internet.

Referência: [reputação SmartScreen para aplicações Windows](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

Uma atualização é feita pelo instalador oficial da nova versão ou pelo pacote de
atualização da mesma construção (ver acima). As pastas de dados e a configuração
pessoal são conservadas. Nunca substituir scripts isolados ou utilizar um ZIP de
branch como atualização.

## Estado da distribuição

A 0.4.0rc12 é candidata e está sujeita a construção e validação. O instalador e o
pacote de atualização saem do workflow **Instalador Windows completo** (separador
Actions do repositório), nos artefactos `instalador-windows-candidato` e
`pacote-atualizacao`, guardados durante 30 dias. A aceitação na estação está no
[issue #37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37).
Só uma versão com a ficha de aceitação preenchida deve ser entregue
como distribuição oficial. O instalador instala para o utilizador atual e não
pede privilégios de administrador; isso não confirma as permissões ou políticas
efetivas de uma estação CRL.

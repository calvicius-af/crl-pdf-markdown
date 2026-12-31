# CRL: instalar e abrir no macOS

Revisto para a versão 0.4.0rc14 (31/12/2026).

A versão macOS é a alternativa à estação Windows enquanto esta não estiver
operacional ([ADR-0034](../adr/0034-aplicacao-macos.md),
[ADR-0039](../adr/0039-uma-so-aplicacao-no-mac.md)). O código é o mesmo da
versão Windows com o mesmo número.

## O que é preciso

1. Um Mac com processador Apple (M1 ou posterior) e macOS 14 ou posterior.
2. 6 GB livres durante a instalação; a aplicação ocupa cerca de 2,5 GB.
3. Internet durante a instalação, para descarregar o Python, as bibliotecas e os
   modelos (cerca de 1 GB). Depois, a conversão funciona sem rede.

Não é preciso administrador nem ter Python instalado. O instalador não altera o
Python do sistema ou do Homebrew.

## Instalar

1. Descompacte `CRL-VERSAO-macos-arm64.zip`. A pasta e o instalador têm o
   número da versão no nome.
2. Feche a CRL, se estiver aberta, e faça duplo clique em `Instalar CRL VERSAO.command`. Abre-se uma janela do
   Terminal com seis etapas.
3. No fim, o Finder mostra **CRL** na pasta Aplicações do seu utilizador
   (`~/Applications`). Pode arrastá-la para a Dock: o nome
   e o sítio não mudam nas versões seguintes.
4. Se houver versões anteriores com o número no nome (**CRL 0.4.0rc12**, por exemplo),
   o instalador mostra a lista e pergunta se as move para o Lixo. Sem essa resposta,
   ficam onde estavam.

Se já houver uma versão CRL com as mesmas bibliotecas, o instalador aproveita-a: não
descarrega nada e demora poucos minutos.

Se o macOS recusar abrir o instalador, por vir da Internet e não ter assinatura
da Apple, abra o Terminal, escreva `bash` e um espaço, arraste o ficheiro
`Instalar CRL VERSAO.command` para a janela e prima Enter.

A última etapa converte um PDF de teste, com e sem OCR (reconhecimento de texto em
imagens), com a rede bloqueada. Se falhar, nada fica instalado e a janela indica o
registo a guardar, em `~/Library/Logs/CRL-PDF-Markdown`.

## Usar

1. Abra **CRL**. A primeira abertura pode demorar cerca de um minuto.
2. Na configuração inicial, escolha as cinco pastas. Se o macOS pedir autorização
   para aceder a Documentos ou a um disco externo, escolha Permitir.
3. Prima **Usar PDF de teste incluído** e **Construir Markdown** para uma primeira
   experiência. Para o trabalho real, siga o
   [guia de utilização](guia-utilizacao.md), que é igual nos dois sistemas.

Comece com uma pasta de saída nova: não continue no Mac uma pasta de saída criada
por uma versão anterior à 0.4.0rc11, porque a aplicação trata-a como outra conversão.
Para aproveitar um lote já convertido, escolha essa pasta e use **Reauditar lote**: as
regras novas aplicam-se à extração guardada, numa pasta ao lado, em poucos minutos. As
aprovações e correções cujo texto não mudou passam para a pasta nova.

Na lista de aplicações abertas pode aparecer o nome Python em vez de CRL. A versão
em uso está sempre no título e no topo da janela. Ao abrir, a atividade indica a data
da última atualização e o que mudou.

## Usar no Terminal

O mesmo programa tem um comando para lotes grandes:

```bash
CRL=~/Applications/CRL.app/Contents
"$CRL/MacOS/crl-md" convert PASTA_DOS_PDF --out PASTA_DE_SAIDA \
  --models "$CRL/Resources/python/recursos/modelos" --offline
```

## Atualizar, repetir ou remover

1. Para atualizar, guarde `CRL-atualizacao-VERSAO.zip` (cerca de 1 MB), abra a CRL e
   prima **Aplicar atualização…**. A aplicação fecha e volta a abrir na versão nova, no
   mesmo sítio. Se o Safari já tiver descompactado o ZIP, escolha o ficheiro
   `atualizacao.json` dessa pasta. Os documentos e as definições não mudam.
2. Se a versão nova precisar de outras bibliotecas, a aplicação avisa e não altera
   nada. Nesse caso, use o instalador completo, que pergunta antes de substituir.
3. Para voltar à versão anterior, feche a aplicação e execute no Terminal:

   ```bash
   ~/Applications/CRL.app/Contents/Resources/python/bin/python3 -I -X utf8 -B \
     -m crl_markdown.atualizacao --reverter
   ```

4. Para remover, arraste **CRL** para o Lixo. As definições pessoais ficam em
   `~/.local/share/CRL-PDF-Markdown`.

## Opções do instalador

No Terminal, `bash "Instalar CRL VERSAO.command"` aceita:

1. `--destino PASTA`: instalar noutra pasta.
2. `--modelos PASTA`: copiar modelos já descarregados, depois de confirmar os hashes.
3. `--substituir`: substituir a aplicação instalada sem perguntar.

## Estado

É uma versão candidata. A verificação automática instala a aplicação num Mac do
GitHub, converte o PDF de teste e abre a janela (workflow **Instalador macOS**). O
percurso completo, com revisão, aprovação e entrega de PDF sintéticos, passou num Mac
mini e no Mac do GitHub em 30/12/2026 (0.4.0rc13). O António instalou a 0.4.0rc13 em
31/12/2026, com passagem das versões antigas para o Lixo.
A importação no MAXQDA e a conferência
com documentos reais continuam no
[issue #37](https://github.com/calvicius-af/crl-pdf-markdown/issues/37).

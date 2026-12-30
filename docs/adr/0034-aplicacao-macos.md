# ADR-0034: Aplicação macOS autónoma como alternativa à estação Windows

1. Estado: proposto. O ponto 1 da decisão, no nome da aplicação, e a consequência 2
   foram alterados pelo [ADR-0039](0039-uma-so-aplicacao-no-mac.md).
2. Data: 29/12/2026.
3. Revisto para a versão 0.4.0rc13.

## Contexto

A rc8 deu erros na estação Windows, com causa por confirmar (hipótese: permissões da
máquina), e aproxima-se o prazo de entrega dos documentos. O António pediu a
29/12/2026 uma alternativa instalável em macOS, onde tem mais liberdade operacional.
O código já corria em macOS para desenvolvimento, mas sem instalador.

## Decisão

1. A aplicação instala-se como `CRL <versão>.app` em `~/Applications`, sem
   administrador, com Python, bibliotecas e modelos dentro do pacote. O número da
   versão faz parte do nome do ZIP, do instalador e da aplicação.
2. O ZIP é pequeno e o instalador descarrega o resto. O Python e as bibliotecas são
   conferidos por hash. Os modelos vêm da revisão fixada pelo Docling e ficam com
   manifesto de hashes.
3. As versões das bibliotecas são as do pacote Windows, para os resultados serem
   comparáveis (`requirements/offline-macos-arm64-py313.txt`).
4. O Python é o 3.13.9 do projeto python-build-standalone: é a versão mais recente
   com Tk 8.6 que não tem as regressões do 3.13.10. As versões seguintes trazem o
   Tk 9.0, com o qual a interface não foi ensaiada.
5. O instalador não exige alterações ao código da aplicação. A organização interna do pacote segue a que
   `crl_markdown.desktop` e `crl_markdown.release_check` já esperam.
6. A instalação só ocupa o nome final depois de o ensaio de conversão passar.

## Alternativas

1. Imagem DMG com tudo incluído: ocupa mais de 1 GB e, sem assinatura e notarização
   da Apple (conta de programador paga), o macOS bloqueia-a depois de descarregada.
2. Ambiente virtual com o Python do Homebrew: deixa de funcionar quando o Homebrew
   muda a versão, e o Tk é um pacote separado.

## Consequências

1. A instalação precisa de Internet e só serve Macs com processador Apple.
2. **Aplicar atualização…** continua a ser só para Windows; no macOS instala-se a
   versão nova ao lado da anterior.
3. Mudar as bibliotecas exige atualizar as listas dos dois sistemas; um teste falha
   se divergirem.

## Aplicação

`packaging/macos/`, `scripts/preparar_macos.py`, `.github/workflows/macos-installer.yml`,
`tests/test_instalador_macos.py`,
[instalar no macOS](../operacao/instalacao-macos.md).

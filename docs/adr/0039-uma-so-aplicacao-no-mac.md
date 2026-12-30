# ADR-0039: Uma só aplicação no Mac, atualizada por dentro

1. Estado: aceite na orientação (30/12/2026); a forma de a cumprir está proposta.
2. Data: 30/12/2026.
3. Revisto para a versão 0.4.0rc13.
4. Altera o [ADR-0034](0034-aplicacao-macos.md): nome da aplicação e atualização.

## Contexto

No Mac, cada versão ficava ao lado da anterior, com o número no nome. Ao fim de poucos
dias havia várias ligações quase iguais na pesquisa do sistema. O António pediu a
30/12/2026 o que a versão Windows já fazia: a mesma aplicação, com a mesma ligação,
atualizada por um ZIP pequeno, e que se perceba a evolução ao abrir.

## Decisão

1. A aplicação chama-se sempre `CRL.app`. A versão aparece no título, no topo da janela,
   na atividade ao abrir e nas informações do Finder.
2. **Aplicar atualização…** funciona no macOS com o mesmo `CRL-atualizacao-VERSAO.zip` do
   Windows. A aplicação fecha e volta a abrir no mesmo sítio.
3. O pacote só se aplica se as bibliotecas instaladas forem as ensaiadas. Se a troca
   falhar, fica a versão que estava. A versão anterior guarda-se e pode ser reposta.
4. O arranque e as informações do pacote macOS são escritos por `crl_markdown.macos_app`,
   que vai em cada atualização. Assim, uma atualização pode corrigir também o arranque.
5. O instalador completo aproveita uma instalação intacta com as mesmas bibliotecas, sem
   descargas. As versões antigas só vão para o Lixo com autorização expressa.
6. A montagem faz-se numa pasta que o macOS não indexa, para não criar ligações a mais.
7. O ícone é o logótipo da equipa, redesenhado a partir da imagem dada pelo António
   (`scripts/gerar_icones.py`), porque o original tem só 124 por 96 píxeis. No Windows
   aparece nas janelas, nos atalhos e no instalador.

## Alternativas

1. Atualização automática pela Internet: exige um sítio de publicação e contacto com a
   rede sem ação de quem usa. Fica de fora.
2. Conservar as versões lado a lado: facilita comparar versões, mas foi o que gerou a
   confusão. A reposição da versão anterior cobre a necessidade de recuo.

## Consequências

1. A passagem para a aplicação única faz-se uma vez, com o instalador da 0.4.0rc13. As
   versões até à 0.4.0rc12 não sabem aplicar o ZIP pequeno no Mac.
2. Quando mudarem as bibliotecas, é preciso o instalador completo.
3. A aplicação não tem assinatura da Apple, pelo que trocar ficheiros dentro do pacote
   não invalida nenhuma assinatura.

## Aplicação

`src/crl_markdown/macos_app.py`, `atualizacao.py`, `novidades.py`, `packaging/macos/`,
`scripts/preparar_macos.py`, `tests/test_atualizacao.py`, `tests/test_instalador_macos.py`,
[instalar no macOS](../operacao/instalacao-macos.md).

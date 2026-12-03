# ADR-0024: Variáveis de documento para o MAXQDA

1. Estado: aceite; implementação por fazer (issue #47).
2. Datas das decisões: 26/11/2026, 27/11/2026 e 03/12/2026 (António Fula).
3. Revisto para a versão 0.4.0rc6.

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

## Consequências

1. O gerador pode avançar com estas regras (especificação no issue #47).
2. Fica por decidir a variável regional, sem bloquear o gerador.

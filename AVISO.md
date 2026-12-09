# AVISO: ramo experimental, NÃO INTEGRAR em main

Este ramo (`experiencia/RADICAL-enxuto-NAO-INTEGRAR`) é uma experiência pedida
pelo António a 09/12/2026: o que fica se se apagar uma grande parte do código e
a conversão tiver de cumprir a mesma função? O que atrasa sem acrescentar valor?

Não deve ser integrado em main sem:

1. o teste de aceitação `tests/test_enxuto_aceitacao.py` a passar num corpus
   real maior (pelo menos um BTE completo), com a referência feita em main;
2. um ensaio numa estação CRL em Windows, com tempos medidos antes e depois;
3. uma decisão explícita, registada em ADR, sobre cada funcionalidade retirada
   (lista em [docs/experiencias/enxuto-2026-12-09.md](docs/experiencias/enxuto-2026-12-09.md)).

Há duas partes de natureza diferente, que podem ser separadas:

1. **Aceleração da auditoria** (commit «Auditoria: dedupe_chars quase linear e
   PDF interpretado uma só vez»): o resultado é igual ao de main no corpus de
   ensaio. É a candidata natural a um PR próprio, pequeno.
2. **Corte radical de funcionalidades** (commit «Experiência radical: retirar
   …»): retira a conferência humana, as correções, a reauditoria, as comparações
   e a atualização. Perde funções que estão em uso. Serve para medir e discutir,
   não para entregar.

A documentação em `docs/` não foi revista neste ramo e descreve main (0.4.0rc6).

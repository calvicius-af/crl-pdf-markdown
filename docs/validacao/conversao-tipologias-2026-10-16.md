# Ensaio offline das novas tipologias — 16/10/2026

> Registo histórico de 16/10/2026, conservado como foi escrito. Não foi revisto para a versão 0.4.0rc7; o estado atual está no [índice da documentação](../README.md) e nos [registos de decisão](../adr/README.md).

Quatro PDFs reais convertidos com Docling local. A auditoria final foi reaplicada à extração em cache com hashes verificados.

| Documento                                                   | Perfil                         | Resultado | Cobertura |
| ----------------------------------------------------------- | ------------------------------ | --------- | --------: |
| 2026_BTE_04_APU_039_ACEP-ALT_ACEP53-2016_MunicipioF-SINTAP  | Padrão, com articulado         | review    | 99.98%    |
| 2026_BTE_15_APU_155_ACCE-ALT_ACCE57-2025_Entidades-SIM      | Padrão, com articulado         | passed    | 100.00%   |
| 2026_BTE_24_APU_270_ACEP-DELI_ACEP50-2022_MunicipioC-SINTAP | deliberacao_comissao_paritaria | passed    | 100.00%   |
| 2026_BTE_27_CES-VIG_331_25859_APAT-FETESE                   | cessacao_vigencia              | passed    | 100.00%   |

Falhas: **0**. Bloqueados: **0**. Três documentos sem alertas automáticos e uma alteração ACEP com aviso estrutural.

O aviso remanescente refere quatro artigos/cláusulas sem corpo reconhecido, incluindo um comando de eliminação. A aprovação do texto exige a conferência habitual; a organização documental não a substitui.

As saídas e caches deste ensaio foram criadas numa pasta temporária. A evidência persistente de organização, hashes, tipologias e relações está em [tipologias-2026-10-16.json](tipologias-2026-10-16.json).

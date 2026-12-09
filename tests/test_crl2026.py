"""Esquema de nomes crl2026 (README de organização das pastas, secções 4.1, 4.7 e 4.8)."""

import pytest

from crl_markdown import metadados, nomeacao
from crl_markdown.naming import execute_records, key
from crl_markdown.workspace import initialize
from tests.test_rnc import _registry_for_naming


@pytest.mark.parametrize("codigo, esperado", [
    ("27251", "027251"),
    ("ACEP1-2026", "EP001-2026"),
    ("ACEP53-2016", "EP053-2016"),
    ("ACCE57-2025", "CE057-2025"),
    ("ACCG1-2009", "CG001-2009"),
    ("DOC12-2026", "DOC12-2026"),
])
def test_obra(codigo, esperado):
    assert nomeacao.obra(codigo) == esperado


def test_versao_abrangida_vem_da_cadeia_do_indice_e_usa_a_mais_recente():
    entrada = {"altera": "CCT.20240611.252/2024; CCT-ALT.20250429.193/2025",
               "em_vigor": "BTE 16, 29/04/2025, pág. 42 (12/2020)"}
    assert nomeacao.versoes_abrangidas(entrada) == [(193, 2025), (252, 2024)]
    # Sem cadeia, a referência entre parênteses do «em vigor».
    assert nomeacao.versoes_abrangidas({"em_vigor": "BTE 16, pág. 42 (193/2025) Portaria n.º 457/2025/1"}) \
        == [(193, 2025)]
    # Um número de acordo no Diário da República não é referência da DGCP.
    assert nomeacao.versoes_abrangidas({"altera": "Acordo Coletivo de Trabalho n.º 53/2016"}) == []


@pytest.mark.parametrize("familia, tipo, leva", [
    ("extensao", "PE", True), ("adesao", "ADESAO", True),
    ("convencao", "CCT-ALT-RECT", True), ("convencao", "AE-DELI", True),
    ("convencao", "CCT-ALT", False), ("convencao", "CCT", False), ("cessacao", "CES-VIG", False),
])
def test_quem_leva_versao_abrangida(familia, tipo, leva):
    assert nomeacao.leva_versao(familia, tipo) is leva


@pytest.mark.parametrize("tipo, consolidado, esperado", [
    ("CCT", False, "C"), ("AE-ALT", True, "C"), ("CCT-ALT", False, "P"), ("PE", False, ""),
])
def test_completa_ou_parcial(tipo, consolidado, esperado):
    familia = "extensao" if tipo == "PE" else "convencao"
    entrada = {"tipo": tipo, "tipo_documental": tipo, "familia": familia, "texto_consolidado": consolidado}
    assert nomeacao.completa_ou_parcial(entrada) == esperado


def test_esquema_do_nome():
    assert nomeacao.esquema_do_nome("2026_31_P_C_377_027251_ACRAL-CESP") == "crl2026"
    assert nomeacao.esquema_do_nome("2026_BTE_31_PRI_377_CCT_27251_ACRAL-CESP+3") == "anterior"
    assert metadados.chave_ficheiro("2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB") == "2026_01_P_E_001"
    assert metadados.chave_ficheiro("2026_BTE_31_PRI_377_CCT_27251_ACRAL-CESP+3") == ""


def test_nome_atribuido_noutro_esquema_e_conservado(tmp_path):
    records = _registry_for_naming(tmp_path)
    root = initialize(tmp_path / "RNC")
    table = {key(s): s for s in ["ACRAL", "CESP", "STRUP"]}
    first = execute_records(records, root, table, {}, apply=True, scheme="adr0022")
    old = first[0]["nome"]
    assert nomeacao.esquema_do_nome(old) == "anterior"
    again = execute_records(records, root, table, {}, apply=True)
    assert again[0]["estado"] == "nomeado"
    assert again[0]["nome"] == old
    assert nomeacao.esquema_do_nome(again[0]["nome_proposto"]) == "crl2026"
    assert any("noutro esquema" in aviso for aviso in again[0]["avisos"])
    assert [p.stem for p in (root / "1_fontes/irct").rglob("*.pdf")] == [old]


def test_nome_crl2026_respeita_o_limite_do_maxqda():
    entrada = {"ano": 2026, "num_bte": 3, "id_dgert": "34/2026", "tipo": "ADESAO", "familia": "adesao",
               "tipo_documental": "ADESAO", "cod_irct_base": "27251",
               "altera": "CCT.20250429.193/2025",
               "outorgantes": "Associação Muito Comprida de Empresas do Norte; Sindicato Também Muito Comprido",
               "titulo": "Acordo de adesão"}
    tabela = {key("Associação Muito Comprida de Empresas do Norte"): "A" * 25,
              key("Sindicato Também Muito Comprido"): "S" * 25}
    nome, avisos = nomeacao.nome_documento(entrada, tabela=tabela, vocabulario_ambito={}, scheme="crl2026")
    assert nome.startswith("2026_03_P_D_034_027251_193-2025_")
    assert len(nome) <= nomeacao.MAX_NOME
    assert any("encurtados" in a for a in avisos)

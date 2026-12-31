"""Pastas de comparação e regras de forma. O percurso completo está em
`test_comparacoes_aceitacao.py`."""

import csv

import pytest

from crl_markdown import comparacoes, diacronia
from crl_markdown.recolha import Registo, sha256_ficheiro
from crl_markdown.workspace import initialize


@pytest.mark.parametrize("anterior,novo", [
    ("1- O respectivo trabalhador", "1-O respetivo trabalhador"),
    ("a) Efectuar inspecções; b) Acto", "a)Efetuar inspeções. b)Ato"),
    ("trabalho nocturno do sector", "trabalho noturno do setor"),
    ("declaração me- dica", "declaração médica"),
    ("recusar -se a cumprir", "recusar-se a cumprir"),
    ("Almoço ........ 12,00 €", "– Almoço 12,00 €"),
])
def test_formal_key_ignores_spelling_spacing_and_layout(anterior, novo):
    assert diacronia.chave_formal(anterior) == diacronia.chave_formal(novo)


@pytest.mark.parametrize("anterior,novo", [
    ("valor de 4,29 €", "valor de 4,42 €"),
    ("valor de 42,9 €", "valor de 4,29 €"),
    ("no número 6 da cláusula", "no número 7 da cláusula"),
    ("contacto pessoal", "acto pessoal"),
    ("os montantes a pagar", "os montantes apagar"),
])
def test_formal_key_keeps_values_and_words(anterior, novo):
    assert diacronia.chave_formal(anterior) != diacronia.chave_formal(novo)


def test_index_reference_is_described_and_partial_alteration_is_flagged():
    texto, aviso = comparacoes.descrever_referencias("ACT.20241108.484/2024")
    assert texto == "ACT 484/2024, publicado a 08/11/2024 (ACT.20241108.484/2024)"
    assert aviso == ""
    texto, aviso = comparacoes.descrever_referencias(
        "ACT-ALT.20220509.104/2022; ACT-ALT.20250408.144/2025")
    assert "ACT-ALT 144/2025, publicado a 08/04/2025" in texto
    assert aviso.startswith("Alteração: se não trouxer o texto consolidado")
    assert comparacoes.descrever_referencias("")[1].startswith("Índice sem referência")


def _entrada(chave, titulo, nome=None, caminho=None, altera="CCT.20231229.511/2023"):
    entrada = {"chave": chave, "ano": 2026, "num_bte": 1, "id_dgert": chave.split("/")[-1] + "/2026",
               "tipo": "CCT", "familia": "convencao", "cod_irct": "27204",
               "titulo": titulo, "altera": altera}
    if nome:
        entrada["nomeacao"] = {"estado": "nomeado", "nome": nome, "caminho": str(caminho),
                               "sha256": sha256_ficheiro(caminho)}
    return entrada


@pytest.fixture
def workspace(tmp_path):
    root = initialize(tmp_path / "RNC_Dados_2026")
    nome = "2026_01_P_C_041_027204_ACAP-SINDEL"
    pdf = root / "1_fontes/irct/convencoes" / (nome + ".pdf")
    pdf.write_bytes(b"%PDF actual")
    entradas = [
        _entrada("2026/1/41", "Contrato coletivo entre a ACAP e o SINDEL - Revisão global.", nome, pdf),
        _entrada("2026/1/42", "Contrato coletivo entre a X e o Y - Revisão Global."),
        _entrada("2026/1/43", "Contrato coletivo entre a X e o Y - Alteração salarial e outras."),
    ]
    Registo(root / "0_gestao/catalogo/registo_bte.jsonl", {e["chave"]: e for e in entradas}).guardar()
    equipa = root / "3_analise/comparacoes/053_BTE_05_2026_ACAP_SINDEL"
    equipa.mkdir(parents=True)
    (equipa / "ACAP_SINDEL_2023.pdf").write_bytes(b"da equipa")
    return root, nome


def _pendentes(root):
    with (root / "3_analise/comparacoes/pendentes.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def test_prepare_simulates_then_creates_folder_copy_and_pending_list(workspace):
    root, nome = workspace
    linhas = comparacoes.preparar(root)
    assert [linha["estado"] for linha in linhas] == ["a_criar", "por_nomear"]
    assert not (root / "3_analise/comparacoes" / nome).exists()
    assert not (root / "3_analise/comparacoes/pendentes.csv").exists()

    comparacoes.preparar(root, aplicar=True)
    pasta = root / "3_analise/comparacoes" / nome
    assert (pasta / (nome + ".pdf")).read_bytes() == b"%PDF actual"
    linhas = _pendentes(root)
    assert [(linha["pasta"], linha["estado"]) for linha in linhas] == [(nome, "sem_anterior"), ("", "por_nomear")]
    assert linhas[0]["versao_anterior_indice"].startswith("CCT 511/2023, publicado a 29/12/2023")
    # a pasta criada pela equipa com outro nome fica como estava
    equipa = root / "3_analise/comparacoes/053_BTE_05_2026_ACAP_SINDEL"
    assert [p.name for p in equipa.iterdir()] == ["ACAP_SINDEL_2023.pdf"]


def test_prepare_never_replaces_a_different_pdf(workspace):
    root, nome = workspace
    pasta = root / "3_analise/comparacoes" / nome
    pasta.mkdir(parents=True)
    (pasta / (nome + ".pdf")).write_bytes(b"outro")
    assert comparacoes.preparar(root, aplicar=True)[0]["estado"] == "sem_pdf_actual"
    assert (pasta / (nome + ".pdf")).read_bytes() == b"outro"

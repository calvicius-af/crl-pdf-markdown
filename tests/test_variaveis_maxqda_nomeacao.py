"""XLSX de variáveis MAXQDA a partir da nomeação real.

A nomeação decide se um nome atribuído pode ser exportado (nome proposto igual ao
atribuído, PDF de origem e de destino com o SHA-256 registado, nomes únicos). O
gerador só lê essa decisão, na nomeação aplicada e em `crl-md maxqda-variables`.
"""

from pathlib import Path

import pytest
from openpyxl import load_workbook

from crl_markdown import nomeacao, variaveis_maxqda
from crl_markdown.naming import execute_records
from crl_markdown.recolha import Registo, sha256_ficheiro
from crl_markdown.workspace import initialize
from tests.test_variaveis_maxqda import _cae_validada, _documentos  # noqa: F401 (fixture)


def _nomear(tmp_path, seqs=(49, 61, 1)):
    pasta = initialize(tmp_path / "RNC")
    origem = tmp_path / "recolha"
    origem.mkdir()
    entradas = {}
    for entrada, _ in _documentos(*seqs):
        pdf = origem / entrada["ficheiro"]
        pdf.write_bytes(b"%PDF-1.4\n" + entrada["chave"].encode())
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}
        entradas[entrada["chave"]] = entrada
    registo_path = pasta / "0_gestao/catalogo/registo_bte.jsonl"
    registo = Registo(registo_path, entradas)
    tabela = nomeacao.tabela_de_siglas(equipa=pasta / "0_gestao/vocabularios/siglas.csv")
    execute_records(registo, pasta, tabela, apply=True, accept_warnings=True)
    return pasta, registo_path, tabela


def _xlsx(pasta):
    livro = load_workbook(pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS["A"])
    linhas = [[c.value for c in r] for r in livro["Variaveis"].iter_rows(min_row=2)]
    revisao = [[c.value for c in r] for r in livro["Revisao"].iter_rows(min_row=2)]
    return linhas, revisao


def test_regeneracao_respeita_o_conflito_que_a_nomeacao_encontrou(tmp_path):
    pasta, registo_path, tabela = _nomear(tmp_path)
    registo = Registo.carregar(registo_path)
    entrada = next(e for e in registo.entradas.values() if e["id_dgert"] == "49/2026")
    entrada["id_dgert"] = "55/2026"  # o nome atribuído (SEQ 049) deixa de corresponder ao índice
    registo.guardar()
    resultados = execute_records(Registo.carregar(registo_path), pasta, tabela, apply=True)
    assert next(r for r in resultados if r["chave"] == entrada["chave"])["estado"] == "por_confirmar"
    automatica = _xlsx(pasta)
    assert [r[5] for r in automatica[0]] == ["61/2026"]
    assert [r[3] for r in automatica[1]] == ["55/2026"]
    variaveis_maxqda.regenerar(pasta)
    assert _xlsx(pasta) == automatica  # a mesma decisão nos dois percursos


def test_pdf_ilegivel_fora_da_tipologia_a_nao_bloqueia_o_xlsx(tmp_path, monkeypatch):
    pasta, _, _ = _nomear(tmp_path)
    original = sha256_ficheiro
    portaria = "_E_001_"

    def falha(caminho):
        if portaria in Path(caminho).name:
            raise PermissionError("PDF bloqueado")
        return original(caminho)

    import crl_markdown.naming as naming
    import crl_markdown.recolha as recolha
    monkeypatch.setattr(naming, "sha256_ficheiro", falha)
    monkeypatch.setattr(recolha, "sha256_ficheiro", falha)
    variaveis_maxqda.regenerar(pasta)
    linhas, revisao = _xlsx(pasta)
    assert sorted(r[5] for r in linhas) == ["49/2026", "61/2026"] and revisao == []


def _xlsx_regenerado(pasta):
    variaveis_maxqda.regenerar(pasta)
    return _xlsx(pasta)


def _pdf(pasta, seq):
    return next((pasta / "1_fontes/irct").rglob(f"*_{seq:03d}_*.pdf"))


def test_nomes_verificados_entram_e_a_regeneracao_da_o_mesmo(tmp_path):
    pasta, _, _ = _nomear(tmp_path)
    automatica = _xlsx(pasta)
    assert sorted(r[5] for r in automatica[0]) == ["49/2026", "61/2026"] and automatica[1] == []
    assert _xlsx_regenerado(pasta) == automatica


@pytest.mark.parametrize("alteracao", ["apagado", "substituido", "outro.pdf", "nome.txt", "pasta"])
def test_pdf_do_nome_que_a_nomeacao_rejeita_vai_para_revisao(tmp_path, alteracao):
    pasta, registo_path, _ = _nomear(tmp_path)
    pdf = _pdf(pasta, 49)
    registo = Registo.carregar(registo_path)
    entrada = next(e for e in registo.entradas.values() if e["id_dgert"] == "49/2026")
    Path(entrada["descarga"]["caminho"]).unlink()  # só resta a cópia nomeada
    if alteracao == "substituido":
        pdf.write_bytes(b"%PDF-1.4\noutro\n")
    else:
        pdf.unlink()
    if alteracao in {"outro.pdf", "nome.txt"}:
        falso = pdf.with_name(alteracao)
        falso.write_bytes(b"%PDF-1.4\n")
        entrada["nomeacao"]["caminho"] = str(falso)
    elif alteracao == "pasta":
        pdf.mkdir()
    registo.guardar()
    linhas, revisao = _xlsx_regenerado(pasta)
    assert [r[5] for r in linhas] == ["61/2026"]
    assert [(r[3], r[4]) for r in revisao] == [("49/2026", "Nome do documento")]
    assert revisao[0][5].startswith("nomeação por_confirmar")


def test_regeneracao_le_entradas_com_caminho_longo(tmp_path, monkeypatch):
    import crl_markdown.naming as naming

    pasta, _, _ = _nomear(tmp_path)
    pedidos = []
    original = naming.longpath

    def registar(caminho):
        pedidos.append(Path(caminho).name)
        return original(caminho)

    monkeypatch.setattr(naming, "longpath", registar)
    variaveis_maxqda.regenerar(pasta)
    assert {"registo_bte.jsonl", "siglas.csv", "empregadores_ambito.csv",
            "tipologias_documentais.json"} <= set(pedidos)


def test_xlsx_bloqueado_nao_impede_o_catalogo_e_a_mensagem_traz_o_comando(tmp_path, monkeypatch):
    pasta, registo_path, tabela = _nomear(tmp_path)
    registo = Registo.carregar(registo_path)
    outro = tmp_path / "outro_registo.jsonl"
    registo.caminho = outro
    (pasta / "0_gestao/catalogo/catalogo_irct_2026.csv").unlink()

    def bloqueado(*_args, **_kwargs):
        raise PermissionError("ficheiro aberto no Excel")

    monkeypatch.setattr(variaveis_maxqda, "escrever", bloqueado)
    with pytest.raises(OSError) as erro:
        execute_records(registo, pasta, tabela, apply=True)
    assert (pasta / "0_gestao/catalogo/catalogo_irct_2026.csv").is_file()
    assert f'crl-md maxqda-variables --workspace "{pasta}" --registo "{outro}"' in str(erro.value)


def test_familias_fora_do_lote_continuam_verificadas(tmp_path):
    pasta, registo_path, tabela = _nomear(tmp_path)
    registo = Registo.carregar(registo_path)
    execute_records(registo, pasta, tabela, apply=True, families={"extensao"})
    assert sorted(r[5] for r in _xlsx(pasta)[0]) == ["49/2026", "61/2026"]

"""Aceitação do issue #45 pelos comandos reais: `name --aplicar` e `maxqda-variables`.

O acordo coletivo de carreiras gerais (ACCG) tem a OBRA `CG` + número do acordo
com 3 dígitos + ano (ADR-0023, decisão de 03/12/2026) e, no XLSX do MAXQDA, as
mesmas variáveis dos acordos coletivos de carreira especial (ACCE): o acordo
publicado fica na tipologia A com `Tipo_conv` ACC; o aviso de alteração fica na
tipologia D, como o aviso real de ACCE. O código DGERT fica vazio sem ir para
`Revisao`, porque estes acordos são depositados na DGAEP (ADR-0024).

O índice de 2026 não tem nenhum ACCG. Os documentos de teste partem do aviso
real de alteração de um ACCE (155/2026) e trocam só o que identifica o acordo.
O número 1/2009 é uma hipótese de trabalho (o ACCG publicado no Diário da
República em 2009); o teste com o documento real fica para quando o índice o trouxer.
"""

import copy
from pathlib import Path

import pytest
from openpyxl import load_workbook

from crl_markdown import tipologias, variaveis_maxqda
from crl_markdown.cli import main
from crl_markdown.recolha import Registo, ler_indice, sha256_ficheiro
from crl_markdown.workspace import initialize
from tests.test_variaveis_maxqda import _cae_validada  # noqa: F401 (fixture)

RAIZ = Path(__file__).resolve().parents[1]
CAMPOS_CLASSIFICADOS = set(tipologias.CAMPOS) - {"familia_origem"}

AVISO_ALTERACAO = {
    "id_dgert": "155/2026",
    "tipo": "AVISO",
    "titulo": ("Aviso n.º 5/2026 - Alteração ao Acordo coletivo de trabalho n.º 1/2009, "
               "acordo coletivo de carreiras gerais, entre os empregadores públicos e a "
               "Federação de Sindicatos da Administração Pública - FESAP."),
    "altera": "Acordo Colectivo de Trabalho n.º 1/2009",
    "em_vigor": "Acordo coletivo de trabalho n.º 1/2009, Diário da República, 2.ª série",
}
ACORDO_PUBLICADO = {
    "id_dgert": "156/2026",
    "tipo": "ACCG",
    "titulo": ("Acordo coletivo de trabalho n.º 1/2009 - Acordo coletivo de carreiras gerais "
               "entre os empregadores públicos e a FESAP."),
    "altera": "",
    "em_vigor": "",
}


def _base_real():
    entradas = ler_indice(RAIZ / "docs/BTE_2026_01_10_CRL_b.xlsx")
    return next(e for e in entradas if e["id_dgert"] == "155/2026")


def _como_no_indice(**campos):
    """A linha do índice antes da classificação, com os campos do ACCG."""
    entrada = {k: v for k, v in copy.deepcopy(_base_real()).items() if k not in CAMPOS_CLASSIFICADOS}
    entrada.update(campos, familia_origem=None)
    entrada["ficheiro"] = f"{entrada['id_dgert'].replace('/', '-')}.pdf"
    entrada["chave"] = f"2026/15/{entrada['ficheiro']}"
    entrada.update(tipologias.classificar(entrada))  # o que `ler_indice` faz a cada linha
    return entrada


def _pasta(tmp_path, *linhas):
    pasta = initialize(tmp_path / "RNC")
    origem = tmp_path / "recolha"
    origem.mkdir()
    entradas = {}
    for campos in linhas:
        entrada = _como_no_indice(**campos)
        pdf = origem / entrada["ficheiro"]
        pdf.write_bytes(b"%PDF-1.4\n" + entrada["id_dgert"].encode())
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}
        entradas[entrada["chave"]] = entrada
    Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", entradas).guardar()
    return pasta


def _nomes(pasta):
    registo = Registo.carregar(pasta / "0_gestao/catalogo/registo_bte.jsonl")
    return {e["id_dgert"]: e.get("nomeacao", {}).get("nome") for e in registo.entradas.values()}


def _variaveis(pasta, tip):
    livro = load_workbook(pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS[tip])
    folha = livro["Variaveis"]
    cabecalho = [c.value for c in folha[1]]
    linhas = [dict(zip(cabecalho, (c.value for c in r))) for r in folha.iter_rows(min_row=2)]
    revisao = [[c.value for c in r] for r in livro["Revisao"].iter_rows(min_row=2)]
    return {linha["IDDocumento"]: linha for linha in linhas}, revisao


@pytest.mark.usefixtures("_cae_validada")
@pytest.mark.parametrize("linha, nome, tip, tipo_doc, tipo_conv, subtipo", [
    (AVISO_ALTERACAO, "2026_15_A_C_155_CG001-2009_", "D", "AVISO", "AVISO", "Alteração"),
    (ACORDO_PUBLICADO, "2026_15_A_C_156_CG001-2009_", "A", "ACCG", "ACC", "1ª Convenção"),
])
def test_accg_recebe_a_obra_cg_e_as_variaveis_dos_acordos_de_carreira(
        tmp_path, linha, nome, tip, tipo_doc, tipo_conv, subtipo):
    pasta = _pasta(tmp_path, linha)
    assert main(["name", "--workspace", str(pasta), "--aplicar"]) == 0
    atribuido = _nomes(pasta)[linha["id_dgert"]]
    assert atribuido and atribuido.startswith(nome)
    assert "DOC" not in atribuido

    variaveis, revisao = _variaveis(pasta, tip)
    assert revisao == []
    registo = variaveis[linha["id_dgert"]]
    assert registo["Nome do documento"] == atribuido
    assert registo["TipoSubTipoDoc"] == tipo_doc
    assert registo["Tipo_conv"] == tipo_conv
    assert registo["SubTipo_conv"] == subtipo
    assert registo["Natureza"] == "Pública"
    assert registo["CodigoGEPDGERT"] is None

    # A regeneração sem rede dá o mesmo XLSX.
    assert main(["maxqda-variables", "--workspace", str(pasta)]) == 0
    assert _variaveis(pasta, tip) == (variaveis, revisao)


def test_acce_real_continua_com_a_obra_ce(tmp_path):
    """Regressão: o aviso real de ACCE do índice não passa a ACCG."""
    base = _base_real()
    pasta = _pasta(tmp_path, {k: base[k] for k in ("id_dgert", "tipo", "titulo", "altera", "em_vigor")})
    assert main(["name", "--workspace", str(pasta), "--aplicar"]) == 0
    assert _nomes(pasta)["155/2026"].startswith("2026_15_A_C_155_CE057-2025_")

"""Aceitação da experiência enxuta pelo comando real `crl-md convert`.

Fixa a função que tem de se manter antes de cortar: para PDF reais do BTE, o
Markdown, os achados e a completude saem iguais aos de uma conversão de
referência feita com main. Os PDF não são versionados (ADR-0013); o ensaio
corre quando as pastas existem e é ignorado nos outros casos.

Variáveis de ambiente:
1. CRL_ENXUTO_PDF: pasta com os PDF do corpus.
2. CRL_ENXUTO_REFERENCIA: saída de `crl-md convert` feita com main sobre essa pasta.
3. CRL_ENXUTO_MODELOS: pasta de modelos Docling usada na referência (a cache
   da extração só é aceite com a mesma pasta de modelos).
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

PDF = Path(os.environ.get("CRL_ENXUTO_PDF", "/nao/existe"))
REFERENCIA = Path(os.environ.get("CRL_ENXUTO_REFERENCIA", "/nao/existe"))
MODELOS = Path(os.environ.get("CRL_ENXUTO_MODELOS", "/nao/existe"))
# Segundos por página depois do Docling. Em main, medido a 09/12/2026 em 4
# núcleos: 0,47 s/página (79 s em 168 páginas).
POS_DOCLING_S_POR_PAGINA = float(os.environ.get("CRL_ENXUTO_POS_DOCLING_S", "0.2"))

corpus = pytest.mark.skipif(
    not (PDF.is_dir() and REFERENCIA.is_dir() and MODELOS.is_dir()),
    reason="corpus real, referência de main ou modelos ausentes",
)


def _crl_md(*args):
    inicio = time.perf_counter()
    feito = subprocess.run([sys.executable, "-m", "crl_markdown", *map(str, args)],
                           capture_output=True, text=True, encoding="utf-8")
    # 1 e 2 são documentos bloqueados ou com avisos, não falhas do comando.
    assert feito.returncode in (0, 1, 2), feito.stdout + feito.stderr
    assert "falhou" not in feito.stdout, feito.stdout
    return time.perf_counter() - inicio


def _qualidade(saida, pdf):
    caminho = saida / "_auditoria" / "documentos" / (pdf.stem + ".qualidade.json")
    return json.loads(caminho.read_text(encoding="utf-8"))


def _achados(relatorio):
    return sorted((a["rule"], a.get("message"), a.get("severity")) for a in relatorio["findings"])


def _mesma_funcao(saida):
    pdfs = sorted(PDF.glob("*.pdf"))
    assert pdfs
    paginas = 0
    for pdf in pdfs:
        nome = pdf.stem + ".md"
        assert (saida / nome).read_text("utf-8") == (REFERENCIA / nome).read_text("utf-8"), nome
        novo, antigo = _qualidade(saida, pdf), _qualidade(REFERENCIA, pdf)
        assert _achados(novo) == _achados(antigo), nome
        assert novo["completeness"] == antigo["completeness"], nome
        assert novo["quality_status"] == antigo["quality_status"], nome
        assert novo["structure"] == antigo["structure"], nome
        paginas += novo["pages"]
    return paginas


@corpus
def test_reaplicar_as_regras_ao_corpus_real_da_o_mesmo_resultado_que_main_e_depressa(tmp_path):
    """Sem Docling: a extração da referência é reaproveitada e só corre o que vem depois."""
    saida = tmp_path / "saida"
    tempo = _crl_md("convert", PDF, "--out", saida, "--models", MODELOS, "--offline",
                    "--docling-cache", REFERENCIA / "_auditoria" / "documentos")
    paginas = _mesma_funcao(saida)
    assert tempo / paginas <= POS_DOCLING_S_POR_PAGINA, f"{tempo:.1f} s em {paginas} páginas"


@corpus
def test_converter_o_corpus_real_com_docling_da_o_mesmo_resultado_que_main(tmp_path):
    saida = tmp_path / "saida"
    _crl_md("convert", PDF, "--out", saida, "--models", MODELOS, "--offline")
    _mesma_funcao(saida)


@corpus
def test_layout_onnx_pelo_comando_real_mantem_achados_completude_e_estrutura_de_main(tmp_path):
    """O modelo de layout em ONNX (já incluído no pacote offline) em vez do torch.

    Medido a 09/12/2026: Docling 225 s para 158 s no corpus. O Markdown pode
    diferir em linhas soltas (uma, no corpus: uma hifenização desfeita); os
    achados, a completude, o estado e a estrutura têm de ser os de main.
    """
    saida = tmp_path / "saida"
    _crl_md("convert", PDF, "--out", saida, "--models", MODELOS, "--offline", "--layout", "onnx")
    for pdf in sorted(PDF.glob("*.pdf")):
        novo, antigo = _qualidade(saida, pdf), _qualidade(REFERENCIA, pdf)
        assert novo["options"]["layout"] == "onnx"
        assert _achados(novo) == _achados(antigo), pdf.name
        assert novo["completeness"]["veredicto"] == antigo["completeness"]["veredicto"], pdf.name
        assert novo["quality_status"] == antigo["quality_status"], pdf.name
        assert novo["structure"] == antigo["structure"], pdf.name

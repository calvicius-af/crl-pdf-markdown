"""A auditoria lê o PDF uma vez e retira caracteres repetidos sem custo quadrático.

Medido no teste no Mac de 09/12/2026 (24 PDF): main 331 s, com esta correção
221 s em CPU e 184 s com a GPU, com Markdown e achados iguais nos 24 PDF.
"""
import pdfplumber
from pdfplumber.page import Page

from crl_markdown.audit import abrir_duas_copias, dedupe_chars
from tests.pdf_sintetico import escrever_pdf, grelha, pagina_bte


def _pdf_com_negrito_simulado(tmp_path, linhas=40):
    corpo = [f"Cláusula {n}.ª Retribuição base de {n * 37},50 euros." for n in range(1, linhas)]
    pagina = pagina_bte(1, corpo)
    # Negrito simulado: o BTE escreve a mesma linha duas vezes no mesmo sítio.
    pagina += [linha for linha in pagina[1:10]]
    pagina += grelha(72, 100, [100, 100], [20, 20])
    return escrever_pdf(tmp_path / "negrito.pdf", [pagina, pagina_bte(2, corpo[:5])])


def _assinatura(chars):
    return [(c["text"], round(c["x0"], 3), round(c["top"], 3)) for c in chars]


def test_retirar_caracteres_repetidos_da_o_mesmo_que_o_pdfplumber(tmp_path):
    pdf = _pdf_com_negrito_simulado(tmp_path)
    with pdfplumber.open(pdf) as documento:
        for pagina in documento.pages:
            esperado = pagina.dedupe_chars()
            obtido = dedupe_chars(pagina)
            assert len(obtido.chars) < len(pagina.chars) or pagina.page_number == 2
            assert _assinatura(obtido.chars) == _assinatura(esperado.chars)
            assert obtido.extract_words() == esperado.extract_words()
            assert len(obtido.lines) == len(esperado.lines)


def test_duas_copias_interpretam_cada_pagina_uma_so_vez(tmp_path, monkeypatch):
    pdf = _pdf_com_negrito_simulado(tmp_path)
    original = Page.parse_objects
    chamadas = []

    def contada(self):
        chamadas.append(self.page_number)
        return original(self)

    monkeypatch.setattr(Page, "parse_objects", contada)
    primeiro, segundo = abrir_duas_copias(pdf)
    try:
        for a, b in zip(primeiro.pages, segundo.pages):
            assert _assinatura(a.chars) == _assinatura(b.chars)
    finally:
        primeiro.close()
        segundo.close()
    assert sorted(chamadas) == [1, 2]


def test_duas_copias_nao_partilham_objetos_alterados(tmp_path):
    pdf = _pdf_com_negrito_simulado(tmp_path)
    primeiro, segundo = abrir_duas_copias(pdf)
    try:
        a, b = primeiro.pages[0], segundo.pages[0]
        a.chars[0]["text"] = "#"
        a.objects["char"].pop()
        assert b.chars[0]["text"] != "#"
        assert len(b.chars) == len(a.chars) + 1
    finally:
        primeiro.close()
        segundo.close()


def test_pagina_densa_nao_custa_segundos_a_limpar(tmp_path):
    """13 000 caracteres: o pdfplumber 0.11 leva cerca de 5 s; aqui, centésimos."""
    import time

    linha = "1234,56 9876,54 Retribuição base mínima mensal 2026 nível XII " * 2
    pagina = [(30, 820 - y * 7.5, linha, "small") for y in range(105)]
    pdf = escrever_pdf(tmp_path / "densa.pdf", [pagina])
    with pdfplumber.open(pdf) as documento:
        pagina = documento.pages[0]
        assert len(pagina.chars) > 12000
        inicio = time.perf_counter()
        dedupe_chars(pagina).chars
        assert time.perf_counter() - inicio < 1.0

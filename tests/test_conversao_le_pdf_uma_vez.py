"""Aceitação pela conversão real (`convert_pdf`), com o Docling substituído.

O PDF é verdadeiro e passa pela referência da completude e pela auditoria:
1. cada página é interpretada uma só vez;
2. nenhum ficheiro fica aberto, mesmo quando a conversão falha a meio
   (na estação Windows, um PDF aberto não se pode renomear);
3. se a leitura partilhada falhar, cada passo lê o PDF por si, como antes,
   e o resultado é o mesmo.
"""
from types import SimpleNamespace

import pdfplumber
import pytest
from pdfplumber.page import Page

from crl_markdown import pipeline
from crl_markdown.pipeline import Options, convert_pdf
from tests.pdf_sintetico import escrever_pdf, grelha, pagina_bte

CORPO = ["Cláusula 1.ª Retribuição", "A retribuição base é de 1 250,00 euros.",
         "Cláusula 2.ª Subsídio", "O subsídio de refeição é de 7,50 euros por dia."]


@pytest.fixture
def conversor(monkeypatch):
    from docling_core.types.doc import DocItemLabel, DoclingDocument

    monkeypatch.setattr("crl_markdown.pipeline.version", lambda _: "test")
    doc = DoclingDocument(name="Convenção")
    doc.add_text(label=DocItemLabel.TITLE, text="Convenção")
    for linha in CORPO:
        doc.add_text(label=DocItemLabel.TEXT, text=linha)
    return SimpleNamespace(
        convert=lambda _: SimpleNamespace(status=SimpleNamespace(value="success"), document=doc))


@pytest.fixture
def pdf(tmp_path):
    paginas = [pagina_bte(1, CORPO[:2]) + grelha(72, 300, [100, 100], [20, 20]),
               pagina_bte(2, CORPO[2:])]
    return escrever_pdf(tmp_path / "convencao.pdf", paginas)


@pytest.fixture
def abertos(monkeypatch):
    """Documentos pdfplumber abertos e ainda não fechados durante o teste."""
    abertos = set()
    abrir, fechar = pdfplumber.open, pdfplumber.pdf.PDF.close

    def aberto(*args, **kwargs):
        documento = abrir(*args, **kwargs)
        abertos.add(id(documento))
        return documento

    def fechado(self):
        abertos.discard(id(self))
        return fechar(self)

    monkeypatch.setattr(pdfplumber, "open", aberto)
    monkeypatch.setattr(pdfplumber.pdf.PDF, "close", fechado)
    return abertos


def _essencial(relatorio):
    return (relatorio["findings"], relatorio["quality_status"], relatorio.get("completeness"))


def test_converter_interpreta_cada_pagina_uma_vez_na_auditoria(tmp_path, pdf, conversor,
                                                                monkeypatch):
    interpretadas = []
    original = Page.parse_objects
    monkeypatch.setattr(Page, "parse_objects",
                        lambda self: interpretadas.append(self.page_number) or original(self))
    # A reparação de tabelas lê o PDF por conta própria; aqui conta-se a auditoria.
    monkeypatch.setattr("crl_markdown.table_repair.recover_tables", lambda *a: {})
    convert_pdf(pdf, tmp_path / "out/convencao.md", conversor, Options())
    assert sorted(interpretadas) == [1, 2]


def test_converter_nao_deixa_o_pdf_aberto(tmp_path, pdf, conversor, abertos):
    convert_pdf(pdf, tmp_path / "out/convencao.md", conversor, Options())
    assert not abertos


@pytest.mark.parametrize("passo", ["prepare", "lint", "audit_pdf"])
def test_falha_a_meio_da_conversao_nao_deixa_o_pdf_aberto(tmp_path, pdf, conversor, abertos,
                                                           monkeypatch, passo):
    def avaria(*args, **kwargs):
        raise RuntimeError("avaria simulada")

    monkeypatch.setattr(pipeline, passo, avaria)
    with pytest.raises(RuntimeError, match="avaria simulada"):
        convert_pdf(pdf, tmp_path / "out/convencao.md", conversor, Options())
    assert not abertos


def test_sem_leitura_partilhada_o_resultado_e_o_mesmo(tmp_path, pdf, conversor, abertos,
                                                       monkeypatch):
    partilhada = convert_pdf(pdf, tmp_path / "a/convencao.md", conversor, Options())

    def avaria(*args, **kwargs):
        raise OSError("leitura partilhada indisponível")

    monkeypatch.setattr(pipeline, pipeline.abrir_duas_copias.__name__, avaria)
    separada = convert_pdf(pdf, tmp_path / "b/convencao.md", conversor, Options())
    assert _essencial(separada) == _essencial(partilhada)
    assert (tmp_path / "a/convencao.md").read_text("utf-8") == \
        (tmp_path / "b/convencao.md").read_text("utf-8")
    assert not abertos


def test_falha_a_meio_da_abertura_das_copias_nao_deixa_o_pdf_aberto(tmp_path, pdf, conversor,
                                                                     abertos, monkeypatch):
    """A segunda abertura falha: a primeira fecha-se e cada passo lê o PDF por si."""
    abrir = pdfplumber.open  # já é o contador de `abertos`
    chamadas = []

    def segunda_falha(*args, **kwargs):
        chamadas.append(args)
        if len(chamadas) == 2:
            raise OSError("segunda abertura recusada")
        return abrir(*args, **kwargs)

    monkeypatch.setattr(pdfplumber, "open", segunda_falha)
    relatorio = convert_pdf(pdf, tmp_path / "out/convencao.md", conversor, Options())
    assert relatorio["quality_status"]
    assert not abertos


def test_erro_na_referencia_nao_deixa_o_pdf_aberto(tmp_path, pdf, conversor, abertos,
                                                   monkeypatch):
    def avaria(*args, **kwargs):
        raise RuntimeError("referência ilegível")

    monkeypatch.setattr("crl_markdown.legacy.completude.ler_referencia", avaria)
    relatorio = convert_pdf(pdf, tmp_path / "out/convencao.md", conversor, Options())
    assert relatorio["quality_status"]
    assert not abertos

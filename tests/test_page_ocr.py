import hashlib
import json
from types import SimpleNamespace

import pytest
from docling_core.types.doc import (
    BoundingBox,
    CoordOrigin,
    DocItemLabel,
    DoclingDocument,
    ProvenanceItem,
    Size,
)

from crl_markdown.page_ocr import PageOCRConverter, PageOCROptions, parse_pages


def cache_fixture(tmp_path, *, crossing=False):
    pdf = tmp_path / 'source.pdf'
    pdf.write_bytes(b'fixture')
    document = DoclingDocument(name='Original')
    for page in range(1, 4):
        document.add_page(page_no=page, size=Size(width=595, height=842))
        item = document.add_text(label=DocItemLabel.TEXT, text=f'Texto original {page}',
            prov=ProvenanceItem(page_no=page, bbox=BoundingBox(l=10, t=20, r=100, b=10), charspan=(0, 16)))
        if page == 1 and crossing:
            item.prov.append(ProvenanceItem(page_no=2, bbox=BoundingBox(l=10, t=20, r=100, b=10), charspan=(0, 16)))
    cache = tmp_path / 'cache'
    cache.mkdir()
    path = cache / 'source.docling.json'
    path.write_text(json.dumps(document.export_to_dict()), encoding='utf-8')
    (cache / 'source.qualidade.json').write_text(json.dumps({
        'source_sha256': hashlib.sha256(pdf.read_bytes()).hexdigest(),
        'docling_document_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'docling_version': 'test', 'options': {'ocr': False},
    }), encoding='utf-8')
    return pdf, cache, document


def test_only_selected_page_is_reextracted_and_other_pages_are_identical(tmp_path, monkeypatch):
    monkeypatch.setattr('crl_markdown.page_ocr.version', lambda _: 'test')
    pdf, cache, document = cache_fixture(tmp_path)
    calls = []
    def native(source, *, page_range):
        calls.append((source, page_range))
        result = document.filter(page_nrs={2})
        result.texts[0].text = 'Texto obtido por OCR'
        return SimpleNamespace(status='success', document=result)
    converter = PageOCRConverter(PageOCROptions(ocr=True, selected_pages=(2,), cache_directory=str(cache)),
                                 SimpleNamespace(convert=native))
    result = converter.convert(pdf).document
    assert calls == [(pdf, (2, 2))]
    assert [(t.text, t.prov[0].page_no) for t in result.texts] == [
        ('Texto original 1', 1), ('Texto obtido por OCR', 2), ('Texto original 3', 3)]
    assert converter.extraction_options['reused_pages'] == [1, 3]


def test_crossing_elements_are_not_silently_cut(tmp_path, monkeypatch):
    monkeypatch.setattr('crl_markdown.page_ocr.version', lambda _: 'test')
    pdf, cache, _document = cache_fixture(tmp_path, crossing=True)
    converter = PageOCRConverter(PageOCROptions(ocr=True, selected_pages=(2,), cache_directory=str(cache)),
                                 SimpleNamespace(convert=lambda *a, **k: None))
    with pytest.raises(ValueError, match='atravessa páginas'):
        converter.convert(pdf)


@pytest.mark.parametrize('text', ['0', '4', '3-2', '1-100000000', 'um', '1,,2'])
def test_invalid_page_range_fails_before_extraction(text):
    with pytest.raises(ValueError):
        parse_pages(text, 3)


def test_page_ranges_are_deduplicated():
    assert parse_pages('1,2-3,2', 3) == [1, 2, 3]


def rotated_table_pdf(tmp_path, mode='rodado'):
    from tests.pdf_sintetico import escrever_pdf
    # Tabela deitada numa página A4 vertical: cada linha da tabela é uma
    # coluna de texto a subir (ou a descer, no sentido horário).
    rows = [['Categoria', 'Nivel', 'Retribuicao'], ['Tecnico superior', 'I', '1 250,00'],
            ['Assistente', 'II', '980,00']]
    lines = []
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            if mode == 'rodado':
                lines.append((480 + 30 * i, 100 + 200 * j, value, mode))
            else:
                lines.append((120 - 30 * i, 740 - 200 * j, value, mode))
    return escrever_pdf(tmp_path / 'rodada.pdf', [[(72, 800, 'Texto normal')], lines])


@pytest.mark.parametrize(('mode', 'expected'), [('rodado', 90), ('rodado_horario', 270)])
def test_rotation_is_suggested_from_text_direction(tmp_path, mode, expected):
    from crl_markdown.page_ocr import suggest_rotation
    pdf = rotated_table_pdf(tmp_path, mode)
    assert suggest_rotation(pdf, 1) == 0
    assert suggest_rotation(pdf, 2) == expected


def test_rotated_copy_marks_only_selected_pages_and_reads_upright(tmp_path):
    import pdfplumber

    from crl_markdown.page_ocr import rotated_copy
    pdf = rotated_table_pdf(tmp_path)
    original = pdf.read_bytes()
    copy = rotated_copy(pdf, tmp_path / 'copia.pdf', [2], 90)
    assert pdf.read_bytes() == original
    with pdfplumber.open(copy) as document:
        assert [p.rotation for p in document.pages] == [0, 90]
        chars = document.pages[1].chars
        assert all(c['upright'] for c in chars)
        assert document.pages[1].extract_text().splitlines()[0].split() == ['Categoria', 'Nivel', 'Retribuicao']


def test_docling_parse_reads_rotated_copy_and_frame_returns_to_source(tmp_path):
    """O leitor do Docling respeita a rotação; as caixas voltam ao referencial original."""
    pytest.importorskip('docling.backend.docling_parse_backend')  # só na instalação completa
    from docling.backend.docling_parse_backend import DoclingParseDocumentBackend
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.document import InputDocument
    from docling_core.types.doc import CoordOrigin

    from crl_markdown.page_ocr import _to_source_frame, rotated_copy

    def cells(path):
        source = InputDocument(path_or_stream=path, format=InputFormat.PDF, backend=DoclingParseDocumentBackend)
        # O leitor pode devolver as páginas por outra ordem: escolher a da tabela.
        for page in source._backend.iter_pages():
            found = {c.text: c.rect.to_bounding_box() for c in page.get_text_cells()}
            if 'Categoria' in found:
                result = page.get_size(), found
        source._backend.unload()
        return result

    pdf = rotated_table_pdf(tmp_path)
    for angle in (90, 270):
        source_size, source_cells = cells(pdf)
        display, display_cells = cells(rotated_copy(pdf, tmp_path / f'copia{angle}.pdf', [2], angle))
        assert (display.width, display.height) == pytest.approx((source_size.height, source_size.width))
        header = [display_cells[t] for t in ('Categoria', 'Nivel', 'Retribuicao')]
        assert all(b.width > b.height for b in header)
        if angle == 90:
            assert [b.l for b in header] == sorted(b.l for b in header)
        for text, box in display_cells.items():
            back = _to_source_frame(box, angle, display, source_size)
            expected = source_cells[text]
            assert back.coord_origin == box.coord_origin == CoordOrigin.TOPLEFT
            assert (back.l, back.t, back.r, back.b) == pytest.approx(
                (expected.l, expected.t, expected.r, expected.b), abs=0.5)


def test_rotation_reads_copy_and_restores_source_size(tmp_path, monkeypatch):
    monkeypatch.setattr('crl_markdown.page_ocr.version', lambda _: 'test')
    pdf, cache, document = cache_fixture(tmp_path)
    copies, calls = [], []

    def fake_copy(source, destination, pages, angle):
        copies.append((source, pages, angle))
        destination.write_bytes(b'rodado')
        return destination

    monkeypatch.setattr('crl_markdown.page_ocr.rotated_copy', fake_copy)

    def native(source, *, page_range):
        calls.append(source.read_bytes())
        result = document.filter(page_nrs={2})
        result.pages[2].size = Size(width=842, height=595)
        result.texts[0].prov[0].bbox = BoundingBox(l=100, t=500, r=200, b=480, coord_origin=CoordOrigin.BOTTOMLEFT)
        result.texts[0].text = 'Texto direito'
        return SimpleNamespace(status='success', document=result)
    converter = PageOCRConverter(PageOCROptions(ocr=False, selected_pages=(2,), cache_directory=str(cache),
                                                rotation=90), SimpleNamespace(convert=native))
    result = converter.convert(pdf).document
    assert copies == [(pdf, [2], 90)] and calls == [b'rodado']
    assert result.pages[2].size == Size(width=595, height=842)
    box = result.texts[1].prov[0].bbox
    assert (box.l, box.b, box.r, box.t) == pytest.approx((595 - 500, 100, 595 - 480, 200))
    assert converter.extraction_options['operation'] == 'rodar_paginas'
    assert converter.extraction_options['rotation'] == 90
    assert converter.extraction_options['force_full_page_ocr'] is False


def test_invalid_rotation_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr('crl_markdown.page_ocr.version', lambda _: 'test')
    pdf, cache, _document = cache_fixture(tmp_path)
    converter = PageOCRConverter(PageOCROptions(ocr=False, selected_pages=(2,), cache_directory=str(cache),
                                                rotation=45), SimpleNamespace(convert=lambda *a, **k: None))
    with pytest.raises(ValueError, match='rotação'):
        converter.convert(pdf)

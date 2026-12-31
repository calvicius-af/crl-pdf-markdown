"""Conteúdo perdido na conversão e falsos alarmes de sinais (lote de 411 documentos, 30/12/2026)."""
from collections import Counter
from types import SimpleNamespace

import pytest
from docling_core.types.doc import (
    BoundingBox,
    DocItemLabel,
    DoclingDocument,
    ProvenanceItem,
    Size,
    TableCell,
    TableData,
)

from crl_markdown.audit import audit_pdf, pdf_signed_values, signed_values
from crl_markdown.document import prepare
from crl_markdown.pipeline import pages_read_by_ocr
from tests.pdf_sintetico import escrever_pdf, grelha


def _prov(page=1):
    return ProvenanceItem(page_no=page, bbox=BoundingBox(l=50, t=100, r=300, b=80), charspan=(0, 1))


def _documento(*itens):
    documento = DoclingDocument(name='x')
    documento.add_page(page_no=1, size=Size(width=595, height=842))
    for posicao, (etiqueta, texto, orig) in enumerate(itens):
        prov = ProvenanceItem(page_no=1, charspan=(0, 1),
                              bbox=BoundingBox(l=50, t=800 - 30 * posicao, r=300, b=785 - 30 * posicao))
        documento.add_text(label=etiqueta, text=texto, orig=orig, prov=prov)
    return documento


def test_formula_sem_texto_do_docling_nao_desaparece_e_fica_por_conferir():
    preparado = prepare(_documento(
        (DocItemLabel.TEXT, 'O valor calcula-se assim:', 'O valor calcula-se assim:'),
        (DocItemLabel.FORMULA, '', 'R = RM x 12 52 x N')), 'x')
    assert 'R = RM x 12 52 x N' in preparado.plain
    [aviso] = [f for f in preparado.findings if f.rule == 'FORMULA']
    assert aviso.severity == 'warning' and aviso.page == 1


def test_titulo_de_artigo_lido_como_formula_volta_a_ser_titulo():
    preparado = prepare(_documento(
        (DocItemLabel.TEXT, 'Artigo 1.º', 'Artigo 1.º'),
        (DocItemLabel.TEXT, 'É estendida a convenção.', 'É estendida a convenção.'),
        (DocItemLabel.FORMULA, '', 'Artigo 2.º'),
        (DocItemLabel.TEXT, 'Entra em vigor no quinto dia.', 'Entra em vigor no quinto dia.')),
        'x', subtype='portaria')
    titulos = [linha for linha in preparado.markdown.splitlines() if linha.startswith('#')]
    assert any('Artigo 2.º' in linha for linha in titulos)
    assert not [f for f in preparado.findings if f.rule == 'FORMULA']


@pytest.mark.parametrize('texto', [
    'São feriados: - 1 de Janeiro; - 25 de Abril; -1 de Maio; – 8 de dezembro.',
    'Horário: – 1.º turno; - 2.ª classe.'])
def test_traco_de_feriados_e_ordinais_nao_e_negativo(texto):
    assert signed_values(texto) == Counter()


def test_formulas_temperaturas_e_montantes_continuam_a_contar():
    assert signed_values('6 + (n - 500) / 200; câmara a -20 ºC; saldo - 25 €') == Counter(
        {'-500': 1, '-20': 1, '-25': 1})


def test_marca_de_lista_no_pdf_nao_e_negativo_mas_a_formula_e(tmp_path):
    pdf = escrever_pdf(tmp_path / 'lista.pdf', [[
        (50, 700, '-'), (55.5, 700, '120 dias de trabalho;'),
        (50, 680, '-'), (55.5, 680, '25 de abril;'),
        (50, 660, 'Pontos'), (90, 660, '='), (98, 660, 'n'), (106, 660, '-'), (111.5, 660, '500')]])
    assert pdf_signed_values(pdf) == Counter({'-500': 1})


def test_negativo_no_inicio_de_uma_tabela_desenhada_continua_a_contar(tmp_path):
    pdf = escrever_pdf(tmp_path / 'tabela.pdf', [
        grelha(50, 650, [120, 70], [25, 25]) + [
            (55, 685, 'Valor'), (180, 685, 'Nota'), (70, 660, '-'), (75.5, 660, '70 %')]])
    assert pdf_signed_values(pdf) == Counter({'-70': 1})


def test_valores_lidos_por_ocr_pedem_conferencia_mas_nao_bloqueiam(tmp_path):
    documento = _documento((DocItemLabel.TEXT, 'Tabela salarial', 'Tabela salarial'))
    documento.add_table(data=TableData(num_rows=1, num_cols=1, table_cells=[TableCell(
        text='1 250,00 €', start_row_offset_idx=0, end_row_offset_idx=1,
        start_col_offset_idx=0, end_col_offset_idx=1)]), prov=_prov())
    pdf = escrever_pdf(tmp_path / 'a.pdf', [[(50, 700, 'Tabela salarial')]])
    estrutura = {'nos': []}
    argumentos = (pdf, 'Tabela salarial\n1 250,00 €\n', estrutura, '', 0)

    _, antes, _ = audit_pdf(*argumentos, docling_document=documento)
    assert {'AMOUNTS', 'CRITICAL_SYMBOLS'} <= {f.rule for f in antes if f.severity == 'error'}

    _, depois, _ = audit_pdf(*argumentos, docling_document=documento, ocr_pages={1})
    assert not {'AMOUNTS', 'CRITICAL_SYMBOLS'} & {f.rule for f in depois}
    [aviso] = [f for f in depois if f.rule == 'OCR_VALUES']
    assert aviso.severity == 'warning' and aviso.page == 1

    # Um valor que o OCR não leu nessas páginas continua a bloquear.
    _, outro, _ = audit_pdf(pdf, 'Tabela salarial\n1 250,00 €\n9 999,00\n', estrutura, '', 0,
                            docling_document=documento, ocr_pages={1})
    assert any(f.rule == 'AMOUNTS' and '9999,00' in f.message for f in outro)


def test_paginas_de_ocr_acumulam_nas_reextracoes_seguintes():
    primeira = {'selected_pages': [3], 'force_full_page_ocr': True, 'parent_options': {'ocr': False}}
    segunda = {'selected_pages': [4], 'force_full_page_ocr': True, 'parent_options': primeira}
    rodada = {'selected_pages': [3], 'force_full_page_ocr': False, 'parent_options': segunda}
    assert pages_read_by_ocr(segunda) == {3, 4}
    assert pages_read_by_ocr(rodada) == {4}
    assert pages_read_by_ocr(None) == set()


def test_segunda_reextracao_conserva_a_primeira(tmp_path, monkeypatch):
    from crl_markdown import page_ocr
    from crl_markdown.pipeline import Options, run
    from crl_markdown.revisions import active_version
    from crl_markdown.validation import _load
    from tests import worker_fakes

    fontes = tmp_path / 'f'
    fontes.mkdir()
    escrever_pdf(fontes / 'x.pdf', [[(50, 700, 'Tabela A')], [(50, 700, 'Tabela B')]])
    documento = DoclingDocument(name='x')
    for page in (1, 2):
        documento.add_page(page_no=page, size=Size(width=595, height=842))
        documento.add_text(label=DocItemLabel.TEXT, text=f'Por ler {page}', prov=_prov(page))
    saida = tmp_path / 'texto'
    run(fontes, saida, Options(), progress=lambda _: None, converter=SimpleNamespace(
        convert=lambda _pdf: SimpleNamespace(status='success', document=documento), docling_version='ensaio'))
    monkeypatch.setattr(page_ocr, 'check_ocr_models', lambda *a, **k: None)
    monkeypatch.setattr(page_ocr, 'make_page_ocr_converter', worker_fakes.ocr_por_pagina)
    for page in (1, 2):
        _, relatorio = page_ocr.reextract_pages(saida, 'x.pdf', 'Pessoa A', saida, [page], rotation=90, ocr=False,
                                                progress=lambda _: None)
        assert relatorio['markdown_changed']
        assert relatorio['tables_on_pages'] == {page: 0}
    alvo, _, relatorio = active_version(saida, _load(saida)['documents'][0])
    texto = alvo.read_text(encoding='utf-8')
    assert 'Lido por OCR 1' in texto and 'Lido por OCR 2' in texto and 'Por ler' not in texto
    assert texto.startswith('# x')  # título do documento, não o nome interno «doc»


def test_formula_fica_em_linha_propria_e_nao_cria_um_numero_novo(tmp_path):
    preparado = prepare(_documento(
        (DocItemLabel.TEXT, 'Os pontos calculam-se assim:', 'Os pontos calculam-se assim:'),
        (DocItemLabel.FORMULA, '', '6 + n - 500 200'),
        (DocItemLabel.TEXT, 'em que n é o número de trabalhadores.', 'em que n é o número de trabalhadores.')), 'x')
    assert '6 + n - 500 200' in preparado.markdown.splitlines()
    pdf = escrever_pdf(tmp_path / 'f.pdf', [[
        (50, 700, 'Os pontos calculam-se assim:'), (50, 680, '6 + n - 500'), (50, 665, '200'),
        (50, 640, 'em que n é o número de trabalhadores.')]])
    _, achados, _ = audit_pdf(pdf, preparado.plain, preparado.structure, preparado.structured_text, 0,
                              formulas=list(preparado.formulas.values()))
    assert 'CRITICAL_SYMBOLS' not in {f.rule for f in achados}


@pytest.mark.parametrize('linhas, markdown', [
    ([[(50, 700, 'Grelha A - 1 de janeiro de 2026')]], 'Grelha A - 1 de janeiro de 2026'),
    ([[(50, 700, 'Voos FRV144'), (50, 685, '-'), (55.5, 685, '6 LVE')]], 'Voos FRV144 - 6 LVE'),
    ([[(50, 700, 'Atualização'), (50, 685, '-'), (55.5, 685, '26,78 %')]], 'Atualização - 26,78 %'),
])
def test_o_mesmo_traco_conta_da_mesma_forma_no_pdf_e_no_markdown(tmp_path, linhas, markdown):
    pdf = escrever_pdf(tmp_path / 't.pdf', linhas)
    _, achados, _ = audit_pdf(pdf, markdown + '\n', {'nos': []}, '', 0)
    assert not {'CRITICAL_SYMBOLS', 'AMOUNTS'} & {f.rule for f in achados}


def test_texto_antes_e_depois_da_formula_mantem_se_inteiro():
    longo = 'O período normal de trabalho é fixado por acordo entre as partes outorgantes. ' * 4
    paragrafos = ['Cláusula 1.ª', 'Âmbito', longo.strip(), 'Cláusula 2.ª', 'Retribuição horária',
                  'A retribuição horária calcula-se assim:', None, 'sendo RM o valor da retribuição mensal.',
                  'Cláusula 3.ª', 'Férias', longo.strip()]
    preparado = prepare(_documento(*[
        (DocItemLabel.FORMULA, '', '(RM × 12) : (52 × n)') if texto is None
        else (DocItemLabel.TEXT, texto, texto) for texto in paragrafos]), 'x')
    linhas = preparado.markdown.splitlines()
    assert '(RM × 12) : (52 × n)' in linhas
    for texto in filter(None, paragrafos):
        assert texto in preparado.markdown, texto
    assert preparado.markdown.count(longo.strip()) == 2


def test_sinal_mais_de_uma_formula_conta_nos_dois_lados(tmp_path):
    formula = 'CF = 0,5 NH + 0,1 (NT + 0,1 NF)'
    preparado = prepare(_documento((DocItemLabel.TEXT, 'Cálculo:', 'Cálculo:'),
                                   (DocItemLabel.FORMULA, '', formula)), 'x')
    pdf = escrever_pdf(tmp_path / 'm.pdf', [[(50, 700, 'Cálculo:'), (50, 680, formula)]])
    _, achados, _ = audit_pdf(pdf, preparado.plain, preparado.structure, preparado.structured_text, 0,
                              formulas=list(preparado.formulas.values()))
    assert 'CRITICAL_SYMBOLS' not in {f.rule for f in achados}

"""Tabelas e frações relidas no PDF (ADR-0037), com a geometria dos casos reais de 2026."""

import pdfplumber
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

from crl_markdown.audit import dedupe_chars
from crl_markdown.document import prepare
from crl_markdown.releitura import (
    acceptable,
    doubts,
    fractions,
    place_fractions,
    rejoin,
    uneven_rows,
)
from crl_markdown.table_repair import recover_fractions, recover_tables
from tests.pdf_sintetico import escrever_pdf, grelha


def _prov(left, bottom, right, top):
    return ProvenanceItem(page_no=1, charspan=(0, 0),
                          bbox=BoundingBox(l=left, t=top, r=right, b=bottom, coord_origin='BOTTOMLEFT'))


def _documento(linhas=None, caixa=None):
    document = DoclingDocument(name='x')
    document.add_page(page_no=1, size=Size(width=595, height=842))
    if linhas:
        cells = [TableCell(text=text, start_row_offset_idx=i, end_row_offset_idx=i + 1,
                           start_col_offset_idx=j, end_col_offset_idx=j + 1)
                 for i, row in enumerate(linhas) for j, text in enumerate(row)]
        document.add_table(data=TableData(num_rows=len(linhas), num_cols=len(linhas[0]), table_cells=cells),
                           prov=_prov(*caixa))
    return document


def _tabela(tmp_path, desenho, lido, caixa):
    pdf = escrever_pdf(tmp_path / 't.pdf', [desenho])
    document = _documento(lido, caixa)
    repairs = recover_tables(pdf, document)
    prepared = prepare(document, 'x', table_repairs=repairs)
    linhas = [[c.strip() for c in linha.strip('|').split('|')] for linha in prepared.markdown.splitlines()
              if linha.startswith('|') and '---' not in linha]
    return repairs, prepared, linhas


def test_algarismo_dos_milhares_volta_a_celula_do_valor(tmp_path):
    desenho = grelha(50, 500, [100, 100], [25, 25, 25]) + [
        (55, 558, 'Nível'), (155, 558, 'Valor'), (55, 533, '6'), (155, 533, '1 163,87'),
        (55, 508, '7'), (155, 508, '1 100,00')]
    _, prepared, linhas = _tabela(tmp_path, desenho, [['Nível', 'Valor'], ['6 1', '163,87'], ['7', '1 100,00']],
                                  (50, 500, 250, 575))
    assert linhas == [['Nível', 'Valor'], ['6', '1 163,87'], ['7', '1 100,00']]
    assert {f.rule: f.severity for f in prepared.findings}['TABLE_RECONSTRUCTED'] == 'info'
    assert prepared.reread == {'#/tables/0'}


def test_rotulo_que_ocupa_varias_linhas_fica_na_primeira(tmp_path):
    x, y = 50, 400
    tracos = [('traco', x, y, x + 300, y), ('traco', x, y + 80, x + 300, y + 80), ('traco', x, y + 40, x + 300, y + 40),
              ('traco', x + 100, y + 20, x + 300, y + 20), ('traco', x + 100, y + 60, x + 300, y + 60),
              *[('traco', v, y, v, y + 80) for v in (x, x + 100, x + 200, x + 300)]]
    textos = [(60, 456, '01'), (60, 416, '02'), (155, 466, 'Chefe'), (155, 446, 'Adjunto'), (155, 426, 'Oficial'),
              (155, 406, 'Ajudante'), (255, 466, '900,00'), (255, 446, '800,00'), (255, 426, '700,00'),
              (255, 406, '600,00')]
    _, _, linhas = _tabela(tmp_path, tracos + textos, [['01', 'Chefe', '900,00'], ['', 'Adjunto', '800,00'],
                                                       ['', 'Oficial', '700,00'], ['', 'Ajudante', '600,00']],
                           (50, 400, 350, 480))
    assert linhas == [['01', 'Chefe', '900,00'], ['', 'Adjunto', '800,00'],
                      ['02', 'Oficial', '700,00'], ['', 'Ajudante', '600,00']]


@pytest.mark.parametrize('sentido', ['rodado', 'rodado_horario'])
def test_tabela_deitada_le_se_direita(tmp_path, sentido):
    # Três linhas (faixas verticais) por duas colunas, com o texto a 90 graus.
    larguras, linhas = [30, 30, 30], [['Categoria', 'Valor'], ['Técnico superior', '1 580,00'], ['Especialista', '1 430,00']]
    desenho = grelha(100, 200, larguras, [150, 150])
    for i, linha in enumerate(linhas):
        faixa = i if sentido == 'rodado' else 2 - i
        for j, texto in enumerate(linha):
            y = 205 + 150 * j if sentido == 'rodado' else 495 - 150 * j
            desenho.append((100 + 30 * faixa + (18 if sentido == 'rodado' else 12), y, texto, sentido))
    baralhado = [['Valor', '1 580,00', '1 430,00'], ['Categoria', 'Técnico superior', 'Especialista']]
    _, _, obtido = _tabela(tmp_path, desenho, baralhado, (100, 200, 190, 500))
    assert obtido == linhas


def test_nota_dentro_da_moldura_sai_num_paragrafo_e_nao_letra_a_letra(tmp_path):
    x, y = 50, 500
    desenho = grelha(x, y, [100, 100], [25, 25]) + [
        # A moldura desce mais do que as células, e a nota está nesse espaço.
        (55, 533, 'Técnico III'), (155, 533, '900,00'), (55, 508, 'Técnico'), (155, 508, '800,00')]
    pdf = escrever_pdf(tmp_path / 't.pdf', [desenho])
    from types import SimpleNamespace

    from crl_markdown.releitura import read_grid
    with pdfplumber.open(pdf) as source:
        page = source.pages[0]
        grid = page.find_tables()[0]
        sem_segunda_linha = SimpleNamespace(bbox=grid.bbox, cells=grid.rows[0].cells)
        reading = read_grid(page, sem_segunda_linha)
    assert reading['conserved'] and reading['rows'] == [[['Técnico III'], ['900,00']]]
    assert reading['loose'] == 'Técnico 800,00'


def test_a_releitura_nunca_perde_o_que_o_docling_leu(tmp_path):
    desenho = grelha(50, 500, [100, 100], [25, 25]) + [
        (55, 533, 'Nível'), (155, 533, 'Valor'), (55, 508, '6'), (155, 508, '900,00')]
    repairs, _, linhas = _tabela(tmp_path, desenho, [['Nível de 2026', 'Valor'], ['6', '900,00']], (50, 500, 250, 550))
    assert repairs == {} and linhas[0][0] == 'Nível de 2026'


def test_tabela_igual_nao_muda(tmp_path):
    desenho = grelha(50, 500, [100, 100], [25, 25]) + [
        (55, 533, 'Nível'), (155, 533, 'Valor'), (55, 508, '6'), (155, 508, '900,00')]
    assert _tabela(tmp_path, desenho, [['Nível', 'Valor'], ['6', '900,00']], (50, 500, 250, 550))[0] == {}


def test_falta_de_um_traco_nao_junta_linhas_que_o_docling_separou(tmp_path):
    desenho = grelha(50, 500, [100, 100], [25, 50]) + [
        (55, 533, 'Chefe de'), (55, 520, 'Equipa'), (55, 508, ' '), (155, 508, '900,00'),
        (55, 560, 'Nome'), (155, 560, 'Valor')]
    lido = [['Nome', 'Valor'], ['Chefe de', ''], ['Equipa', '900,00']]
    repairs, _, _ = _tabela(tmp_path, desenho, lido, (50, 500, 250, 575))
    assert repairs == {}


def test_letras_estreitas_em_corpo_pequeno_nao_sao_repeticoes(tmp_path):
    pdf = escrever_pdf(tmp_path / 't.pdf', [[(50, 700, 'Nível III', 'minusculo'), (50, 650, 'II'), (50.3, 650, 'II')]])
    with pdfplumber.open(pdf) as source:
        assert dedupe_chars(source.pages[0]).extract_text().split('\n') == ['Nível III', 'II']


@pytest.mark.parametrize('rows, esperado', [
    ([['Nível', 'A', 'B'], ['I', '1 000,00 900,00', '1 100,00 950,00']], 'há dois valores na mesma célula'),
    ([['Nível', 'A'], ['I', '1 000,00'], ['', '900,00']], 'há valores numa linha sem designação'),
    ([['', 'A'], ['Nível 1 Nível 2', '1 000,00']], 'há vários níveis na mesma célula'),
    ([['Nível', 'A'], ['I', '1 000,00'], ['', 'Subtotal 900,00']], ''),
    # Uma linha com outro rótulo não é uma linha sem designação (ITA, CARRISTUR, CNIS).
    ([['', 'Categoria', 'A'], ['Embalador', '1.ª', '1 024,50'], ['', '2.ª', '1 000,50']], ''),
    ([['', '', 'Nível 0'], ['Condutor', 'A-0', '1 196,37 €'], ['', 'A-1', '1 221,90 €']], ''),
    ([['', 'Nível', 'Valor'], ['', '4', '1 042,02 €']], ''),
    # Rótulos em escada (SCML): todos na linha do primeiro valor.
    ([['', '', '', ''], ['Nível 1', 'Nível 2 e 3', '4', '1 042,02 €']], 'há vários níveis na mesma linha'),
    ([['', '', ''], ['Escalões', 'Nível 0', 'Nível 1'], ['A', '900,00', '950,00']], ''),
    ([['Categoria', 'Ingresso', '2026'], ['TMA', '1 671,53', '3 254,75 3 071,54']],
     'há vários valores numa célula para um só noutra da mesma linha'),
])
def test_duvidas_sobre_a_propria_grelha(rows, esperado):
    assert doubts(rows) == esperado


class _Pagina:
    rects = ()

    def __init__(self, traco, palavras):
        x0, y, x1, _ = traco
        self.lines = [{'x0': x0, 'x1': x1, 'top': y - .25, 'bottom': y + .25}]
        self.palavras = [dict(zip(('text', 'x0', 'top', 'x1', 'bottom'), p, strict=True)) for p in palavras]

    def extract_words(self, **_):
        return self.palavras


BRISA = _Pagina((116.8, 742.4, 149.4, 742.4), [
    ('6', 93.5, 738.5, 98.5, 748.5), ('+', 101, 738.5, 106.7, 748.5), ('(', 111.3, 738.5, 114.6, 748.5),
    ('n', 118.9, 731.8, 123.9, 741.8), ('-', 126.4, 732.8, 129.8, 742.8), ('500', 132.3, 731.8, 147.3, 741.8),
    (')', 151.3, 738.9, 154.6, 748.9), ('200', 125.6, 746, 140.6, 756)])
COM_FATOR = _Pagina((113.4, 764.9, 152.8, 764.9), [
    ('Rh', 90.5, 761.4, 101.6, 771.4), ('=', 104.1, 761.4, 110.8, 771.4), ('Rm', 116.1, 754.3, 129.4, 764.3),
    ('×', 131.9, 754.3, 137.6, 764.3), ('12', 140.1, 754.3, 150.1, 764.3), ('×', 155.4, 761.4, 161, 771.4),
    ('1,5', 163.5, 761.4, 176, 771.4), ('52', 117.2, 768.5, 127.2, 778.5), ('×', 129.7, 768.5, 135.3, 778.5),
    ('Hs', 137.8, 768.5, 149, 778.5)])
DENOMINADOR_A_PARTE = _Pagina((87.9, 240, 271.6, 240), [
    ('(Remuneração', 93.1, 228.8, 151.4, 238.8), ('mensal', 153.9, 228.8, 182.3, 238.8),
    ('+', 184.8, 228.8, 190.4, 238.8), ('diuturnidades)', 192.9, 228.8, 250.7, 238.8),
    ('×', 253.2, 229.8, 258.8, 239.8), ('1', 261.3, 229.8, 266.3, 239.8), ('=', 274.9, 236.9, 280.5, 246.9),
    ('Valor', 282.8, 236.9, 304.5, 246.9), ('hora', 307, 236.9, 324.7, 246.9), ('normal', 327.2, 236.9, 355.6, 246.9),
    ('30', 174.7, 244.4, 184.7, 254.4)])


@pytest.mark.parametrize('pagina, esperado', [
    (BRISA, '6 + ((n - 500) / 200)'), (COM_FATOR, 'Rh = ((Rm × 12) / (52 × Hs)) × 1,5'),
    (DENOMINADOR_A_PARTE, '((Remuneração mensal + diuturnidades) × 1) / 30 = Valor hora normal')])
def test_fracao_com_traco_escreve_se_numa_linha(pagina, esperado):
    assert [f['text'] for f in fractions(pagina)] == [esperado]


def test_termo_incompleto_nao_se_escreve():
    incompleta = _Pagina((113.4, 764.9, 152.8, 764.9), [p for p in (
        ('Rm', 116.1, 754.3, 129.4, 764.3), ('x', 131.9, 754.3, 137.6, 764.3), ('12', 140.1, 754.3, 150.1, 764.3),
        ('x', 129.7, 768.5, 135.3, 778.5), ('HS', 137.8, 768.5, 149, 778.5))])
    assert [f['text'] for f in fractions(incompleta)] == [None]


def test_fracao_ocupa_o_lugar_do_texto_e_do_denominador_solto():
    found = fractions(DENOMINADOR_A_PARTE)
    items = [('a', '(Remuneração mensal + diuturnidades) × 1 = Valor hora normal', 229, 246), ('b', '30', 244, 255),
             ('c', 'Texto seguinte', 300, 310)]
    assert place_fractions(items, found) == ({'a': [(found[0]['text'],)], 'b': []}, [])
    # Dentro de um texto maior, o que está à volta mantém-se.
    placed, _ = place_fractions([('a', 'Calcula-se Rh = Rm × 12 × 1,5 52 × Hs em que Hs é', 750, 780)], fractions(COM_FATOR))
    assert placed == {'a': ['Calcula-se', ('Rh = ((Rm × 12) / (52 × Hs)) × 1,5',), 'em que Hs é']}
    # Sem correspondência exata não se mexe no texto.
    placed, unplaced = place_fractions([('a', 'Rh = Rm × 12 × 1,5 52', 750, 780)], fractions(COM_FATOR))
    assert placed == {} and len(unplaced) == 1


def test_fracao_sem_alerta_do_docling_chega_ao_markdown(tmp_path):
    """O Docling marca-a como texto normal: «mensal × 12 52 × n», sem divisão nem aviso."""
    pdf = escrever_pdf(tmp_path / 'f.pdf', [[
        (72, 700, 'A retribuição horária calcula-se assim:'), (72, 670, 'RH ='), (102, 677, 'RM × 12'),
        ('traco', 98, 673.5, 142, 673.5), (105, 663, '52 × n'), (72, 640, 'em que n é o número de horas.')]])
    document = _documento()
    for text, bottom, top in (('A retribuição horária calcula-se assim:', 698, 710), ('RH = RM × 12 52 × n', 661, 687),
                              ('em que n é o número de horas.', 638, 650)):
        document.add_text(label=DocItemLabel.TEXT, text=text, prov=_prov(70, bottom, 300, top))
    prepared = prepare(document, 'x', fractions=recover_fractions(pdf, document))
    linhas = prepared.markdown.splitlines()
    assert 'RH = (RM × 12) / (52 × n)' in linhas
    assert 'A retribuição horária calcula-se assim:' in prepared.markdown
    assert 'em que n é o número de horas.' in prepared.markdown
    assert 'FORMULA' not in {f.rule for f in prepared.findings}


def test_fracao_por_colocar_da_aviso(tmp_path):
    document = _documento()
    document.add_text(label=DocItemLabel.TEXT, text='RH = RM × 12', prov=_prov(70, 661, 300, 687))
    prepared = prepare(document, 'x', fractions={'placed': {}, 'single': set(),
                                                 'unplaced': [{'page': 1, 'text': '(RM × 12) / 52'}]})
    assert [(f.rule, f.severity) for f in prepared.findings if f.rule == 'FORMULA'] == [('FORMULA', 'warning')]


def _leitura(rows):
    return {'rows': [[[c] if c else [] for c in row] for row in rows], 'conserved': True, 'loose': '', 'direction': ''}


def test_coluna_inventada_pelo_docling_sai(tmp_path):
    """ANCIPA-SETAAB: a categoria do nível 8 estava no 9 e parte do nível 7 numa coluna a mais."""
    desenho = grelha(50, 500, [30, 170, 80], [25, 35, 25]) + [
        (55, 567, 'Nível'), (85, 567, 'Categoria'), (255, 567, 'Valor'),
        (55, 545, '8'), (85, 545, 'Cozinheiro'), (85, 530, 'Vendedor'), (255, 545, '963,00'),
        (55, 508, '9'), (85, 508, 'Conferente'), (255, 508, '945,00')]
    lido = [['Nível', 'Categoria', '', 'Valor'], ['8', 'Cozinheiro', '', '963,00'],
            ['9', 'Vendedor Conferente', '', '945,00']]
    lido[0][2], lido[0][1] = 'Categoria', ''
    _, prepared, linhas = _tabela(tmp_path, desenho, lido, (50, 500, 330, 585))
    assert linhas == [['Nível', 'Categoria', 'Valor'], ['8', 'Cozinheiro Vendedor', '963,00'],
                      ['9', 'Conferente', '945,00']]


def test_valores_ja_juntos_pelo_docling_nao_impedem_a_releitura():
    """RENA-SITAVA: o valor de ingresso das outras categorias estava na linha «TMA OOV»."""
    lido = [['', 'Categoria', 'Ingresso', '2026'], ['Linha', 'TMA', '1 671,53 1 398,67', '3 254,75'],
            ['', 'TTAE', '', '2 931,40'], ['', 'MOT', '1 135,83', '1 515,21'], ['', 'ASG', '', '1 119,95']]
    certo = _leitura([['', 'Categoria', 'Ingresso', '2026'], ['Linha', 'TMA', '1 671,53', '3 254,75'],
                      ['', 'TTAE', '1 398,67', '2 931,40'], ['', 'MOT ASG', '1 135,83', '1 515,21 1 119,95']])
    assert uneven_rows(lido) == [1] and acceptable(certo, lido)
    assert not acceptable(certo, [r[:2] + [r[2].replace(' 1 398,67', ''), r[3]] for r in lido] + [['1 398,67']])


def test_valores_juntos_sem_releitura_dao_aviso():
    document = _documento([['Categoria', 'Ingresso', '2026'], ['TMA', '1 671,53 1 398,67', '3 254,75'],
                           ['TC', 'de 900,00 € a 950,00 €', '980,00']], (50, 500, 250, 575))
    avisos = [f for f in prepare(document, 'x').findings if f.rule == 'TABLE_ROW_VALUES']
    assert [(f.severity, 'linha 2' in f.message) for f in avisos] == [('warning', True)]


def test_linhas_partidas_por_tracos_desencontrados_voltam_a_juntar_se():
    def linhas(rows):
        return _leitura(rows)['rows']
    # APFS-STTEPS: a célula do valor começa abaixo da do rótulo.
    assert rejoin(linhas([['Nível', 'Valor'], ['V', ''], ['', '1 150,00']]), [['Nível', 'Valor'], ['V', '1 150,00']]) == \
        linhas([['Nível', 'Valor'], ['V', '1 150,00']])
    # INATEL: cabeçalho em três faixas de cor.
    assert rejoin(linhas([['GRUPO', '', ''], ['', 'FUNÇÕES', 'ACESSO'], ['PROFISSIONAL', '', ''], ['A', 'b', 'c']]),
                  [['GRUPO PROFISSIONAL', 'FUNÇÕES', 'ACESSO'], ['A', 'b', 'c']]) == \
        [[['GRUPO', 'PROFISSIONAL'], ['FUNÇÕES'], ['ACESSO']], [['A'], ['b'], ['c']]]
    # Sem o Docling a confirmar, ou com colunas em comum, nada se junta.
    certo = linhas([['01', 'Chefe', '900,00'], ['', 'Adjunto', '800,00']])
    assert rejoin(certo, [['01', 'Chefe Adjunto', '900,00 800,00']]) == certo


def test_texto_que_a_grelha_ja_contem_nao_se_repete(tmp_path):
    """VIAPORTO: a última linha ficava fora da tabela do Docling e saía também em parágrafo."""
    desenho = grelha(50, 500, [100, 100], [20, 60, 60]) + [
        (55, 625, 'Nível'), (155, 625, 'Valor'), (55, 560, '6 1'), (90, 560, 'A'), (155, 560, '900,00'),
        (55, 507, 'Aumento de 2 %')]
    pdf = escrever_pdf(tmp_path / 't.pdf', [desenho])
    document = _documento([['Nível', 'Valor'], ['6', '1 A 900,00']], (50, 519, 250, 640))
    document.add_text(label=DocItemLabel.TEXT, text='Aumento de 2 %', prov=_prov(55, 505, 125, 517))
    document.add_text(label=DocItemLabel.TEXT, text='Aumento de 2 %', prov=_prov(55, 400, 125, 412))
    prepared = prepare(document, 'x', table_repairs=recover_tables(pdf, document))
    assert prepared.reread and prepared.markdown.count('Aumento de 2 %') == 2  # a célula e o parágrafo de baixo
    assert [t['node'] for t in prepared.transformations if t['stage'] == 'texto_dentro_da_tabela_relida'] == ['#/texts/0']


def test_rotulo_de_pernas_para_o_ar_le_se_direito(tmp_path):
    """MOVIJOVEM: o pdfplumber dá estas letras como direitas e lia «etnegirid arierraC»."""
    desenho = grelha(50, 500, [120, 100], [25, 25]) + [
        (55, 533, 'Categoria'), (175, 533, 'Valor'), (160, 517, 'Carreira dirigente', 'virado'), (175, 508, '900,00')]
    _, _, linhas = _tabela(tmp_path, desenho, [['Categoria', 'Valor'], ['etnegirid arierraC', '900,00']],
                           (50, 500, 270, 550))
    assert linhas == [['Categoria', 'Valor'], ['Carreira dirigente', '900,00']]


def test_letras_iguais_seguidas_em_texto_deitado_nao_sao_repeticoes(tmp_path):
    """AGERE: o «r» de outra linha fazia a ponte entre os dois de «ferramentaria»."""
    def letra(top, x0=283.0):
        return {'text': 'r', 'x0': x0, 'x1': x0 + 7, 'top': top, 'bottom': top + 2.33, 'upright': False,
                'fontname': 'F', 'size': 7, 'object_type': 'char', 'doctop': top}
    from types import SimpleNamespace
    chars = [letra(124.78), letra(122.45), letra(124.0, 350), letra(123.2, 420), letra(122.45, 283.3)]
    page = SimpleNamespace(objects={'char': chars}, chars=chars)
    import crl_markdown.audit as audit
    juntas = [c for i, c in enumerate(chars) if i not in (1, 4)]
    from unittest.mock import patch
    with patch('pdfplumber.utils.dedupe_chars', lambda _: juntas), \
            patch('pdfplumber.page.FilteredPage', lambda *_: SimpleNamespace(_objects=None)):
        assert audit.dedupe_chars(page)._objects['char'] == chars[:4]


def _clausulas(tmp_path, linhas, tracos=()):
    pdf = escrever_pdf(tmp_path / 't.pdf', [[
        (250, 660, 'Cláusula 17.ª'), (255, 648, 'Aprendizagem'), (90, 636, '(Eliminada.)'),
        (250, 624, 'Cláusula 18.ª'), (240, 612, 'Pré-oficiais'), (90, 600, '(Eliminada.)'), *tracos]])
    document = _documento(linhas, (85, 595, 345, 672))
    repairs = recover_tables(pdf, document)
    return repairs, prepare(document, 'x', table_repairs=repairs)


def test_clausulas_eliminadas_nao_sao_uma_tabela(tmp_path):
    """STCP: as cláusulas 17.ª a 20.ª ficavam sem título, dentro de uma tabela."""
    lido = [['(Eliminada.)', 'Cláusula 17.ª Aprendizagem Cláusula 18.ª'], ['(Eliminada.)', 'Pré-oficiais']]
    _, prepared = _clausulas(tmp_path, lido)
    assert '|' not in prepared.markdown
    titulos = [linha for linha in prepared.markdown.splitlines() if linha.startswith('#')]
    assert [t.lstrip('# ')[:13] for t in titulos if 'Cláusula' in t] == ['Cláusula 17.ª', 'Cláusula 18.ª']
    assert {f.rule: f.severity for f in prepared.findings}['TABLE_AS_TEXT'] == 'info'


def test_tabela_de_clausulas_com_valores_ou_tracos_continua_tabela(tmp_path):
    valores = [['Cláusula 17.ª Aprendizagem', '(Eliminada.)'], ['Cláusula 18.ª Pré-oficiais', '25,00']]
    assert _clausulas(tmp_path, valores)[0] == {}
    lido = [['(Eliminada.)', 'Cláusula 17.ª Aprendizagem Cláusula 18.ª'], ['(Eliminada.)', 'Pré-oficiais']]
    assert _clausulas(tmp_path, lido, [('traco', 85, 630, 345, 630)])[0] == {}


@pytest.mark.parametrize('marca, texto', [
    ('b)', '2.º ciclo do ensino básico'), ('c)', 'd) e e) (Mantém-se.)'), ('C)', 'Motorista de pesados.'),
    ('a.', 'Até 20 dias consecutivos')])
def test_alinea_guardada_so_no_original_nao_se_perde(marca, texto):
    document = _documento()
    grupo = document.add_list_group()
    document.add_list_item(text=texto, orig=f'{marca} {texto}', marker=marca, enumerated=True, parent=grupo,
                           prov=_prov(70, 600, 300, 612))
    # Um texto que já traz a marca não a repete.
    document.add_list_item(text=f'{marca} Outro', orig=f'{marca} Outro', marker=marca, enumerated=True, parent=grupo,
                           prov=_prov(70, 580, 300, 592))
    markdown = prepare(document, 'x').markdown.replace('\\', '')
    assert f'{marca} {texto}' in markdown and f'{marca} Outro' in markdown
    assert markdown.count(marca) == 2


def test_hifen_invisivel_sai_do_meio_das_palavras():
    document = _documento()
    document.add_text(label=DocItemLabel.TEXT, text='A flo\xadricultura e o de\xad terminado grupo.', prov=_prov(70, 600, 300, 612))
    assert 'A floricultura e o determinado grupo.' in prepare(document, 'x').markdown


def test_titulo_tomado_por_cabecalho_volta_ao_inicio_da_pagina():
    from docling_core.types.doc import ContentLayer
    document = _documento()
    document.add_text(label=DocItemLabel.TEXT, text='Texto da página.', prov=_prov(70, 600, 300, 612))
    for texto in ('Deve ler-se:', 'ANEXO II', 'Boletim do Trabalho e Emprego'):
        document.add_text(label=DocItemLabel.PAGE_HEADER, text=texto, prov=_prov(70, 700, 300, 712),
                          content_layer=ContentLayer.FURNITURE)
    markdown = prepare(document, 'x').markdown
    assert markdown.index('Deve ler-se:') < markdown.index('ANEXO II') < markdown.index('Texto da página.')
    assert 'Boletim' not in markdown


def test_traco_de_fracao_a_toda_a_largura():
    """BRISA-SETACCOP: o traço tem 308 pontos e a fórmula saía sem divisão nem aviso."""
    pagina = _Pagina((93.5, 254, 401.9, 254), [
        ('Remuneração', 200, 242, 260, 252), ('×', 263, 242, 269, 252), ('12', 272, 242, 282, 252),
        ('Período', 205, 257, 240, 267), ('×', 243, 257, 249, 267), ('52', 252, 257, 262, 267)])
    assert [f['text'] for f in fractions(pagina)] == ['(Remuneração × 12) / (Período × 52)']

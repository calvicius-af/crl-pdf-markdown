"""Reparação auxiliar de grelhas desenhadas no PDF, com prova de conservação."""

import re
import unicodedata
from collections import Counter

from .quality import Finding


def characters(text):
    return Counter(c for c in text if not c.isspace())


def _inside(obj, box):
    if obj.get('object_type') != 'char':
        return False
    x, y = (obj['x0'] + obj['x1']) / 2, (obj['top'] + obj['bottom']) / 2
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def recover_grid(page, table):
    """Ler cada região uma vez; células unidas não repetem conteúdo."""
    rows, seen = [], set()
    for row in table.rows:
        values = []
        for box in row.cells:
            if box is None or box in seen:
                values.append('')
                continue
            seen.add(box)
            area = page.filter(lambda obj, box=box: _inside(obj, box))
            values.append(area.extract_text(x_tolerance=1, y_tolerance=1,
                                           line_dir_rotated='ltr', char_dir_rotated='btt') or '')
        rows.append(values)
    original_chars = [c for c in page.chars if _inside(c, table.bbox)]
    original = ''.join(c['text'] for c in original_chars)
    unassigned = [c for c in original_chars if not c['text'].isspace()
                  and not any(_inside(c, box) for box in seen)]
    extracted = ''.join(c for row in rows for c in row) + ''.join(c['text'] for c in unassigned)
    if characters(original) != characters(extracted):
        return None
    # Separar linhas fundidas só quando categorias e valores têm o mesmo
    # número de linhas. Se não há correspondência inequívoca, manter a célula.
    expanded = []
    for row in rows:
        parts = [cell.splitlines() for cell in row]
        numeric = [len(p) for p in parts if len(p) > 1 and
                   all(re.fullmatch(r'[\d\s.,*]+|\(\*+\)', v.strip()) for v in p)]
        count = numeric[0] if numeric and len(set(numeric)) == 1 else 1
        if count > 1 and all(len(p) in {0, 1, count} for p in parts) and any(
            len(p) == count and any(re.search(r'[A-Za-zÀ-ÿ]', v) for v in p) for p in parts
        ):
            for i in range(count):
                expanded.append([p[i] if len(p) == count else p[0] if p and i == 0 else '' for p in parts])
        else:
            expanded.append([' / '.join(p) for p in parts])
    gaps = []
    for char in unassigned:
        gaps.append({'text': char['text'], 'bbox': [char['x0'], char['top'], char['x1'], char['bottom']]})
    return {'rows': expanded, 'unassigned': gaps}


def _match(item, prov, page, grids):
    """A única grelha desenhada que coincide com a tabela do Docling, se houver."""
    box = prov.bbox.to_top_left_origin(page.height)
    candidates = []
    for grid in grids:
        x0, y0, x1, y1 = grid.bbox
        overlap = max(0, min(x1, box.r) - max(x0, box.l)) * max(0, min(y1, box.b) - max(y0, box.t))
        union = (x1-x0)*(y1-y0) + (box.r-box.l)*(box.b-box.t) - overlap
        if union > 0 and overlap / union > .8:
            candidates.append(grid)
    return candidates[0] if len(candidates) == 1 else None


STUB = re.compile(r'[(\[]\s*(?:eliminad|revogad|inalterad)[ao]s?\s*\.?\s*[)\]]\s*\.?', re.IGNORECASE)


def _clauses(page, item):
    """Cláusulas eliminadas que o Docling leu como tabela: as linhas do PDF, ou None.

    Só sem qualquer traço na caixa e com uma coluna que só diz «(Eliminada.)», «(Revogada.)»
    ou «(Inalterada.)». Uma tabela de cláusulas com valores não tem essa coluna.
    """
    from .document import table_rows
    from .releitura import _letters

    rows = table_rows(item)
    columns = [[value.strip() for value in column if value.strip()] for column in zip(*rows, strict=True)]
    if len(columns) < 2 or not any(c and all(STUB.fullmatch(value) for value in c) for c in columns):
        return None
    box = item.prov[0].bbox.to_top_left_origin(page.height)
    if any(s['x0'] < box.r and s['x1'] > box.l and s['top'] < box.b and s['bottom'] > box.t
           for s in [*page.lines, *page.rects, *page.curves]):
        return None
    area = page.crop((max(0, box.l - 1), max(0, box.t - 1), min(page.width, box.r + 1),
                      min(page.height, box.b + 1)), strict=False)
    lines = [line.strip() for line in (area.extract_text(x_tolerance=1.5) or '').splitlines() if line.strip()]
    return lines if _letters(lines) == _letters(v for row in rows for v in row) else None


def _same_page(document, number, page):
    """Uma página relida depois de rodada tem outra geometria: não se compara."""
    known = document.pages.get(number)
    return known is None or known.size is None or (
        abs(known.size.width - float(page.width)) < 2 and abs(known.size.height - float(page.height)) < 2)


def _reread(page, grid, item):
    """Releitura pela grelha, só se for segura e disser algo diferente do Docling."""
    from .document import table_rows
    from .releitura import _plain, acceptable, doubts, read_grid, rejoin, trimmed

    previous = trimmed(table_rows(item))
    reading = read_grid(page, grid)
    reading['rows'] = rejoin(reading['rows'], previous)
    if not acceptable(reading, previous):
        return None
    rows = [['\n'.join(cell) for cell in row] for row in reading['rows']]
    if [[_plain(v) for v in row] for row in rows] == [[_plain(v) for v in row] for row in previous]:
        return None
    return {'rows': rows, 'unassigned': [], 'note': reading['loose'], 'verified': True,
            'direction': reading['direction'], 'doubt': doubts(rows)}


def recover_tables(pdf, document, source=None):
    """Substitui as tabelas que o Docling leu de forma diferente da grelha desenhada (ADR-0037)."""
    from .audit import abrir_pdf, dedupe_chars

    result = {}
    tables = [t for t in document.tables if len(t.prov) == 1]
    if not tables:
        return result
    with abrir_pdf(pdf, source) as source:
        pages = {}
        for item in tables:
            prov = item.prov[0]
            if not 0 < prov.page_no <= len(source.pages):
                continue
            if prov.page_no not in pages:
                page = dedupe_chars(source.pages[prov.page_no - 1])
                pages[prov.page_no] = (page, page.find_tables()
                                       if _same_page(document, prov.page_no, page) else [])
            page, grids = pages[prov.page_no]
            grid = _match(item, prov, page, grids)
            if grid is None:
                lines = _clauses(page, item) if _same_page(document, prov.page_no, page) else None
                if lines:
                    result[item.self_ref] = {'rows': [[line] for line in lines], 'as_text': True, 'page': prov.page_no}
                continue
            recovered = _reread(page, grid, item)
            if recovered is None and item.data.num_cols > 8 and len(grid.rows) > item.data.num_rows + 2:
                recovered = recover_grid(page, grid)
            if recovered:
                rows = recovered['rows']
                # O conteúdo fora da grelha é conservado em linha separada,
                # sem atribuir categoria/nível por aproximação. Continua bloqueado.
                for gap in recovered['unassigned']:
                    rows.append([gap['text']] + [''] * (len(rows[0]) - 1))
                result[item.self_ref] = {**recovered, 'page': prov.page_no,
                    'bbox': list(grid.bbox), 'page_height': float(page.height), 'source_shape': [item.data.num_rows, item.data.num_cols],
                    'repaired_shape': [len(rows), len(rows[0])], 'engine': 'pdfplumber_drawn_grid',
                    'character_conservation': True}
    return result


def recover_fractions(pdf, document, source=None):
    """Frações com traço, por página: `{'placed', 'single', 'unplaced'}` por texto do Docling."""
    from .audit import abrir_pdf, dedupe_chars
    from .document import is_formula, original_text
    from .releitura import fractions, place_fractions

    by_page = {}
    for item in document.texts:
        if len(item.prov) == 1:
            by_page.setdefault(item.prov[0].page_no, []).append(item)
    result = {'placed': {}, 'single': set(), 'unplaced': []}
    hint = re.compile(r'[×÷=]|\d\s?x\s?\d|\sx\s')
    chosen = [n for n, items in by_page.items()
              if any(is_formula(i) or hint.search(original_text(i)) for i in items)]
    if not chosen:
        return result
    with abrir_pdf(pdf, source) as source:
        for number in sorted(chosen):
            if not 0 < number <= len(source.pages):
                continue
            page = dedupe_chars(source.pages[number - 1])
            if not _same_page(document, number, page):
                continue
            found = fractions(page, [t.bbox for t in page.find_tables()])
            items = []
            for item in by_page[number]:
                box = item.prov[0].bbox.to_top_left_origin(page.height)
                items.append((item.self_ref, original_text(item), box.t, box.b))
                if is_formula(item) and not any(f['box'][1] < box.b and f['box'][3] > box.t for f in found):
                    middles = [(w['top'] + w['bottom']) / 2 for w in page.crop(
                        (max(0, box.l - 1), max(0, box.t - 1), min(page.width, box.r + 1),
                         min(page.height, box.b + 1)), strict=False).extract_words()]
                    if middles and max(middles) - min(middles) < 3.5:
                        result['single'].add(item.self_ref)
            placed, unplaced = place_fractions(items, found)
            result['placed'].update(placed)
            result['unplaced'] += [{'page': number, 'text': f['text'] or f['source']} for f in unplaced]
    return result


def verify_cell_positions(pdf_document, document, skip=()):
    """Verificar a associação geométrica quando as duas grelhas são comparáveis."""
    findings = []
    extracted = {}
    for table in document.tables:
        if len(table.prov) != 1 or table.self_ref in skip:  # já lida pela própria grelha
            continue
        prov = table.prov[0]
        page = pdf_document.pages[prov.page_no - 1]
        box = prov.bbox.to_top_left_origin(page.height)
        candidates = []
        for grid in getattr(page, '_crl_tables', []):
            x0, y0, x1, y1 = grid.bbox
            overlap = max(0, min(x1, box.r) - max(x0, box.l)) * max(0, min(y1, box.b) - max(y0, box.t))
            union = (x1-x0)*(y1-y0) + (box.r-box.l)*(box.b-box.t) - overlap
            if (union > 0 and overlap / union > .8 and len(grid.rows) == table.data.num_rows
                    and len(grid.rows[0].cells) == table.data.num_cols):
                candidates.append(grid)
        if len(candidates) != 1:
            continue
        grid = candidates[0]
        for cell in table.data.table_cells:
            if cell.bbox is None or cell.row_span != 1 or cell.col_span != 1 or not cell.text.strip():
                continue
            row, col = cell.start_row_offset_idx, cell.start_col_offset_idx
            expected = grid.rows[row].cells[col]
            if expected is None:
                continue
            actual = cell.bbox.to_top_left_origin(page.height)
            overlap = max(0, min(expected[2], actual.r) - max(expected[0], actual.l)) * max(
                0, min(expected[3], actual.b) - max(expected[1], actual.t))
            area = (actual.r-actual.l)*(actual.b-actual.t)
            if area > 0 and overlap / area < .2:
                if id(grid) not in extracted:
                    extracted[id(grid)] = grid.extract(x_tolerance=1, y_tolerance=1,
                                                       line_dir_rotated='ltr', char_dir_rotated='btt')
                expected_text = extracted[id(grid)][row][col] or ''
                def clean(value):
                    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value)).casefold()
                equal = clean(expected_text) == clean(cell.text)
                rule = 'TABLE_CELL_GEOMETRY' if equal else 'TABLE_CELL_POSITION'
                findings.append(Finding(rule, 0,
                    f'Página {prov.page_no}: célula na linha {row+1}, coluna {col+1} '
                    + ('conserva o conteúdo da grelha fonte, mas a caixa Docling diverge.' if equal else
                       'não corresponde à região da grelha desenhada no PDF. Conferir categoria/nível/valor.'),
                    'info' if equal else 'error', page=prov.page_no, node=table.self_ref,
                    bbox=tuple(actual.as_tuple()), evidence={'source_cell': expected_text, 'rendered_cell': cell.text}))
    return findings

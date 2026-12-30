"""Relê no PDF o que o Docling baralha: tabelas com traços e frações (ADR-0037).

Uma tabela só é substituída quando cada letra do PDF fica numa célula desenhada, nenhuma
letra lida pelo Docling se perde e a grelha não junta o que o Docling tinha separado. Uma
fração só é escrita quando há um traço com termos por cima e por baixo.
"""

import re
import unicodedata
from collections import Counter

EDGE = 2.5  # traços a menos desta distância são o mesmo
AMOUNT = re.compile(r'(?<![\d.,])\d{1,3}(?:[ .\u00a0]?\d{3})*,\d{2}(?!\d)')
RANGE = re.compile(rf'{AMOUNT.pattern}\s*€?\s+a\s+{AMOUNT.pattern}')
UNEVEN = 'há vários valores numa célula para um só noutra da mesma linha'


# ---------------------------------------------------------------- tabelas

def _merge(values):
    groups = []
    for value in sorted(values):
        if groups and value - groups[-1][-1] <= EDGE:
            groups[-1].append(value)
        else:
            groups.append([value])
    return [sum(group) / len(group) for group in groups]


def _direction(chars):
    """'' direito; 'sobe' lê-se de baixo para cima; 'desce', de cima para baixo; 'virado', a 180 graus."""
    chars = [c for c in chars if c['text'].strip()]
    lying = [c for c in chars if not c['upright']]
    if len(lying) * 2 <= len(chars):
        # O pdfplumber dá como direitas as letras de pernas para o ar.
        upside_down = sum(c['upright'] and c['matrix'][0] < 0 for c in chars)
        return 'virado' if upside_down * 2 > len(chars) else ''
    return 'sobe' if sum(c['matrix'][1] > 0 for c in lying) * 2 >= len(lying) else 'desce'


def _turn(box, direction, width, height):
    x0, y0, x1, y1 = box
    if direction == 'sobe':
        return height - y1, x0, height - y0, x1
    if direction == 'desce':
        return y0, width - x1, y1, width - x0
    if direction == 'virado':
        return width - x1, height - y1, width - x0, height - y0
    return box


def _box(char):
    return char['x0'], char['top'], char['x1'], char['bottom']


def _lines(chars):
    """Letras já direitas (x0, y0, x1, y1, texto, corpo) em linhas de texto."""
    lines = []
    for char in sorted(chars, key=lambda c: ((c[1] + c[3]) / 2, c[0])):
        middle = (char[1] + char[3]) / 2
        if lines and abs(middle - lines[-1][0]) < max(1.0, .3 * char[5]):
            lines[-1][1].append(char)
        else:
            lines.append((middle, [char]))
    result = []
    for _, group in lines:
        text, end = '', None
        for char in sorted(group, key=lambda c: c[0]):
            if end is not None and char[0] - end > max(.6, .12 * char[5]) and not text.endswith(' '):
                text += ' '
            text, end = text + char[4], char[2]
        text = re.sub(r'\s+', ' ', text).strip()
        if text:
            result.append(text)
    return result


def _words(chars, width, height):
    """Palavras pela ordem do PDF, cada uma com o seu sentido de leitura."""
    groups, last = [], None
    for char in chars:
        direction = _direction([char]) if char['text'].strip() else None
        box = _turn(_box(char), direction or '', width, height)
        if (direction is not None and last and last[0] == direction and abs(box[1] - last[1][1]) < 1
                and -1 < box[0] - last[1][2] < .15 * char['size']):
            groups[-1].append(char)
        else:
            groups.append([char])
        last = (direction, box) if direction is not None else None
    return groups


def _unfold(rows):
    """Separa linhas fundidas só se todas as células cheias tiverem n linhas e uma for numérica."""
    def continues(cell):
        return any(re.search(r'[^\W\d_]-$', a) or b[:1].islower() for a, b in zip(cell, cell[1:], strict=False))
    result = []
    for row in rows:
        sizes = {len(cell) for cell in row if len(cell) > 1}
        full = [cell for cell in row if cell]
        if (len(sizes) == 1 and all(len(c) == max(sizes) and not continues(c) for c in full)
                and any(all(re.fullmatch(r'[\d\s.,€%*/-]+', x) for x in c) for c in full)):
            result += [[[cell[i]] if cell else [] for cell in row] for i in range(max(sizes))]
        else:
            result.append(row)
    return result


def read_grid(page, grid):
    """Cada palavra na célula desenhada que a contém; as células unidas não repetem texto."""
    width, height = float(page.width), float(page.height)
    left, top, right, bottom = grid.bbox
    inside = [c for c in page.chars if left - .5 <= (c['x0'] + c['x1']) / 2 <= right + .5
              and top - .5 <= (c['top'] + c['bottom']) / 2 <= bottom + .5]
    direction = _direction(inside)
    boxes = [_turn(box, direction, width, height) for box in grid.cells]
    columns, lines = _merge(b[0] for b in boxes), _merge(b[1] for b in boxes)

    def nearest(value, positions):
        return min(range(len(positions)), key=lambda i: abs(positions[i] - value))
    contents, loose = [[] for _ in boxes], []
    for word in _words(inside, width, height):
        votes = Counter()
        for char in word:
            x0, y0, x1, y1 = _turn(_box(char), direction, width, height)
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            holders = [i for i, b in enumerate(boxes)
                       if b[0] - .5 <= x <= b[2] + .5 and b[1] - .5 <= y <= b[3] + .5]
            if holders:
                votes[min(holders, key=lambda i: (boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1]))] += 1
        if votes:
            contents[votes.most_common(1)[0][0]].extend(word)
        elif any(c['text'].strip() for c in word):
            loose.append(word)
    matrix = [[[] for _ in columns] for _ in lines]
    for box, chars in zip(boxes, contents, strict=True):
        turned = _direction(chars)  # rótulo vertical dentro de uma tabela direita
        matrix[nearest(box[1], lines)][nearest(box[0], columns)] += _lines(
            [(*_turn(_box(c), turned, width, height), c['text'], c['size']) for c in chars])
    read = Counter(ch for row in matrix for cell in row for line in cell for ch in line if not ch.isspace())
    read += Counter(ch for word in loose for c in word for ch in c['text'] if not ch.isspace())
    source = Counter(ch for c in inside for ch in c['text'] if not ch.isspace())
    matrix = [row for row in matrix if any(row)]
    used = [j for j in range(len(columns)) if any(row[j] for row in matrix)]
    return {'direction': direction, 'rows': _unfold([[row[j] for j in used] for row in matrix]),
            'loose': loose_text(loose), 'conserved': read == source}


def loose_text(words):
    """Texto dentro da caixa da tabela e fora das células, por exemplo uma nota de rodapé."""
    text, last = '', None
    for word in words:
        first = word[0]
        if last is not None and (abs(first['top'] - last['top']) > 1
                                 or first['x0'] - last['x1'] > .12 * first['size'] or last['text'].isspace()):
            text += ' '
        text += ''.join(c['text'] for c in word)
        last = word[-1]
    return re.sub(r'\s+', ' ', text).strip()


def _plain(value):
    return re.sub(r'\s', '', unicodedata.normalize('NFKC', value or '')).casefold()


def _letters(values):
    return Counter(ch for value in values for ch in _plain(value) if ch.isalnum())


def trimmed(rows):
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    used = [j for j in range(max(map(len, rows), default=0)) if any(row[j].strip() for row in rows)]
    return [[row[j] for j in used] for row in rows]


def _stacks(rows, previous):
    """A grelha junta numa célula o que o Docling tem em linhas diferentes: falta um traço."""
    where = {}
    for index, row in enumerate(previous):
        for value in row:
            if _plain(value):
                where.setdefault(_plain(value), set()).add(index)
    return any(len(cell) > 1 and all(_plain(x) in where for x in cell)
               and len(set().union(*(where[_plain(x)] for x in cell))) > 1 for row in rows for cell in row)


def _uneven(row):
    """Vários valores numa célula para um só noutra da mesma linha; «de X a Y» conta como um."""
    counts = {min(2, len(AMOUNT.findall(RANGE.sub('0,00', cell)))) for cell in row}
    return {1, 2} <= counts


def uneven_rows(rows):
    return [index for index, row in enumerate(rows) if _uneven(row)]


def rejoin(rows, previous):
    """Junta linhas que um traço desencontrado partiu, se o Docling as tiver juntas, célula a célula.

    Só quando duas linhas seguidas não têm colunas em comum: uma traz o rótulo e a outra o valor.
    O cabeçalho pode vir em três, por causa das faixas de cor.
    """
    known = {tuple(_plain(value) for value in row) for row in previous}

    def apart(a, b):
        return not any(x and y for x, y in zip(a, b, strict=True))
    result, index = [], 0
    while index < len(rows):
        for size in ((3, 2) if index == 0 else (2,)):
            group = rows[index:index + size]
            if len(group) < size or not any(apart(a, b) for a, b in zip(group, group[1:], strict=False)):
                continue
            joined = [[line for row in group for line in row[j]] for j in range(len(group[0]))]
            if tuple(_plain(''.join(cell)) for cell in joined) in known:
                result.append(joined)
                index += size
                break
        else:
            result.append(rows[index])
            index += 1
    return result


def acceptable(reading, previous):
    """A releitura é segura face ao que o Docling leu? `previous` já sem linhas e colunas vazias."""
    rows = reading['rows']
    if not rows or not reading['conserved'] or re.search(r'\d', reading['loose']):
        return False
    kept = [line for row in rows for cell in row for line in cell] + [reading['loose']]
    if _letters(value for row in previous for value in row) - _letters(kept):
        return False
    if reading['direction']:
        return len(rows) >= 2 and len(rows[0]) >= 2
    if uneven_rows(previous):  # o Docling já juntou valores de linhas diferentes: a grelha é melhor prova
        return len(rows) >= 2 and len(rows[0]) >= 2
    if _stacks(rows, previous) or len(rows) < len(previous):
        return False
    # Com as mesmas linhas, uma coluna a menos é uma coluna que o Docling inventou.
    return len(rows) == len(previous) or len(rows[0]) >= max(map(len, previous), default=0)


def doubts(rows):
    """Sinais de que a própria grelha pode enganar; vazio quando não há nenhum."""
    body = rows[1:]
    amounts = [[len(AMOUNT.findall(cell)) for cell in row] for row in body]
    if any(sum(count > 1 for count in row) > 1 for row in amounts):
        return 'há dois valores na mesma célula'
    if uneven_rows(body):
        return UNEVEN
    if any(any(counts) and not re.sub(r'[\s€]', '', AMOUNT.sub('', '\n'.join(row)))
           for row, counts in zip(body, amounts, strict=True)):
        return 'há valores numa linha sem designação'
    if any(any(counts) and sum(bool(re.match(r'N[ií]vel \d', cell)) for cell in row) > 1
           for row, counts in zip(body, amounts, strict=True)):
        return 'há vários níveis na mesma linha'
    if any(len(re.findall(r'\bN[ií]vel\b', cell)) > 1 for row in rows for cell in row):
        return 'há vários níveis na mesma célula'
    return ''


# --------------------------------------------------------------- frações

OPERATOR = re.compile(r'\d?[×x*+]\s?\d|\s[×x*+−-]\s|\s[×x*+−-]\d')
NUMBER = re.compile(r'\d+(?: dias)?')
DANGLING = re.compile(r'^[×x*+/](?:\s|$)|(?:^|\s)[×x*+/−-]$')


def fractions(page, avoid=()):
    """Frações com traço: `{'box', 'text', 'source'}`; `text` é None se um termo ficar incompleto."""
    words = page.extract_words(x_tolerance=1.5, use_text_flow=False)

    def middle(word):
        return (word['x0'] + word['x1']) / 2, (word['top'] + word['bottom']) / 2

    def tall(word):
        return word['bottom'] - word['top']

    def joined(group):
        return ' '.join(w['text'] for w in sorted(group, key=lambda w: w['x0']))

    def chain(group, start, step):
        """Termos seguidos ao lado do traço, com folgas até 12 pontos."""
        result = []
        for word in sorted(group, key=lambda w: w['x0'], reverse=step < 0):
            if (start - word['x1'] if step < 0 else word['x0'] - start) > 12:
                break
            result.append(word)
            start = word['x0'] if step < 0 else word['x1']
        return result

    def wrap(value):
        return value if ' ' not in value or re.fullmatch(r'\([^()]*\)', value) else f'({value})'
    result = []
    for bar in [*page.lines, *page.rects]:
        y, a, b = (bar['top'] + bar['bottom']) / 2, bar['x0'], bar['x1']
        if bar['bottom'] - bar['top'] > 1.2 or not 8 <= b - a <= 420:
            continue
        if any(t[0] - 2 <= (a + b) / 2 <= t[2] + 2 and t[1] - 2 <= y <= t[3] + 2 for t in avoid):
            continue
        over = [w for w in words if a - 2 <= middle(w)[0] <= b + 2 and w['x0'] >= a - 4 and w['x1'] <= b + 4]
        upper = [w for w in over if .2 * tall(w) < y - middle(w)[1] < 1.1 * tall(w)]
        lower = [w for w in over if .2 * tall(w) < middle(w)[1] - y < 1.2 * tall(w)]
        if not upper or not lower:
            continue
        numerator, denominator = joined(upper), joined(lower)
        if not (OPERATOR.search(numerator) or OPERATOR.search(denominator) or NUMBER.fullmatch(denominator)):
            continue
        level = [w for w in words if w not in upper and w not in lower and abs(middle(w)[1] - y) < .42 * tall(w)]
        before = chain([w for w in level if w['x1'] <= a + 3], a, -1)
        after = chain([w for w in level if w['x0'] >= b - 3], b, 1)
        used = before + upper + lower + after
        text = None
        if not DANGLING.search(numerator) and not DANGLING.search(denominator):
            text = f'{wrap(numerator)} / {wrap(denominator)}'
            if after and not after[0]['text'].startswith((')', '=', '.', ',', ';')):
                text = f'({text})'
            text = ' '.join(part for part in (joined(before), text, joined(after)) if part)
            text = re.sub(r'\( ', '(', re.sub(r' \)', ')', text))
        result.append({'box': (min(w['x0'] for w in used), min(w['top'] for w in used),
                               max(w['x1'] for w in used), max(w['bottom'] for w in used)),
                       'text': text, 'source': ' '.join(w['text'] for w in used)})
    return result


SIGNS = str.maketrans({'×': 'x', '−': '-', '–': '-', '∗': '*'})


def _symbols(text):
    return Counter(_plain(text).translate(SIGNS))


def place_fractions(items, found):
    """Onde escrever cada fração nos textos do Docling.

    `items` são `(chave, texto, topo, fundo)` da mesma página, por ordem de leitura. Devolve
    `{chave: [texto | (fração,)]}` só para os textos alterados, e as frações sem lugar certo.
    """
    parts = {key: text.split() for key, text, *_ in items}
    changed, unplaced = set(), []
    for fraction in found:
        target = _symbols(fraction['source'])
        top, bottom = fraction['box'][1] - 4, fraction['box'][3] + 4
        # Uma fração já escrita separa o texto: nunca se atravessa.
        tokens = [(key, i, token) for key, _, a, b in items if a < bottom and b > top
                  for i, token in enumerate(parts[key])]
        place = None
        if fraction['text']:
            for start in range(len(tokens)):
                seen = Counter()
                for end in range(start, len(tokens)):
                    if isinstance(tokens[end][2], tuple):
                        break
                    seen += _symbols(tokens[end][2])
                    if seen - target:
                        break
                    if seen == target:
                        place = start, end
                        break
                if place:
                    break
        if place is None:
            unplaced.append(fraction)
            continue
        for key, i, _ in tokens[place[0]:place[1] + 1]:
            parts[key][i] = None
            changed.add(key)
        key, i, _ = tokens[place[0]]
        parts[key][i] = (fraction['text'],)
    result = {}
    for key in changed:
        pieces = []
        for part in parts[key]:
            if part is None:
                continue
            if isinstance(part, tuple):
                pieces.append(part)
            elif pieces and isinstance(pieces[-1], str):
                pieces[-1] += ' ' + part
            else:
                pieces.append(part)
        result[key] = pieces
    return result, unplaced

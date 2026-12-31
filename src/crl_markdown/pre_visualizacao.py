"""Vista formatada do Markdown, só de leitura (ADR-0032, ADR-0036).

As tabelas saem numa grelha alinhada, com letra de largura fixa: uma linha do Markdown
pode ocupar várias linhas da vista. Cada linha da vista traz o número da linha do
Markdown de onde veio, para os avisos e a pesquisa apontarem para o sítio certo.
"""

import re
import textwrap

from .quality import cells

_HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
_TABLE_RULE = re.compile(r'^\s*\|?[\s:|-]+\|?\s*$')
_BULLET = re.compile(r'^(\s*)[-*+]\s+(.*)$')
_BOLD = re.compile(r'\*\*(.+?)\*\*|__(.+?)__')
_ESCAPED = re.compile(r'\\([\\`*_{}\[\]()#+\-.!|<>])')
_BREAK = re.compile(r'<br\s*/?>', re.IGNORECASE)
# Valores que se leem melhor encostados à direita: 1 234,56 €, 10 %, 4.00, -.
_NUMBER = re.compile(r'^[-−–—+]?\s*(?:\d[\d .,\u00a0]*)?\s*[%€‰]?$')


def _inline(text):
    """Tira a marcação em linha e devolve (texto, [(etiqueta, início, fim)])."""
    tags, out, last = [], '', 0
    for match in _BOLD.finditer(text):
        out += _ESCAPED.sub(r'\1', text[last:match.start()])
        inner = _ESCAPED.sub(r'\1', match.group(1) or match.group(2))
        tags.append(('negrito', len(out), len(out) + len(inner)))
        out += inner
        last = match.end()
    return out + _ESCAPED.sub(r'\1', text[last:]), tags


def _column_widths(rows, columns, width):
    """Larguras que cabem em `width` caracteres, encurtando primeiro as colunas mais largas."""
    natural = [max([1, *(len(row[c]) for row in rows)]) for c in range(columns)]
    # Abaixo da palavra mais comprida (até 14 caracteres) a célula deixa de se ler.
    minimum = [min(14, max([1, *(len(word) for row in rows for word in row[c].split())]))
               for c in range(columns)]
    for c in range(columns):
        if all(_NUMBER.match(row[c]) for row in rows[1:]):
            minimum[c] = max([minimum[c], *(min(14, len(row[c])) for row in rows[1:])])
    available = width - 3 * columns - 1
    widths = list(natural)
    while sum(widths) > available:
        candidates = [c for c in range(columns) if widths[c] > minimum[c]]
        if not candidates:
            break  # Não cabe: a vista desliza na horizontal.
        widths[max(candidates, key=lambda c: widths[c])] -= 1
    return widths


def table_lines(source, width):
    """Grelha de uma tabela. `source`: [(número da linha, texto Markdown)]."""
    rows = [(number, [_BREAK.sub(' ', _inline(c)[0]) for c in cells(line)])
            for number, line in source if not _TABLE_RULE.match(line)]
    if not rows:
        return [('', [], number) for number, _ in source]
    columns = max(1, max(len(row) for _, row in rows))
    rows = [(number, row + [''] * (columns - len(row))) for number, row in rows]
    widths = _column_widths([row for _, row in rows], columns, width)

    def rule(left, middle, right):
        return left + middle.join('─' * (w + 2) for w in widths) + right

    has_header = len(source) > 1 and bool(_TABLE_RULE.match(source[1][1]))
    result = [(rule('┌', '┬', '┐'), 'tabela', rows[0][0])]
    for index, (number, row) in enumerate(rows):
        parts = [textwrap.wrap(cell, w, break_long_words=True) or [''] for cell, w in zip(row, widths)]
        header = has_header and index == 0
        tag = 'tabela_titulo' if header else 'tabela' if index % 2 else 'tabela_par'
        for k in range(max(map(len, parts))):
            line = []
            for cell, part, w in zip(row, parts, widths):
                piece = part[k] if k < len(part) else ''
                line.append(piece.rjust(w) if not header and _NUMBER.match(cell) else piece.ljust(w))
            result.append(('│ ' + ' │ '.join(line) + ' │', tag, number))
        if header:
            result.append((rule('├', '┼', '┤'), 'tabela', source[1][0]))
    result.append((rule('└', '┴', '┘'), 'tabela', rows[-1][0]))
    return [(text, [(tag, 0, len(text))], number) for text, tag, number in result]


def preview_lines(markdown, width=100):
    """Linhas da vista: (texto, [(etiqueta, início, fim)], linha do Markdown)."""
    lines, table = [], []
    source = markdown.split('\n')
    for number, raw in enumerate([*source, None], 1):
        if raw is not None and raw.lstrip().startswith('|'):
            table.append((number, raw))
            continue
        if table:
            lines += table_lines(table, width)
            table = []
        if raw is None:
            break
        heading = _HEADING.match(raw)
        bullet = _BULLET.match(raw)
        if heading:
            text, tags = _inline(heading[2])
            lines.append((text, [(f'titulo{min(len(heading[1]), 3)}', 0, len(text)), *tags], number))
        elif raw.strip() == '<!-- image -->':
            lines.append(('[imagem]', [('discreto', 0, 8)], number))
        elif bullet:
            text, tags = _inline(bullet[2])
            prefix = bullet[1] + '• '
            lines.append((prefix + text, [(t, a + len(prefix), b + len(prefix)) for t, a, b in tags],
                          number))
        else:
            lines.append((*_inline(raw), number))
    return lines

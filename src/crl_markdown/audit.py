"""Completude e sanidade, medidas sobre o conteúdo do Markdown final."""

import re
from collections import Counter, defaultdict
from contextlib import nullcontext
from dataclasses import fields
from pathlib import Path

from .legacy import auditoria, completude, sanidade
from .quality import Finding

AMOUNT = re.compile(r"(?<![\d.,])(?:[-−–—+][ \t\u00a0]*)?(?:\d{1,3}(?:[ .\u00a0]\d{3})+|\d+)[,.]\d{2}(?!\d)")
SIGNED = re.compile(
    r"(?<![\w.,])[-−–—+][ \t\u00a0]*(?:\d{1,3}(?:[ .\u00a0]\d{3})+|\d+)(?:[.,]\d+)?"
)
FORMULA_SIGNED = re.compile(r'[-−–+][ \t\u00a0]*\d+(?:[.,]\d+)?')
CLOCK = re.compile(r'(?:[01]?\d|2[0-3])h[0-5]\dm?(?:[;,.])?')
CLOCK_BULLET = re.compile(r'[-–—][ \t\u00a0]+(?:[01]?\d|2[0-3])h[0-5]\dm?(?=$|[\s;,.])')

MONTH = r'(?:janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)'
# «– 25 de abril» numa lista de feriados e «– 1.ª classe»: o traço é marca de lista.
DATE_OR_ORDINAL = re.compile(
    rf'[-–—][ \t\u00a0]*\d{{1,2}}(?:\s*\.?\s*[ºª°](?!\s*C\b)|\s+de\s+{MONTH}\b)', re.IGNORECASE)


def canonical_number(value: str) -> str:
    value = re.sub(r"[ \t\u00a0]", "", value).replace("−", "-").replace("–", "-").replace("—", "-")
    return value.replace(".", "") if "," in value else value.replace(".", ",")


def signed_values(text: str) -> Counter:
    values = Counter()
    for match in SIGNED.finditer(text):
        line_start = text.rfind('\n', 0, match.start()) + 1
        # Horários em listas («– 9h00m às 12h30m») não são números negativos.
        # Exigir início de linha, separação e hora válida; o sinal matemático
        # «−», sinais colados e operadores em prosa continuam a ser conferidos.
        if not text[line_start:match.start()].strip() and CLOCK_BULLET.match(text, match.start()):
            continue
        if DATE_OR_ORDINAL.match(text, match.start()):
            continue
        values[canonical_number(match.group())] += 1
    return values


def amounts(text: str) -> Counter:
    # Pontos de preenchimento não são separadores decimais/de milhares.
    # Sem esta fronteira, «Almoço........8,50 €» perde o valor na auditoria.
    text = re.sub(r"\.{3,}", " ", text)
    return Counter(canonical_number(v) for v in AMOUNT.findall(text))


class _PorIdentidade(list):
    """Lista cujo `index` é O(1); o resultado é o mesmo que o de `list.index`.

    O `dedupe_chars` do pdfplumber 0.11 termina com `sorted(..., key=chars.index)`,
    quadrático no número de caracteres: numa página densa do BTE passa de um
    segundo. Os caracteres repetidos (mesmo texto e posição) caem todos no mesmo
    grupo e só um sobrevive, por isso a primeira ocorrência por identidade dá a
    mesma ordem que a primeira ocorrência por igualdade.
    """

    def __init__(self, items):
        super().__init__(items)
        self._posicao = {}
        for posicao, item in enumerate(self):
            self._posicao.setdefault(id(item), posicao)

    def index(self, item, *args):
        return self._posicao[id(item)]


def _cobre(other, char):
    """Uma letra repetida fica por cima da outra em pelo menos 30 % da área."""
    width = min(other["x1"], char["x1"]) - max(other["x0"], char["x0"])
    height = min(other["bottom"], char["bottom"]) - max(other["top"], char["top"])
    area = (char["x1"] - char["x0"]) * (char["bottom"] - char["top"])
    return area <= 0 or (width > 0 and height > 0 and width * height >= .3 * area)


def dedupe_chars(page):
    """`page.dedupe_chars()` em tempo quase linear, sem apagar letras que não estão sobrepostas.

    O pdfplumber agrupa posições próximas em cadeia: em texto deitado ou muito pequeno, duas
    letras iguais seguidas («rr», «III») contavam como uma repetida.
    """
    from pdfplumber.page import FilteredPage
    from pdfplumber.utils import dedupe_chars as dedupe

    filtrada = FilteredPage(page, lambda x: True)
    filtrada._objects = dict(page.objects)
    chars = page.chars
    kept = dedupe(_PorIdentidade(chars))
    if len(kept) < len(chars):
        kept_ids = {id(c) for c in kept}
        places = defaultdict(list)
        for char in kept:
            places[char["text"]].append(char)
        for char in chars:
            if id(char) not in kept_ids and not any(_cobre(other, char) for other in places[char["text"]]):
                kept_ids.add(id(char))
                places[char["text"]].append(char)
        kept = [c for c in chars if id(c) in kept_ids]
    filtrada._objects["char"] = kept
    return filtrada


def _pdf_numeric_tokens(pdf: Path, document=None, list_marks=None):
    """Agrupa sinais/milhares contíguos; não concatena colunas afastadas.

    `list_marks` recebe os números antecedidos de um traço isolado no início da linha: no
    PDF não se distingue a marca de lista de um sinal («FRV144\\n- 6 LVE»).
    """
    with abrir_pdf(pdf, document) as document:
        for page in document.pages:
            words = dedupe_chars(page).extract_words(
                x_tolerance=1, y_tolerance=1, line_dir_rotated="ltr", char_dir_rotated="btt"
            )
            tokens, grouped = [], []
            numeric_tables = None

            def same_cell(left, right):
                nonlocal numeric_tables
                if numeric_tables is None:
                    numeric_tables = page.find_tables()
                for table in numeric_tables:
                    for box in table.cells:
                        def contained(word):
                            x = (word['x0'] + word['x1']) / 2
                            y = (word['top'] + word['bottom']) / 2
                            return box[0] <= x < box[2] and box[1] <= y < box[3]
                        if contained(left) and contained(right):
                            return True
                return False
            for index, word in enumerate(words):
                value = word['text']
                # «-25 de abril» com o traço colado: marca de lista, não um negativo.
                if (re.fullmatch(r'[-–—]\d{1,2}', value) and index + 2 < len(words)
                        and words[index + 1]['text'].lower() == 'de'
                        and re.match(MONTH, words[index + 2]['text'], re.IGNORECASE)):
                    value = value[1:]
                if index:
                    previous = words[index - 1]
                    direction = word.get('direction', 'ltr')
                    if direction == 'ltr':
                        gap = word['x0'] - previous['x1']
                        aligned = abs(word['top'] - previous['top']) < 2
                    elif direction == 'btt':
                        gap = previous['top'] - word['bottom']
                        aligned = abs(word['x0'] - previous['x0']) < 2
                    else:
                        gap, aligned = 100, False
                    close = aligned and 0 <= gap <= 4 and previous.get('direction', 'ltr') == direction
                    # Espaços sobrepostos no PDF podem partir um único número
                    # em «9» + «78,49». Só reunir fragmentos numéricos com uma
                    # sobreposição subpontual na mesma linha e direção.
                    overlapping_digits = (
                        direction == previous.get('direction', 'ltr') == 'ltr'
                        and aligned and -.5 <= gap < 0
                        and bool(re.fullmatch(r'[-−–—+]?\d{1,3}', tokens[-1]))
                        and bool(re.fullmatch(r'\d{1,3}(?:[,.]\d{2})?', value))
                    )
                    close = close or overlapping_digits
                    # Um operador no fim de uma linha de prosa continua na
                    # margem esquerda seguinte; nunca unir células distantes.
                    wrapped = (direction == 'ltr' and previous['x1'] > page.width * .75
                               and word['x0'] < page.width * .3
                               and 0 <= word['top'] - previous['bottom'] <= previous['height'])
                    sign = bool(re.search(r'[-−–—+]$', tokens[-1])) and re.match(r"^\d", value)
                    clock_bullet = (previous['text'] in {'-', '–', '—'} and CLOCK.fullmatch(value)
                                    and direction == 'ltr' and aligned
                                    and not any(abs(other['top'] - previous['top']) < 2
                                                and other['x1'] <= previous['x0']
                                                for other in words[:index-1]))
                    if clock_bullet:
                        sign = False
                    # Marca de lista: traço sozinho no início da linha, separado do número
                    # («– 120 dias», «– 1 de maio»). O Markdown retira-a. Dentro de uma
                    # tabela desenhada pode ser um valor negativo e continua a contar.
                    list_mark = (sign and aligned and direction == 'ltr' and gap > 1.5
                                 and previous['text'] in {'-', '–', '—'}
                                 and not any(abs(other['top'] - previous['top']) < 2
                                             and other['x1'] <= previous['x0'] for other in words)
                                 and not same_cell(previous, word))
                    if list_mark:
                        sign = False
                        if list_marks is not None:
                            list_marks.append('-' + value)
                    # «Baião - 24 de agosto»: a mesma exceção que `signed_values`.
                    if (sign and re.fullmatch(r'\d{1,2}', value) and index + 2 < len(words)
                            and words[index + 1]['text'].lower() == 'de'
                            and re.match(MONTH, words[index + 2]['text'], re.IGNORECASE)):
                        sign = False
                    numeric_tail = re.search(r'(?<![\w.,])[-−–—+]?\d+$', tokens[-1])
                    leading_group = numeric_tail and len(re.sub(r'\D', '', numeric_tail.group())) <= 3
                    thousands = (numeric_tail and (grouped[-1] or leading_group)
                                 and re.fullmatch(r"\d{3}(?:[,.]\d{2})?[,;.)]?", value))
                    if close and direction == 'ltr':
                        # Uma fronteira de célula não é espaço de milhares
                        # nem liga um travessão isolado ao valor da outra coluna.
                        if any(min(previous['x1'], word['x0']) <= edge['x0']
                               <= max(previous['x1'], word['x0'])
                               and edge['top'] <= word['top'] < edge['bottom']
                               for edge in page.vertical_edges):
                            close = False
                    if sign and aligned and direction == 'ltr' and 4 < gap <= previous['height'] * 2:
                        close = same_cell(previous, word)
                    # Hífen colado entre dois números («2840-500», «1-15»): o
                    # Docling junta-os numa palavra e o Markdown não tem sinal.
                    # O pdfplumber, com tolerância de 1 pt, separava «-500» e
                    # contava um negativo inexistente. Só juntar abaixo da
                    # largura de um espaço, para «Saldo -9h» continuar negativo.
                    glued_hyphen = (close and direction == 'ltr' and gap <= previous['height'] * .22
                                    and re.search(r'\d$', tokens[-1])
                                    and re.match(r'[-–]\d', value))
                    if glued_hyphen or (close and (sign or thousands or overlapping_digits)) or (wrapped and sign):
                        tokens[-1] += value
                        grouped[-1] = grouped[-1] or bool(thousands)
                        continue
                tokens.append(value)
                grouped.append(False)
            yield from tokens


def pdf_signed_values(pdf: Path) -> Counter:
    result = Counter()
    for value in _pdf_numeric_tokens(pdf):
        result.update(signed_values(value))
    return result


def pdf_amounts(pdf: Path) -> Counter:
    """Auditor monetário com geometria e sinais, incluindo milhares agrupados."""
    result = Counter()
    for value in _pdf_numeric_tokens(pdf):
        result.update(amounts(value))
    return result


def abrir_pdf(pdf: Path, documento=None):
    """O documento pdfplumber já aberto, que fica por fechar a quem o abriu, ou o PDF aberto agora."""
    import pdfplumber

    return nullcontext(documento) if documento is not None else pdfplumber.open(pdf)


def abrir_duas_copias(pdf: Path):
    """Dois documentos pdfplumber do mesmo PDF, com cada página interpretada uma só vez.

    A referência da completude e a auditoria mexem nos objetos das páginas
    (sentido das letras, traços, letras escondidas) e por isso precisam cada
    uma da sua cópia. Antes, cada uma abria e interpretava o PDF de novo; a
    interpretação é a parte cara. Aqui interpreta-se uma vez e o segundo
    documento recebe uma cópia rasa de cada objeto, que é o que essas
    correções alteram. Quem chama fecha os dois.
    """
    import pdfplumber

    primeiro = pdfplumber.open(pdf)
    try:
        segundo = pdfplumber.open(pdf)
    except BaseException:
        primeiro.close()
        raise
    try:
        for origem, copia in zip(primeiro.pages, segundo.pages):
            copia._objects = {tipo: [dict(o) for o in lista] for tipo, lista in origem.objects.items()}
    except BaseException:
        primeiro.close()
        segundo.close()
        raise
    return primeiro, segundo


def text_of_pages(document, pages) -> str:
    """Texto e células que o Docling atribui às páginas indicadas."""
    if document is None or not pages:
        return ''
    parts = []
    for item, _ in document.iterate_items():
        if any(p.page_no in pages for p in getattr(item, 'prov', [])):
            parts.append(getattr(item, 'text', '') or '')
            parts.extend(cell.text for cell in getattr(getattr(item, 'data', None), 'table_cells', []))
    return '\n'.join(parts)


def audit_pdf(pdf, plain, structure, structured_text, exported_tables, *, reference=None,
              docling_document=None, plumber_document=None, ocr_pages=(), formulas=(), reread=()):
    try:
        aberto = abrir_pdf(pdf, plumber_document)
    except Exception:
        return _audit_pdf(pdf, plain, structure, structured_text, exported_tables, reference=reference)
    with aberto as document:
        try:
            signed, monetary, marks = Counter(), Counter(), []
            for value in _pdf_numeric_tokens(pdf, document, marks):
                signed.update(signed_values(value))
                monetary.update(amounts(value))
            counts = signed, monetary, marks
        except Exception:
            counts = None
        return _audit_pdf(pdf, plain, structure, structured_text, exported_tables,
                          reference=reference, shared_document=document, numeric_counts=counts,
                          docling_document=docling_document, ocr_pages=ocr_pages, formulas=formulas, reread=reread)


def _audit_pdf(
    pdf: Path,
    plain: str,
    structure: dict,
    structured_text: str,
    exported_tables: int,
    *,
    reference=None,
    shared_document=None,
    numeric_counts=None,
    docling_document=None,
    ocr_pages=(),
    formulas=(),
    reread=(),
):
    try:
        pages, blind_pages = reference if reference is not None else completude.ler_referencia(pdf)
        measure = completude.medir(pdf.stem, pages, plain)
        measure.paginas_cegas = blind_pages
    except Exception as exc:
        measure = completude.Medida(pdf.stem, erro=f"{type(exc).__name__}: {exc}")
    findings = []
    ocr_text = text_of_pages(docling_document, ocr_pages)
    ocr_values = Counter()
    marks = numeric_counts[2] if numeric_counts is not None else []
    marked_signs = sum((signed_values(v) for v in marks), Counter())
    marked_amounts = sum((amounts(v) for v in marks), Counter())
    if measure.erro:
        findings.append(
            Finding(
                "COMPLETENESS_UNAVAILABLE", 0, f"Completude não medida: {measure.erro}", "error"
            )
        )
    elif measure.veredicto != "OK":
        findings.append(
            Finding(
                "COMPLETENESS",
                0,
                f"{measure.veredicto}: cobertura {measure.cobertura:.2%}, "
                f"excesso {measure.excesso:.2%}, ordem {measure.ordem:.2%}.",
                "error" if measure.veredicto == "FALHA" else "warning",
            )
        )
    if not measure.erro and not measure.palavras_pdf:
        findings.append(
            Finding(
                "REFERENCE_EMPTY",
                0,
                "PDF sem camada textual para comparação independente; "
                "a completude do OCR não está comprovada.",
                "error",
            )
        )
    critical_missing, critical_extra = Counter(), Counter()
    if not measure.erro:
        # Palavras não detetam 25% -> 25. Conferir sinais do texto da referência,
        # removendo só mobiliário; não confundir escapes/tabelas Markdown com conteúdo.
        reference_text = "\n".join(completude.sem_mobiliario(completude._normalizar(p))[0]
                                   for p in pages)
        def symbols(text):
            return Counter(ch for ch in text if ch in "%‰€$£§<>≤≥≠±")
        def critical_values(value):
            tokens = re.findall(r"\d+(?:[.,]\d+)?\s*[%‰]", value)
            return Counter(re.sub(r"\s+", "", v).replace("−", "-").replace("–", "-").replace("—", "-") for v in tokens)

        expected_symbols = symbols(reference_text) + critical_values(reference_text)
        actual_symbols = symbols(plain) + critical_values(plain)
        try:
            expected_symbols += numeric_counts[0] if numeric_counts is not None else pdf_signed_values(pdf)
            actual_symbols += signed_values(plain)
            for formula in formulas:
                # «(n - 500) / 200» fica «n - 500 200» em linha: são dois números, não 500 200.
                if formula in plain:
                    actual_symbols -= signed_values(formula)
                    actual_symbols += Counter(canonical_number(v) for v in FORMULA_SIGNED.findall(formula))
        except Exception as exc:
            findings.append(Finding("SIGNED_VALUES_UNAVAILABLE", 0,
                                    f"Não foi possível conferir sinais numéricos: {exc}", "error"))
        critical_missing = expected_symbols - actual_symbols
        critical_extra = actual_symbols - expected_symbols - marked_signs
        if ocr_text:
            read = (symbols(ocr_text) + critical_values(ocr_text) + signed_values(ocr_text)) & critical_extra
            critical_extra -= read
            ocr_values += read
        if critical_missing or critical_extra:
            findings.append(Finding("CRITICAL_SYMBOLS", 0,
                f"Símbolos críticos em falta: {dict(critical_missing)}; "
                f"adicionais: {dict(critical_extra)}. Conferir no PDF.", "error"))
    reference = " ".join(measure.palavras_referencia)
    # A comparação monetária não pode usar palavras tokenizadas, que perdem vírgulas.
    missing_amounts, extra_amounts = Counter(), Counter()
    table_count, image_pages = None, []
    try:
        expected, actual = (numeric_counts[1] if numeric_counts is not None else pdf_amounts(pdf)), amounts(plain)
        missing_amounts, extra_amounts = expected - actual, actual - expected
        for value, count in (marked_amounts & extra_amounts).items():
            # O mesmo valor, com e sem o traço do início da linha: não há diferença a conferir.
            same = min(count, missing_amounts[value.removeprefix('-')])
            extra_amounts[value] -= same
            missing_amounts[value.removeprefix('-')] -= same
        missing_amounts, extra_amounts = +missing_amounts, +extra_amounts
        if ocr_text:
            read = amounts(ocr_text) & extra_amounts
            extra_amounts -= read
            ocr_values += read
        if missing_amounts or extra_amounts:
            findings.append(
                Finding(
                    "AMOUNTS",
                    0,
                    f"Montantes em falta: {dict(missing_amounts)}; "
                    f"montantes adicionais: {dict(extra_amounts)}.",
                    "error",
                )
            )
        table_count = auditoria.contar_tabelas_pdfplumber(pdf, document=shared_document)
        image_pages = auditoria.paginas_com_imagem(pdf, document=shared_document)
        if shared_document is not None and docling_document is not None:
            from .table_repair import verify_cell_positions
            findings.extend(verify_cell_positions(shared_document, docling_document, reread))
        for message in auditoria.divergencias(table_count, exported_tables):
            findings.append(Finding("TABLE_AUDIT", 0, message))
        if table_count and not exported_tables:
            findings.append(
                Finding(
                    "TABLES_MISSING",
                    0,
                    "O auditor deteta tabelas, mas o Markdown não contém nenhuma.",
                    "error",
                )
            )
    except Exception as exc:
        findings.append(Finding("TABLE_AUDIT_UNAVAILABLE", 0, str(exc), "error"))
    if ocr_values:
        listed = ', '.join(map(str, sorted(ocr_pages)))
        findings.append(Finding(
            "OCR_VALUES", 0, f"Página(s) {listed}: {sum(ocr_values.values())} valores e símbolos lidos por OCR "
            "numa imagem. O PDF não tem texto para os confirmar: conferir à vista.", "warning",
            page=min(ocr_pages)))
    if reference or structured_text:
        for message in sanidade.verificar(
            structure, structured_text, measure.palavras_referencia, image_pages
        ):
            rule = "STRUCTURE"
            severity = "warning"
            if message.startswith(
                (
                    sanidade.AVISO_RETIFICACAO_SEM_ARTICULADO,
                    sanidade.AVISO_DECLARATIVO_SEM_ARTICULADO,
                    sanidade.AVISO_ALTERACAO_SALARIAL_SEM_ARTICULADO,
                )
            ):
                severity = "info"
            findings.append(Finding(rule, 0, message, severity))
    report = {field.name: getattr(measure, field.name) for field in fields(measure)}
    report = {
        key: dict(value) if isinstance(value, Counter) else value for key, value in report.items()
    }
    report.update(
        cobertura=measure.cobertura,
        excesso=measure.excesso,
        veredicto=measure.veredicto,
        reference_engine="PDFium",
        fallback_pages=measure.paginas_cegas,
        reference_independent=not bool(measure.paginas_cegas),
        audited_content="final_markdown_visible_text",
        critical_symbols_missing=dict(critical_missing),
        critical_symbols_extra=dict(critical_extra),
        amounts_missing=dict(missing_amounts),
        amounts_extra=dict(extra_amounts),
        amounts_engine="pdfplumber_words_geometric",
        reference_tables=table_count,
    )
    # Evidência navegável: manter o desacordo e as passagens fonte, mesmo
    # quando a correspondência é agregada e não se pode atribuir uma célula.
    disputed = set(missing_amounts) | set(extra_amounts) | set(critical_missing) | set(critical_extra)
    if disputed and not measure.erro:
        numeric_evidence = []
        for page_no, page_text in enumerate(pages, 1):
            for line in page_text.splitlines():
                # Comparar tokens inteiros: 500 não localiza 5000 e 8,50
                # não localiza 18,50. O sinal faz parte da evidência.
                values = set(amounts(line)) | set(signed_values(line))
                values.update(ch for ch in line if ch in "%‰€$£§<>≤≥≠±")
                values.update(re.sub(r'\s+', '', v) for v in
                              re.findall(r'\d+(?:[.,]\d+)?\s*[%‰]', line))
                hits = sorted(disputed & values)
                if hits:
                    numeric_evidence.append({'page': page_no, 'values': hits, 'source_text': line})
        report['numeric_evidence'] = numeric_evidence
    report.pop("palavras_referencia", None)
    return report, findings, completude.diagnostico([measure])

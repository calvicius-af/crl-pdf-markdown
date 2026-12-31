"""Docling → regras CCT comprovadas → Markdown legível, sem codificação temática."""

import html
import re
from collections import Counter
from dataclasses import dataclass, field

from .legacy import extractor as rules
from .legacy import extractor_docling as docling_rules
from .legacy.mobiliario import e_mobiliario, sem_prefixo_de_cabecalho
from .quality import Finding, normalize, parser
from .textrepair import repair_wrapped


@dataclass
class Prepared:
    markdown: str
    plain: str
    structure: dict
    structured_text: str
    findings: list[Finding]
    generated_headings: list[str]
    reordered: bool
    tables: int
    transformations: list[dict] = field(default_factory=list)
    formulas: dict[str, str] = field(default_factory=dict)  # nó Docling: texto em linha
    reread: set[str] = field(default_factory=set)  # tabelas lidas pela grelha do PDF


def escape_text(text: str) -> str:
    # Evita que números legais sejam renumerados pelo importador CommonMark.
    for char in "\\`*_[]<>":
        text = text.replace(char, "\\" + char)
    text = re.sub(r"^(\s*\d+)([.)])(?=\s)", r"\1\\\2", text)
    return re.sub(r"^([#>])", r"\\\1", text)


def plain_markdown(markdown: str, generated_headings=()) -> str:
    """Conteúdo visível do ficheiro FINAL, excluindo só os títulos acrescentados."""
    lines = markdown.splitlines()
    for heading in generated_headings:
        if heading in lines:
            lines.remove(heading)
    text = []
    for token in parser().parse("\n".join(lines)):
        if token.type == "inline" and token.children:
            value = ""
            for child in token.children:
                if child.type in {"text", "code_inline"}:
                    value += html.unescape(child.content)
                elif child.type in {"softbreak", "hardbreak"}:
                    value += "\n"
            text.append(value)
        elif token.type in {"code_block", "fence"}:
            text.append(token.content)
    return "\n".join(text) + "\n"


def table_rows(table, findings=None, reference_words=()) -> list[list[str]]:
    """Grelha retangular: uma célula por posição; spans não duplicam os valores."""
    # Usar table_cells, porque .grid sobrescreve silenciosamente células quando
    # o Docling atribui spans sobrepostos (Empresa Metropolitana, página 34).
    height = max(
        [table.data.num_rows] + [c.start_row_offset_idx + 1 for c in table.data.table_cells]
    )
    width = max(
        [table.data.num_cols] + [c.start_col_offset_idx + 1 for c in table.data.table_cells]
    )
    rows = [["" for _ in range(width)] for _ in range(height)]
    occupied, overlap = set(), False
    for cell in table.data.table_cells:
        position = (cell.start_row_offset_idx, cell.start_col_offset_idx)
        region = {
            (row, col)
            for row in range(cell.start_row_offset_idx, cell.end_row_offset_idx)
            for col in range(cell.start_col_offset_idx, cell.end_col_offset_idx)
        }
        overlap = overlap or bool(region & occupied)
        occupied.update(region)
        value = rules._texto_celula(repair_wrapped(html.unescape(cell.text or ""), reference_words))
        previous = rows[position[0]][position[1]]
        rows[position[0]][position[1]] = previous + " / " + value if previous else value
    if overlap and findings is not None:
        findings.append(
            Finding(
                "TABLE_OVERLAP",
                0,
                "Células com posições sobrepostas: todos os textos foram preservados, "
                "mas a correspondência entre linhas e colunas exige revisão.",
                "error",
                **item_location(table),
            )
        )
    return rows


def item_location(item):
    prov = getattr(item, 'prov', [])
    if not prov:
        return {'node': item.self_ref}
    return {'node': item.self_ref, 'page': prov[0].page_no,
            'bbox': tuple(prov[0].bbox.as_tuple())}


def table_markdown(rows: list[list[str]]) -> str:
    encoded = [[escape_text(cell).replace("|", r"\|") for cell in row] for row in rows]
    lines = ["| " + " | ".join(row) + " |" for row in encoded]
    lines.insert(1, "| " + " | ".join("---" for _ in rows[0]) + " |")
    return "\n".join(lines)


STRUCTURAL = re.compile(r"^(?:artigo|cl[aá]usula|cap[ií]tulo|t[ií]tulo|sec[çc][ãa]o|anexo)\b", re.IGNORECASE)


def original_text(item) -> str:
    """Texto do item; sem ele, o que o Docling leu no PDF.

    O Docling classifica alguns trechos como fórmula e, sem o modelo de fórmulas, deixa
    `text` vazio: só `orig` tem o conteúdo. Desapareciam fórmulas e títulos «Artigo 2.º».
    """
    return item.text or getattr(item, "orig", "") or ""


def is_formula(item) -> bool:
    """Fórmula recuperada de `orig`, em que se perde a disposição (frações, expoentes)."""
    label = getattr(getattr(item, "label", None), "value", "")
    text = original_text(item).strip()
    return (label == "formula" and not item.text and bool(re.search(r"[=×÷*/+<>≤≥]|\d\s*[-−–]\s*\d|[(]", text))
            and not STRUCTURAL.match(text))


def _lost_marker(item) -> bool:
    """O PDF tem a alínea ou o número antes do texto, e o Docling só o guardou no original."""
    marker = (getattr(item, "marker", "") or "").strip()
    original = html.unescape(getattr(item, "orig", "") or "").strip()
    return (bool(re.fullmatch(r"\d+\s*[-–—.)]|[A-Za-zà-ú][.)]|[ivxlIVXL]+\)", marker))
            and original.startswith(marker)
            and original[len(marker):].strip() == html.unescape(item.text or "").strip())


HEADING_AS_HEADER = re.compile(r'^["«“(.…)\s]*(?:ANEXO\b.{0,60}|(?:Deve|Onde se) l[eê](?:r-se)?:?)$')


def headings_as_headers(document, ordered):
    """Títulos que o Docling tomou por cabeçalho: repostos no início da sua página."""
    first, found = {}, {}
    for item in ordered:
        if getattr(item, 'prov', None):
            first.setdefault(item.prov[0].page_no, item.self_ref)
    present = {id(item) for item in ordered}
    for item in document.texts:
        if (getattr(item.label, 'value', '') == 'page_header' and len(item.prov) == 1 and id(item) not in present
                and item.prov[0].page_no in first and HEADING_AS_HEADER.match(item.text.strip())):
            found.setdefault(first[item.prov[0].page_no], []).append(item)
    return found


def item_text(item, findings, reference_words=(), content=None) -> str | None:
    from docling_core.types.doc import ListItem

    label = getattr(getattr(item, "label", None), "value", "")
    if label in {"page_header", "page_footer"}:
        return None
    text = repair_wrapped(html.unescape(original_text(item) if content is None else content), reference_words)
    # As mesmas regras estreitas de limpeza do projeto original.
    cleaned = docling_rules.limpar_texto_item(text)
    if cleaned is None:
        # Um número isolado no corpo pode ser conteúdo; a geometria/mobiliário
        # e os rótulos acima identificam cabeçalhos e rodapés de forma separada.
        if text.strip().isdigit():
            cleaned = text.strip()
        else:
            return None
    cleaned = sem_prefixo_de_cabecalho(cleaned)
    if not cleaned or e_mobiliario(cleaned):
        return None
    cleaned = docling_rules.RE_ALINEA_FUNDIDA.sub(r";\n\1", cleaned)
    if isinstance(item, ListItem):
        # O Docling pode acrescentar uma bala por cima de um marcador original.
        cleaned = re.sub(r"^[-•]\s+(?=\d+(?:\s*[-–—.)]|[A-ZÀ-Ú])|[a-zà-ú]\))", "", cleaned)
        if _lost_marker(item) and content is None:
            # «2.º ciclo» ou «d) e e)» parecem já ter marcador, mas a alínea ficou só no original.
            cleaned = item.marker.strip() + " " + cleaned
        elif docling_rules.RE_NUMERO_COLADO_LISTA.match(cleaned):
            cleaned = docling_rules.RE_NUMERO_COLADO_LISTA.sub(r"\1- ", cleaned)
        elif not (docling_rules.RE_MARCADOR_PROPRIO.match(cleaned)
                  or re.match(r"^\d+\s+a\s+\d+\s*[-–—.)]", cleaned)):
            original = html.unescape(getattr(item, "orig", "") or "").strip()
            match = re.match(r"^(\d+\s*[-–—.)]|[a-zà-ú]\)|[ivxl]+\))\s*", original)
            marker = match.group(1) if match else (getattr(item, "marker", "") or "").strip()
            if not re.fullmatch(r"\d+\s*[-–—.)]|[a-zà-ú]\)|[ivxl]+\)", marker):
                findings.append(
                    Finding(
                        "LIST_MARKER", 0, "Item de lista sem marcador recuperável; conferir no PDF."
                    )
                )
                marker = ""
            if marker:
                cleaned = marker + " " + cleaned
    return cleaned


def is_bte_margin_picture(item, document):
    """Pequeno logótipo centrado no topo, apenas em páginas identificadas como BTE."""
    from docling_core.types.doc import CoordOrigin

    if not item.prov:
        return False
    for prov in item.prov:
        page = document.pages.get(prov.page_no)
        if page is None:
            return False
        header = any(
            any(p.page_no == prov.page_no for p in text.prov)
            and (
                "Boletim do Trabalho e Emprego" in text.text
                or re.fullmatch(r"BTE\s+\d+.*", text.text)
            )
            for text in document.texts
        )
        if not header:
            return False
        box = prov.bbox.to_top_left_origin(page.size.height)
        if box.coord_origin != CoordOrigin.TOPLEFT:
            return False
        width, height = page.size.width, page.size.height
        if not (
            0 <= box.t < box.b <= height * 0.075
            and width * 0.43 <= box.l < box.r <= width * 0.57
            and (box.r - box.l) * (box.b - box.t) <= width * height * 0.005
        ):
            return False
    return True


def _inside_reread(item, repairs):
    """Texto que a tabela relida já contém: a grelha desenhada era maior do que a do Docling."""
    from .releitura import _plain

    if len(item.prov) != 1:
        return None
    prov = item.prov[0]
    value = _plain(html.unescape(original_text(item)))
    for node, repair in (repairs or {}).items():
        if not value or not repair.get('verified') or repair['page'] != prov.page_no:
            continue
        x0, top, x1, bottom = repair['bbox']
        box = prov.bbox.to_top_left_origin(repair['page_height'])
        if not (x0 <= (box.l + box.r) / 2 <= x1 and top <= (box.t + box.b) / 2 <= bottom):
            continue
        if any(value in _plain(part) for part in [*(c for row in repair['rows'] for c in row), repair['note']]):
            return node
    return None


def prepare(document, doc_id: str, *, subtype="desconhecido", reference_words=(), table_repairs=None,
            fractions=None) -> Prepared:
    from docling_core.types.doc import PictureItem, TableItem, TextItem

    from .releitura import UNEVEN, uneven_rows

    findings = []
    ordered = docling_rules._itens_ordenados(document)
    original = [item for item, _ in document.iterate_items()]
    reordered = [id(item) for item in ordered] != [id(item) for item in original]
    stream, table_data, formula_data, formulas = [], {}, {}, {}
    transformations = []
    reread = set()
    fractions = fractions or {'placed': {}, 'single': set(), 'unplaced': []}

    def add_formula(node, value):
        # Numa linha própria: a estruturação juntava-a ao parágrafo seguinte.
        key = f"CRLFORMULA{len(formula_data)} | CRLFORMULAEND"
        formula_data[key] = value
        formulas[node if node not in formulas else f'{node}#{len(formula_data)}'] = value
        stream.extend([rules.MARCA_TABELA_INI, key, rules.MARCA_TABELA_FIM])
    headers = headings_as_headers(document, ordered)
    for item in ordered:
        for header in headers.get(item.self_ref, ()):
            stream.append(header.text.strip())
            transformations.append({'stage': 'titulo_lido_como_cabecalho', 'node': header.self_ref,
                                    'before': '', 'after': header.text.strip()})
        if isinstance(item, PictureItem):
            if is_bte_margin_picture(item, document):
                continue
            page = item.prov[0].page_no if item.prov else "?"
            box = tuple(item.prov[0].bbox.as_tuple()) if item.prov else None
            findings.append(Finding("IMAGE", 0, f"Página {page}: figura sem transcrição textual.", "error",
                                    page=page if isinstance(page, int) else None,
                                    node=item.self_ref, bbox=box))
        elif isinstance(item, TableItem):
            repair = (table_repairs or {}).get(item.self_ref)
            if repair and repair.get('as_text'):
                stream.extend(row[0] for row in repair['rows'])
                transformations.append({'stage': 'clausulas_lidas_como_tabela', 'node': item.self_ref,
                                        'page': repair['page']})
                findings.append(Finding('TABLE_AS_TEXT', 0,
                    f"Página {repair['page']}: cláusulas sem conteúdo, que não são uma tabela, escritas como texto.",
                    'info', **item_location(item)))
                continue
            rows = repair['rows'] if repair else table_rows(item, findings, reference_words)
            if repair:
                if repair.get('verified'):
                    reread.add(item.self_ref)
                    rows = [[rules._texto_celula(repair_wrapped(cell, reference_words)) for cell in row]
                            for row in rows]
                transformations.append({'stage': 'reconstrucao_tabela_pdf', 'node': item.self_ref,
                                        **{k: v for k, v in repair.items() if k != 'rows'}})
                if repair.get('verified'):
                    doubt = repair.get('doubt')
                    findings.append(Finding('TABLE_RECONSTRUCTED', 0,
                        f"Página {repair['page']}: tabela lida pelas linhas desenhadas no PDF; todas as "
                        'letras conferidas.' + (f' Conferir no PDF: {doubt}.' if doubt else ''),
                        'warning' if doubt else 'info', **item_location(item)))
                else:
                    findings.append(Finding('TABLE_RECONSTRUCTED', 0,
                        f"Página {repair['page']}: grelha reconstruída por linhas desenhadas no PDF; "
                        'caracteres conferidos. Rever correspondência e importação.', 'warning',
                        **item_location(item)))
                if repair.get('unassigned'):
                    findings.append(Finding('TABLE_GRID_GAP', 0,
                        f"Página {repair['page']}: {len(repair['unassigned'])} carácter(es) fora "
                        'das células reconhecidas, conservados em linha separada. '
                        'Atribuir a célula correta antes de aprovar.', 'error', **item_location(item)))
            uneven = [] if repair and repair.get('verified') else uneven_rows(rows)
            if uneven:
                findings.append(Finding('TABLE_ROW_VALUES', 0,
                    f'Tabela {len(table_data) + 1}, linha {uneven[0] + 1}: {UNEVEN}. Conferir no PDF.',
                    'warning', **item_location(item)))
            if not rows or not any(cell for row in rows for cell in row):
                findings.append(Finding("TABLE_EMPTY", 0, "Tabela Docling sem conteúdo.", "error", **item_location(item)))
                continue
            # APSolutions (ISSUE-0016): o Docling confundiu o título da
            # cláusula e os números 1–12 omitidos com uma grelha de duas colunas.
            single = [next((value for value in row if value), "") for row in rows]
            if (
                len(rows) > 1
                and all(sum(bool(value) for value in row) <= 1 for row in rows)
                and rules._titulo_candidato(single[0])
                and all(rules.RE_MARCADOR_LISTA.match(value) for value in single[1:])
            ):
                stream.extend(single)
                findings.append(
                    Finding(
                        "TABLE_AS_TEXT",
                        0,
                        "Título e números legais numa tabela de uma célula por linha "
                        "foram recuperados como texto.",
                        "info",
                    )
                )
                continue
            key = f"CRLTABLE{len(table_data)} | CRLTABLEEND"
            table_data[key] = rows
            stream.extend([rules.MARCA_TABELA_INI, key, rules.MARCA_TABELA_FIM])
            if repair and repair.get('note'):
                stream.append(repair['note'])  # nota escrita dentro da moldura, fora das células
            if any(cell.row_span > 1 or cell.col_span > 1 for cell in item.data.table_cells):
                findings.append(
                    Finding(
                        "TABLE_SPAN",
                        0,
                        f"Tabela {len(table_data)}: células unidas; "
                        "continuações vazias preservam a grelha. Conferir no PDF.",
                        **item_location(item),
                    )
                )
        elif isinstance(item, TextItem):
            table = _inside_reread(item, table_repairs)
            if table:
                transformations.append({'stage': 'texto_dentro_da_tabela_relida', 'node': item.self_ref,
                                        'table': table, 'before': original_text(item), 'after': ''})
                continue
            if item.self_ref in fractions['placed']:
                for index, piece in enumerate(fractions['placed'][item.self_ref]):
                    if isinstance(piece, tuple):
                        add_formula(item.self_ref, html.unescape(piece[0]))
                    else:
                        # O marcador da lista só pertence ao início do texto.
                        piece = (item_text(item, findings, reference_words, piece) if index == 0
                                 else repair_wrapped(html.unescape(piece), reference_words))
                        stream.extend((piece or '').splitlines())
                transformations.append({'stage': 'fracao_pdf', 'node': item.self_ref,
                                        'before': original_text(item),
                                        'after': [p[0] if isinstance(p, tuple) else p
                                                  for p in fractions['placed'][item.self_ref]],
                                        'reason': 'traço de fração desenhado no PDF'})
                continue
            text = item_text(item, findings, reference_words)
            before = item.text or ""
            if text and is_formula(item) and item.self_ref in fractions['single']:
                add_formula(item.self_ref, " ".join(text.split()))  # no PDF também está numa só linha
                continue
            if text and is_formula(item):
                page = item.prov[0].page_no if item.prov else "?"
                findings.append(Finding("FORMULA", 0,
                    f"Página {page}: fórmula «{' '.join(text.split())[:90]}» copiada do PDF em linha; os "
                    "traços de fração e a posição dos termos perdem-se. Conferir no PDF.",
                    "warning", **item_location(item)))
                add_formula(item.self_ref, " ".join(text.split()))
                continue
            if before != (text or ""):
                transformations.append({
                    "stage": "normalizacao_item", "node": str(getattr(item, "self_ref", "")),
                    "pages": sorted({p.page_no for p in item.prov}),
                    "before": before, "after": text,
                    "reason": "mobiliario/lista/translineacao; comparar antes/depois e PDF",
                })
            if text:
                stream.extend(text.splitlines())
    warned = {f.page for f in findings if f.rule == 'FORMULA'}
    for fraction in fractions['unplaced']:
        if fraction['page'] not in warned:
            findings.append(Finding('FORMULA', 0,
                f"Página {fraction['page']}: há uma fração no PDF, «{fraction['text'][:90]}», sem o traço no "
                'Markdown. Conferir no PDF.', 'warning', page=fraction['page']))
    if not stream:
        raise RuntimeError("Docling não extraiu texto nem tabelas.")
    source = "\n".join(stream) + "\n"
    nodes, text = rules.estruturar(source, doc_id, subtipo=subtype)
    # A sanidade trabalha com texto e tabelas reais, sem placeholders internos.
    expanded = source
    for key, rows in table_data.items():
        expanded = expanded.replace(key, "\n".join(" | ".join(row) for row in rows))
    for key, formula in formula_data.items():
        expanded = expanded.replace(key, formula)
    structure, structured_text = rules.estruturar(expanded, doc_id, subtipo=subtype)

    by_id = {node["id"]: node for node in nodes["nos"]}

    def level(node):
        parent = by_id.get(node.get("pai"))
        return min(6, level(parent) + 1) if parent else 2

    output, generated = [], []
    # Uma cláusula inicial sem capítulo não pertence ao Preâmbulo. Quando
    # existem capítulos mais adiante, abrir uma divisão de topo identificável,
    # preferindo o último título nativo antes do primeiro articulado.
    has_divisions = any(n['tipo'] in {'capitulo', 'seccao'} for n in nodes['nos'])
    first_legal = next((n for n in nodes['nos'] if n['tipo'] in
                       {'capitulo', 'seccao', 'anexo', 'clausula', 'artigo'}), None)
    initial_clauses = first_legal and first_legal['tipo'] in {'clausula', 'artigo'}
    native_headings = {item.text.strip() for item in ordered
                       if getattr(getattr(item, 'label', None), 'value', '') == 'section_header'}
    opening_heading = None
    root_articulated = False
    for node in nodes["nos"]:
        if not node.get("folha", True):
            continue
        body = text[node["char_start"] : node["char_end"]].strip().splitlines()
        if node['tipo'] in {'capitulo', 'seccao', 'anexo'} or node['rotulo'] in {'ASSINATURAS', 'TEXTO CONSOLIDADO'}:
            root_articulated = False
        root_clause = has_divisions and node['tipo'] in {'clausula', 'artigo'} and not node.get('pai')
        if root_clause and not root_articulated:
            heading = '## ' + escape_text(opening_heading) if opening_heading else '## Articulado'
            output.append(heading)
            if not opening_heading:
                generated.append(heading)
            transformations.append({'stage': 'hierarquia_markdown', 'node': node['id'],
                                    'heading': heading, 'generated': not bool(opening_heading),
                                    'reason': 'Articulado inicial separado do preâmbulo; não inventar capítulo.'})
            root_articulated = True
        if node["tipo"] in {"clausula", "artigo", "capitulo", "seccao", "anexo"}:
            output.append("#" * (3 if root_clause else level(node)) + " " + escape_text(node["rotulo"]))
            body = body[1:]
        elif node["tipo"] == "preambulo":
            heading = "## Preâmbulo"
            if body and rules.RE_PREAMBULO_LINHA.fullmatch(body[0].strip()):
                heading = "## " + escape_text(body[0])
                body = body[1:]
            else:
                generated.append(heading)
            output.append(heading)
            if has_divisions and initial_clauses and body and body[-1].strip() in native_headings:
                opening_heading = body.pop().strip()
        elif node["rotulo"] in {"ASSINATURAS", "TEXTO CONSOLIDADO"}:
            heading = "## " + node["rotulo"].capitalize()
            output.append(heading)
            if body and body[0].upper() == node["rotulo"]:
                body = body[1:]
            else:
                generated.append(heading)
        for line in body:
            output.append(
                table_markdown(table_data[line]) if line in table_data
                else escape_text(formula_data.get(line, line))
            )
    markdown = normalize("\n\n".join(output) + "\n")
    plain = plain_markdown(markdown, generated)

    # Cada palavra do texto estruturado deve sobreviver à renderização.
    # A proteção das tabelas usa grelhas completas e não a versão plana com spans.
    def words(value):
        return Counter(re.findall(r"\w+", html.unescape(value)))

    if words(structured_text) != words(plain):
        findings.append(
            Finding(
                "RENDER_CONTENT",
                0,
                "Renderização alterou a contagem de palavras; rever o documento.",
                "error",
            )
        )
    return Prepared(
        markdown, plain, structure, structured_text, list({f.to_dict()['id']: f for f in findings}.values()), generated, reordered, len(table_data),
        transformations, formulas, reread
    )

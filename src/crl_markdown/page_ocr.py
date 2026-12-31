"""Reextração dirigida com Docling isolado; as páginas restantes vêm da cache verificada.

Duas operações partilham este caminho: reler páginas com OCR e rodar páginas
antes de as reextrair. A segunda serve as tabelas impressas deitadas (90 graus):
o OCR substitui o texto, mas o modelo de layout e o TableFormer continuam a ver a
página deitada e a estrutura sai trocada. Com a página marcada como rodada numa
cópia temporária do PDF, os leitores do Docling devolvem texto e imagem já
direitos; as coordenadas voltam depois ao referencial do PDF original.
"""

import json
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace

from .cache import CachedConverter
from .caminhos import display, like, longpath
from .locking import exclusive
from .models import _sha256
from .pipeline import Options, atomic_write, make_converter, run


def parse_pages(text, maximum):
    result = set()
    try:
        for part in text.split(','):
            values = [int(v.strip()) for v in part.split('-')]
            if len(values) not in {1, 2}:
                raise ValueError
            first, last = values[0], values[-1]
            if not 1 <= first <= last <= maximum:
                raise ValueError
            result.update(range(first, last + 1))
    except ValueError as error:
        raise ValueError(f'Indique páginas entre 1 e {maximum}, por exemplo 2,5-7.') from error
    return sorted(result)


ROTATIONS = (0, 90, 180, 270)


def suggest_rotation(pdf, page_no):
    """Sentido (graus, horário) que endireita o texto dominante da página; 0 se já está direito."""
    import pdfplumber

    with pdfplumber.open(pdf) as document:
        chars = [c for c in document.pages[page_no - 1].chars if not c['text'].isspace()]
    if not chars:
        return 0
    up = sum(1 for c in chars if not c['upright'] and c['matrix'][1] > 0)
    down = sum(1 for c in chars if not c['upright'] and c['matrix'][1] < 0)
    if max(up, down) * 2 <= len(chars):
        return 0
    # Texto a subir (de baixo para cima) fica direito com 90 graus no sentido horário.
    return 90 if up >= down else 270


def rotated_copy(pdf, destination, pages, angle):
    """Cópia do PDF com as páginas indicadas marcadas como rodadas; o conteúdo não muda."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(pdf))
    try:
        for number in pages:
            page = document[number - 1]
            page.set_rotation((page.get_rotation() + angle) % 360)
        document.save(str(destination))
    finally:
        document.close()
    return destination


def _to_source_frame(box, angle, display, source):
    """Coordenadas da página rodada de volta ao referencial da página original."""
    from docling_core.types.doc import BoundingBox, CoordOrigin

    bottom = box.to_bottom_left_origin(display.height)
    x0, y0, x1, y1 = bottom.l, bottom.b, bottom.r, bottom.t
    width, height = display.width, display.height
    if angle == 90:
        x0, y0, x1, y1 = height - y1, x0, height - y0, x1
    elif angle == 180:
        x0, y0, x1, y1 = width - x1, height - y1, width - x0, height - y0
    elif angle == 270:
        x0, y0, x1, y1 = y0, width - x1, y1, width - x0
    result = BoundingBox(l=x0, t=y1, r=x1, b=y0, coord_origin=CoordOrigin.BOTTOMLEFT)
    return result.to_top_left_origin(source.height) if box.coord_origin == CoordOrigin.TOPLEFT else result


def restore_frame(document, angle, sizes):
    """Repor tamanhos e caixas no referencial do PDF original (visor, auditoria e reparações)."""
    if not angle:
        return document
    for number, page in document.pages.items():
        display, source = page.size, sizes[number]
        page.size = source
        for item, _ in document.iterate_items():
            for prov in getattr(item, 'prov', []):
                if prov.page_no == number:
                    prov.bbox = _to_source_frame(prov.bbox, angle, display, source)
        for table in document.tables:
            if all(p.page_no == number for p in table.prov):
                for cell in table.data.table_cells:
                    if cell.bbox is not None:
                        cell.bbox = _to_source_frame(cell.bbox, angle, display, source)
    return document


@dataclass(frozen=True)
class PageOCROptions(Options):
    selected_pages: tuple[int, ...] = ()
    cache_directory: str = ''
    rotation: int = 0


class PageOCRConverter:
    def __init__(self, options, native):
        self.options = options
        self.native = native
        self.docling_version = version('docling')
        self.extraction_options = {}

    def convert(self, pdf):
        from docling_core.types.doc import DoclingDocument

        cache = Path(self.options.cache_directory)
        paths = list(cache.glob('*.docling.json'))
        if len(paths) != 1:
            raise ValueError('A cache do OCR dirigido não identifica uma única extração de base.')
        stem = paths[0].name.removesuffix('.docling.json')
        stored = json.loads((cache / (stem + '.qualidade.json')).read_text(encoding='utf-8'))
        base = CachedConverter(cache, records=[{**stored, 'source': str(pdf), 'relative_source': stem + '.pdf'}])
        original = base.convert(pdf).document
        pages = sorted(original.pages)
        selected = set(self.options.selected_pages)
        if not selected or not selected.issubset(pages):
            raise ValueError('Selecione páginas existentes no documento.')
        for item, _ in original.iterate_items():
            locations = {p.page_no for p in getattr(item, 'prov', [])}
            if locations & selected and locations - selected:
                raise ValueError('Um elemento atravessa páginas selecionadas e não selecionadas. '
                                 'Inclua todas as páginas desse elemento para conservar a unidade.')
        groups = []
        for page in pages:
            if groups and (page in selected) == (groups[-1][-1] in selected) and page == groups[-1][-1] + 1:
                groups[-1].append(page)
            else:
                groups.append([page])
        angle = self.options.rotation
        if angle not in ROTATIONS:
            raise ValueError('A rotação tem de ser 0, 90, 180 ou 270 graus.')
        documents = []
        with tempfile.TemporaryDirectory(prefix='crl-rodar-', ignore_cleanup_errors=True) as scratch:
            # A cópia rodada só existe durante a extração; a fonte e a sua
            # impressão digital continuam a ser as do PDF original.
            reading = rotated_copy(pdf, Path(scratch) / 'rodado.pdf', sorted(selected), angle) if angle else pdf
            for group in groups:
                if group[0] in selected:
                    result = self.native.convert(reading, page_range=(group[0], group[-1]))
                    if getattr(result.status, 'value', str(result.status)) != 'success':
                        raise RuntimeError('Reextração incompleta nas páginas selecionadas.')
                    document = result.document
                    if set(document.pages) != set(group):
                        raise ValueError('A numeração de páginas da reextração não corresponde à fonte.')
                    documents.append(restore_frame(document, angle,
                                                   {n: original.pages[n].size for n in group}))
                else:
                    documents.append(original.filter(page_nrs=set(group)))
        combined = DoclingDocument.concatenate(documents)
        if set(combined.pages) != set(pages):
            raise ValueError('O OCR dirigido alterou o inventário de páginas.')
        # A concatenação pode reatribuir refs; conferir conteúdo e geometria
        # das páginas reutilizadas sem depender desses identificadores internos.
        def untouched(doc):
            records = []
            for item, _ in doc.iterate_items():
                prov = getattr(item, 'prov', [])
                if prov and all(p.page_no not in selected for p in prov):
                    records.append((item.label.value, getattr(item, 'text', ''),
                                    getattr(item, 'data', None), [p.model_dump() for p in prov]))
            return records
        if untouched(original) != untouched(combined):
            raise ValueError('As páginas não selecionadas mudaram durante a composição do OCR.')
        self.extraction_options = {**asdict(self.options), 'models': display(self.options.models),
            'cache_directory': display(self.options.cache_directory),
            'operation': 'rodar_paginas' if angle else 'ocr_paginas', 'selected_pages': sorted(selected),
            'rotation': angle, 'force_full_page_ocr': bool(self.options.ocr),
            'reused_pages': sorted(set(pages) - selected), 'parent_options': base.extraction_options}
        return SimpleNamespace(status='success', document=combined)


def make_page_ocr_converter(options):
    from docling.datamodel.base_models import InputFormat
    native = make_converter(Options(ocr=options.ocr, models=options.models, offline=options.offline,
                                    timeout=options.timeout))
    if options.ocr:
        # A seleção é explícita: também os pequenos rótulos rasterizados dentro
        # de uma página com camada textual precisam de reconhecimento.
        native.format_to_options[InputFormat.PDF].pipeline_options.ocr_options.force_full_page_ocr = True
    return PageOCRConverter(options, native)


def check_ocr_models(models, *, ocr=True):
    """Distinguir uma pasta de modelos errada de outros erros do sistema de ficheiros."""
    from .models import required_files_problems
    folder = Path(models)
    if not folder.is_dir():
        raise ValueError(f'A pasta de modelos indicada não existe: {display(folder)}')
    problems = required_files_problems(folder, ocr=ocr)
    if problems:
        raise ValueError(f'A pasta de modelos não serve para {"OCR" if ocr else "reextrair"}: '
                         + '; '.join(problems) + f'. Pasta indicada: {display(folder)}')


class CorrecaoAtiva(ValueError):
    """O documento tem uma correção ativa e a pessoa ainda não aceitou pô-la de lado."""


MENSAGEM_CORRECAO_ATIVA = (
    'Este documento tem uma correção ativa. Para rodar ou reler páginas, a correção é posta '
    'de lado: fica guardada, com o seu nome e a data, e pode ser consultada em «Histórico de '
    'ocorrências…». As páginas são reextraídas a partir da extração original, nesta mesma '
    'pasta. As correções que ainda forem precisas têm de ser refeitas depois.')


def _reading_summary(path, markdown, pages):
    """Quantas tabelas com conteúdo saíram das páginas relidas, e onde começam no Markdown."""
    from docling_core.types.doc import DoclingDocument, TableItem

    tables, first = {page: 0 for page in sorted(pages)}, []
    for item, _ in DoclingDocument.load_from_json(path).iterate_items():
        page = next((p.page_no for p in getattr(item, 'prov', []) if p.page_no in pages), None)
        if page is None:
            continue
        if isinstance(item, TableItem):
            filled = [c.text for c in item.data.table_cells if c.text.strip()]
            if filled:
                tables[page] += 1
                first[:0] = [max(filled, key=len)] if sum(tables.values()) == 1 else []
        elif getattr(item, 'text', '').strip():
            first.append(item.text)

    def words(value):
        return re.sub(r'\W+', ' ', value).strip().casefold()
    lines = [words(line) for line in markdown.split('\n')]
    line = next((n for text in first[:5] if words(text)
                 for n, content in enumerate(lines, 1) if words(text)[:40] in content), 0)
    return {'tables_on_pages': tables, 'first_line': line}


def reextract_pages(output, relative_source, reviewer, models, pages, *, progress=print,
                    rotation=0, ocr=True, discard_active=False):
    """Reextrair páginas; com `discard_active`, a correção ativa é posta de lado (ADR-0031)."""
    from .revisions import (
        _record,
        current_pointer,
        has_text_edits,
        restore_active,
        set_aside_active,
    )
    from .validation import _verified

    if not pages or any(isinstance(p, bool) or not isinstance(p, int) or p < 1 for p in pages):
        raise ValueError('Indique números de página positivos.')
    if rotation not in ROTATIONS or not (rotation or ocr):
        raise ValueError('Indique OCR, uma rotação de 90, 180 ou 270 graus, ou ambos.')
    check_ocr_models(models, ocr=ocr)
    set_aside = None
    base = longpath(output).resolve()
    # Uma reextração anterior sem texto corrigido à mão é a base da seguinte: reler a página 4
    # não pode apagar o que se releu na 3 (ADR-0036).
    if (current_pointer(base, relative_source).exists()
            and has_text_edits(_verified(base, _record(base, relative_source))[2])):
        if not discard_active:
            raise CorrecaoAtiva(MENSAGEM_CORRECAO_ATIVA)
        set_aside = set_aside_active(output, relative_source, reviewer,
                                     'rotacao_de_paginas' if rotation else 'ocr_de_paginas')
    try:
        return _reextract_pages(output, relative_source, reviewer, models, pages,
                                progress=progress, rotation=rotation, ocr=ocr)
    except BaseException:
        restore_active(output, relative_source, set_aside)
        raise


def _reextract_pages(output, relative_source, reviewer, models, pages, *, progress=print,
                     rotation=0, ocr=True):
    """Reextrair as páginas indicadas, com OCR e ou rodadas; devolve a publicação e o relatório.

    O relatório devolvido traz `markdown_changed`: diz a quem pediu se o
    Markdown ficou diferente da versão anterior (o OCR sobre uma camada de
    texto correta pode não mudar nada).
    """
    from .report import write_reports
    from .revisions import (
        _identity,
        _record,
        copy_extraction,
        create_revision,
        current_pointer,
        has_text_edits,
        new_publication,
        publication_files,
    )
    from .validation import _verified

    if not pages or any(isinstance(p, bool) or not isinstance(p, int) or p < 1 for p in pages):
        raise ValueError('Indique números de página positivos.')
    if rotation not in ROTATIONS or not (rotation or ocr):
        raise ValueError('Indique OCR, uma rotação de 90, 180 ou 270 graus, ou ambos.')
    check_ocr_models(models, ocr=ocr)
    revision = create_revision(output, relative_source, reviewer)
    requested = output
    output = longpath(output).resolve()
    # A correção volta na forma de quem chamou; aqui tudo usa a forma estendida.
    revision = longpath(revision).resolve()
    meta = json.loads((revision / 'revision.json').read_text(encoding='utf-8'))
    with exclusive(output / '_auditoria/.operacao.lock'):
        document = _record(output, relative_source)
        target, report_path, report = _verified(output, document)
        if _identity(target, report_path, report) != meta['parent']:
            raise ValueError('A versão mudou. Repita o OCR a partir da versão atual.')
        if has_text_edits(report):
            raise ValueError('Há uma correção humana ativa. Reaplicar OCR exige preservar e reconciliar '
                             'essa edição; use uma nova reauditoria do original para este ensaio.')
        previous_markdown = report.get('markdown_sha256')
        publication = new_publication(revision)
        published, audit = publication_files(publication)
        options = PageOCROptions(ocr=ocr, models=Path(models), offline=True,
                                 selected_pages=tuple(sorted(set(pages))), cache_directory=str(revision / 'cache'),
                                 rotation=rotation)
        from .review_sources import resolve_source
        source = resolve_source(output, document)
        reports = run(source, publication, options,
                      converter_factory=make_page_ocr_converter, progress=progress,
                      entries_override=[(source, published.relative_to(publication))],
                      relative_sources=[relative_source], publication=True)
        updated = reports[0]
        if updated.get('state') == 'falhou':
            raise RuntimeError(updated['error'])
        if rotation:
            # A grelha desenhada de uma página deitada lê-se trocada (linhas por
            # colunas). Uma reconstrução auxiliar aí não é publicada.
            regrown = sorted({f.get('page') for f in updated.get('findings', [])
                              if f.get('rule') == 'TABLE_RECONSTRUCTED' and f.get('page') in options.selected_pages})
            if regrown:
                raise ValueError('A reconstrução auxiliar de tabelas alterou a página '
                                 + ', '.join(map(str, regrown)) + ' rodada. Nada foi publicado; '
                                 'corrija esta tabela à mão.')
        cache = revision / 'cache_ocr'
        cache.mkdir()
        meta['extraction_cache'] = 'cache_ocr'
        meta['ocr_pages'] = list(options.selected_pages) if ocr else []
        meta['reextracted_pages'] = list(options.selected_pages)
        meta['rotation'] = rotation
        meta['extraction_markdown_sha256'] = updated['markdown_sha256']
        meta['generated_headings'] = updated['generated_headings']
        atomic_write(revision / 'revision.json', json.dumps(meta, ensure_ascii=False, indent=2) + '\n')
        shutil.copy2(published, revision / 'correcao.md')
        updated['revision'] = meta
        updated['draft_sha256'] = _sha256(revision / 'correcao.md')
        saved_report = audit / (published.stem + '.qualidade.json')
        atomic_write(saved_report, json.dumps(updated, ensure_ascii=False, indent=2) + '\n')
        copy_extraction(audit, cache, published.stem)
        manifest = json.loads((publication / '_auditoria/manifest.json').read_text(encoding='utf-8'))
        manifest['documents'] = [updated]
        write_reports(manifest, publication, atomic_write)
        pointer = {'revision_id': revision.name, 'relative_source': relative_source,
                   'publication': str(publication.relative_to(output)),
                   'quality_status': updated['quality_status'],
                   'identity': _identity(published, saved_report, updated)}
        atomic_write(current_pointer(output, relative_source), json.dumps(pointer, ensure_ascii=False, indent=2) + '\n')
        from .occurrences import record_version
        record_version(output, relative_source, updated, origin='page_rotation' if rotation else 'page_ocr')
        return like(publication, requested), {
            **updated, 'markdown_changed': updated['markdown_sha256'] != previous_markdown,
            **_reading_summary(audit / (published.stem + '.docling.json'),
                               published.read_text(encoding='utf-8'), set(options.selected_pages))}

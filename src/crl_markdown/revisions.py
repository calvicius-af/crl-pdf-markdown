"""Correções versionadas: o rascunho nunca substitui uma extração ou aprovação."""

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .caminhos import display, like, longpath
from .locking import exclusive
from .models import _sha256
from .pipeline import PUBLICATION_NAME, Options, atomic_write, convert_pdf, previous_report
from .quality import cells, parser


def correction_structure(markdown, generated, doc_id, subtype):
    from .document import plain_markdown
    from .legacy import extractor as rules

    lines = markdown.splitlines()
    for title in generated:
        if title in lines:
            lines.remove(title)
    text = '\n'.join(lines)
    tokens = parser().parse(text)
    table_ranges = {t.map[0]: t.map[1] for t in tokens if t.type == 'table_open'}
    source, index = [], 0
    while index < len(lines):
        if index in table_ranges:
            end = table_ranges[index]
            source.append(rules.MARCA_TABELA_INI)
            for i in range(index, end):
                if i != index + 1:
                    source.append(' | '.join(plain_markdown(c).strip() for c in cells(lines[i])))
            source.append(rules.MARCA_TABELA_FIM)
            index = end
        else:
            source.append(plain_markdown(re.sub(r'^#{1,6}\s+', '', lines[index])).strip())
            index += 1
    return rules.estruturar('\n'.join(source), doc_id, subtipo=subtype)


def _record(output, relative):
    from .validation import _load
    matches = [d for d in _load(output)['documents'] if d['relative_source'] == relative]
    if len(matches) != 1:
        raise ValueError('Documento não encontrado de forma única no lote.')
    return matches[0]


def _identity(target, report_path, report):
    return {**{k: report[k] for k in ('source_sha256', 'markdown_sha256')},
            'report_sha256': _sha256(report_path)}


def table_signature(markdown):
    from .document import plain_markdown
    lines = markdown.splitlines()
    tables = []
    for token in parser().parse(markdown):
        if token.type == 'table_open':
            start, end = token.map
            tables.append([[plain_markdown(cell).strip() for cell in cells(lines[i])]
                           for i in range(start, end) if i != start + 1])
    return hashlib.sha256(json.dumps(tables, ensure_ascii=False).encode()).hexdigest()


def new_publication(revision):
    """Pasta de uma nova publicação da correção, com nome curto (ADR-0026)."""
    return Path(revision) / ('pub-' + uuid4().hex[:8])


def publication_files(publication):
    """Markdown e pasta de auditoria de uma publicação, com o nome fixo `doc`."""
    publication = Path(publication)
    return publication / (PUBLICATION_NAME + '.md'), publication / '_auditoria/documentos'


def copy_extraction(audit, cache, stem):
    """Copiar a extração verificada para a cache da correção, com o nome fixo."""
    for suffix in ('.docling.json', '.docling.md', '.qualidade.json'):
        shutil.copy2(Path(audit) / (stem + suffix), Path(cache) / (PUBLICATION_NAME + suffix))


def current_pointer(output, relative):
    from .validation import _key
    return Path(output) / '_auditoria/versoes' / (_key(relative) + '.json')


def active_version(output, document):
    output = Path(output).resolve()
    pointer = current_pointer(output, document['relative_source'])
    if not pointer.exists():
        return None
    data = json.loads(pointer.read_text(encoding='utf-8'))
    base = (output / data['publication']).resolve()
    allowed = (output / '_auditoria/correcoes').resolve()
    if not base.is_relative_to(allowed):
        raise ValueError('Versão de correção fora da pasta permitida.')
    target, audit = publication_files(base)
    report_path = audit / (PUBLICATION_NAME + '.qualidade.json')
    from .review_sources import resolve_source
    report = previous_report(resolve_source(output, document), target, audit)
    if (report is None or report['source_sha256'] != document['source_sha256']
            or _identity(target, report_path, report) != data['identity']):
        raise ValueError('A versão corrigida mudou ou perdeu integridade. Reaudite e confira de novo.')
    return target, report_path, report


def set_aside_active(output, relative_source, reviewer, reason):
    """Põe de lado a correção ativa: a extração original volta a ser a base (ADR-0031).

    A correção não se apaga: a pasta da revisão fica como está, a versão corrigida já
    está no histórico de ocorrências, e fica um registo com responsável, data e motivo.
    Devolve o que `restore_active` precisa para desfazer, se a operação seguinte falhar.
    """
    from .occurrences import _folder

    if not reviewer.strip():
        raise ValueError('Indique o responsável.')
    output = longpath(output).resolve()
    with exclusive(output / '_auditoria/.operacao.lock'):
        pointer = current_pointer(output, relative_source)
        if not pointer.exists():
            return None
        data = json.loads(pointer.read_text(encoding='utf-8'))
        record = {'schema': 1, 'relative_source': relative_source, 'reviewer': reviewer.strip(),
                  'at_utc': datetime.now(timezone.utc).isoformat(), 'reason': reason,
                  'revision_id': data.get('revision_id'), 'publication': data.get('publication'),
                  'markdown_sha256': data['identity']['markdown_sha256'], 'pointer': data}
        path = _folder(output, relative_source) / 'postas_de_lado' / (uuid4().hex[:12] + '.json')
        atomic_write(path, json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        pointer.unlink()
        return path, data


def restore_active(output, relative_source, set_aside):
    """Repõe a correção posta de lado quando a operação que a pediu não terminou."""
    if set_aside is None:
        return
    path, data = set_aside
    output = longpath(output).resolve()
    with exclusive(output / '_auditoria/.operacao.lock'):
        atomic_write(current_pointer(output, relative_source),
                     json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        Path(path).unlink(missing_ok=True)


def extraction_digest(report):
    """SHA-256 do Markdown tal como saiu da extração (ou reextração) que serve de base."""
    revision = report.get('revision')
    return revision.get('extraction_markdown_sha256') if revision else report['markdown_sha256']


def has_text_edits(report):
    """A versão ativa tem texto corrigido à mão? Marcar falsos alarmes não muda o texto."""
    return report['markdown_sha256'] != extraction_digest(report)


def create_revision(output, relative_source, reviewer):
    from .validation import _key, _verified

    requested = output
    output = longpath(output).resolve()
    if not reviewer.strip():
        raise ValueError('Indique o responsável pela correção.')
    with exclusive(output / '_auditoria/.operacao.lock'):
        document = _record(output, relative_source)
        target, report_path, report = _verified(output, document)
        revision = output / '_auditoria/correcoes' / _key(relative_source) / uuid4().hex[:8]
        revision.mkdir(parents=True)
        cache = revision / 'cache'
        cache.mkdir()
        # A base pode ser a extração original ou uma publicação (nome `doc`).
        copy_extraction(report_path.parent, cache, report_path.name.removesuffix('.qualidade.json'))
        shutil.copy2(target, revision / 'correcao.md')
        meta = {'schema_version': 1, 'origin_output': display(output),
                'relative_source': relative_source, 'reviewer': reviewer.strip(),
                'created_at_utc': datetime.now(timezone.utc).isoformat(),
                'parent': _identity(target, report_path, report),
                'generated_headings': report.get('generated_headings', []),
                'table_signature': table_signature(target.read_text(encoding='utf-8')),
                'revision_id': revision.name,
                'extraction_markdown_sha256': extraction_digest(report)}
        atomic_write(revision / 'revision.json', json.dumps(meta, ensure_ascii=False, indent=2) + '\n')
        return like(revision, requested)


def pending_revisions(output, relative_source, reviewer, identity):
    """Rascunhos retomáveis da mesma pessoa/base, sem os publicar automaticamente."""
    from .validation import _key

    found = []
    for path in (Path(output) / '_auditoria/correcoes' / _key(relative_source)).glob('*/revision.json'):
        meta = json.loads(path.read_text(encoding='utf-8'))
        if (meta.get('relative_source') == relative_source
                and meta.get('reviewer') == reviewer.strip() and meta.get('parent') == identity
                and (path.parent / 'correcao.md').is_file()):
            found.append((meta['created_at_utc'], path.parent))
    return [path for _, path in sorted(found)]


def _apply_resolutions(report, resolutions, reviewer, changed):
    findings = {f['id']: f for f in report['findings']}
    for resolution in resolutions:
        finding = findings.get(resolution.get('finding_id'))
        if finding is None:
            raise ValueError('Ocorrência não pertence à auditoria atual da correção.')
        if (not resolution.get('notes', '').strip() or not isinstance(resolution.get('page'), int)
                or isinstance(resolution['page'], bool) or resolution['page'] < 1
                or resolution['page'] > report['pages']):
            raise ValueError('A resolução exige página válida e evidência nas notas.')
        action = resolution.get('action')
        rule = finding['rule']
        table = rule in {'TABLE_OVERLAP', 'TABLE_EMPTY', 'TABLE_GRID_GAP', 'TABLE_CELL_POSITION'}
        if action == 'falso_alarme':
            # A pessoa conferiu no PDF que o Markdown está certo e o alerta é
            # falso. Fica registado com responsável, página e notas, e a
            # ocorrência é conservada no histórico com a severidade original.
            pass
        elif action == 'corrigido_manual':
            # A pessoa corrigiu o texto e o alerta continua, porque compara com a leitura
            # automática do PDF (ADR-0040). Sem texto corrigido, não há o que declarar.
            if not (changed or report.get('text_edited')):
                raise ValueError('«Corrigido à mão» exige um texto diferente do da extração.')
        elif finding['severity'] == 'error':
            permitted = ((rule == 'IMAGE' and action == 'decorativo')
                         or (rule == 'IMAGE' and action == 'transcrito' and changed)
                         or (table and action == 'corrigido' and changed and report.get('table_content_changed')))
            if not permitted:
                raise ValueError('Este erro exige correção verificável por nova auditoria; não pode ser dispensado por nota.')
        elif action != 'conferido':
            raise ValueError('Use conferido para registar a resolução de um aviso.')
        finding['original_severity'] = finding['severity']
        finding['severity'] = 'info'
        finding['resolution'] = {**resolution, 'reviewer': reviewer,
                                 'at_utc': datetime.now(timezone.utc).isoformat()}
    report['quality_status'] = ('blocked' if any(f['severity'] == 'error' for f in findings.values())
                                else 'review' if any(f['severity'] == 'warning' for f in findings.values()) else 'passed')
    report['state'] = 'rever' if report['quality_status'] != 'passed' else 'sem_alertas_automaticos'


def audit_revision(revision, *, resolutions=()):
    from .cache import CachedConverter
    from .report import new_manifest, write_reports
    from .validation import _verified

    requested = revision
    revision = longpath(revision).resolve()
    meta = json.loads((revision / 'revision.json').read_text(encoding='utf-8'))
    # A pasta completa pode ter sido transferida para outra máquina. A origem
    # registada conserva a proveniência; a operação usa a localização atual.
    if revision.parents[1].name != 'correcoes' or revision.parents[2].name != '_auditoria':
        raise ValueError('Rascunho fora da pasta de correções.')
    output = revision.parents[3]
    if not revision.is_relative_to((output / '_auditoria/correcoes').resolve()):
        raise ValueError('Rascunho fora da pasta de correções.')
    relative = meta['relative_source']
    with exclusive(output / '_auditoria/.operacao.lock'):
        document = _record(output, relative)
        target, report_path, report = _verified(output, document)
        # Reauditar o próprio rascunho é permitido, mas uma revisão diferente
        # entretanto publicada exige nova base para não perder trabalho.
        pointer = current_pointer(output, relative)
        same_revision = pointer.exists() and json.loads(pointer.read_text(encoding='utf-8')).get('revision_id') == meta['revision_id']
        if not same_revision and _identity(target, report_path, report) != meta['parent']:
            raise ValueError('Outra revisão mudou a base. Crie uma correção a partir da versão atual.')
        draft_bytes = (revision / 'correcao.md').read_bytes()
        draft = draft_bytes.decode('utf-8')
        draft_digest = hashlib.sha256(draft_bytes).hexdigest()
        if not draft.strip():
            raise ValueError('A correção está vazia.')
        publication = new_publication(revision)
        relative_md = Path(relative).with_suffix('.md')
        published, audit = publication_files(publication)
        cache_path = (revision / meta.get('extraction_cache', 'cache')).resolve()
        if not cache_path.is_relative_to(revision):
            raise ValueError('Cache de correção fora da pasta da revisão.')
        from .review_sources import resolve_source
        source = resolve_source(output, document)
        cache = CachedConverter(cache_path, records=[{
            **report, 'source': str(source), 'relative_source': PUBLICATION_NAME + '.pdf'}])
        options_data = report.get('options', {})
        options = Options(ocr=bool(options_data.get('ocr')), offline=bool(options_data.get('offline')),
                          models=Path(options_data['models']) if options_data.get('models') else None)
        updated = convert_pdf(source, published, cache, options,
                              audit_dir=audit, markdown_override=draft,
                              generated_headings_override=meta['generated_headings'], logical_name=relative_md.stem)
        updated['revision'] = meta
        if _sha256(revision / 'correcao.md') != draft_digest:
            raise ValueError('O rascunho mudou durante a auditoria. Guarde e reaudite de novo.')
        updated['draft_sha256'] = draft_digest
        updated['text_edited'] = has_text_edits(updated)
        updated['table_content_changed'] = table_signature(draft) != meta['table_signature']
        if same_revision and report.get('draft_sha256') == draft_digest:
            replacing = {r['finding_id'] for r in resolutions}
            inherited = [f['resolution'] for f in report.get('findings', []) if f.get('resolution')
                         and f['id'] not in replacing]
            resolutions = inherited + list(resolutions)
        _apply_resolutions(updated, resolutions, meta['reviewer'],
                           updated['markdown_sha256'] != meta['parent']['markdown_sha256'])
        saved_report = audit / (PUBLICATION_NAME + '.qualidade.json')
        atomic_write(saved_report, json.dumps(updated, ensure_ascii=False, indent=2) + '\n')
        manifest = new_manifest(Path(document['source']), publication,
                                [(Path(document['source']), relative_md)], options_data)
        manifest['documents'] = [{**updated, 'relative_source': relative}]
        manifest['status'] = 'concluida'
        manifest['publication'] = True
        write_reports(manifest, publication, atomic_write)
        data = {'revision_id': meta['revision_id'], 'relative_source': relative,
                'publication': str(publication.relative_to(output)),
                'quality_status': updated['quality_status'],
                'identity': _identity(published, saved_report, updated)}
        atomic_write(pointer, json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        from .occurrences import record_version
        record_version(output, relative, updated, origin='human_revision')
        return like(publication, requested), updated

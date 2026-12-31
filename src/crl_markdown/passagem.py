"""Passa para uma pasta reauditada o trabalho humano que continua válido (ADR-0036).

Só passa o que incide sobre exatamente o mesmo PDF e o mesmo texto, e sem alertas que a
pessoa não tenha visto. Tudo o resto fica na pasta anterior e é indicado pelo nome.
"""

import json
from collections import Counter
from pathlib import Path

from .caminhos import display, longpath
from .pipeline import atomic_write

RECORD = '_auditoria/passagem.json'
TEXT_CHANGED = 'o texto mudou com as regras atuais'
NEW_ALERTS = 'há alertas que não existiam quando foi decidido'


def _signature(finding):
    return finding['rule'], finding.get('page'), finding['message']


def _open_alerts(report):
    return Counter(_signature(f) for f in report.get('findings', []) if f['severity'] != 'info')


def _carry_correction(destination, relative, target, report):
    """Repete na pasta nova a correção, com os alertas que a mesma pessoa já deu por conferidos."""
    from .revisions import audit_revision, create_revision

    reviewer = (report.get('revision') or {}).get('reviewer', '')
    revision = create_revision(destination, relative, reviewer)
    (longpath(revision) / 'correcao.md').write_bytes(target.read_bytes())
    _, updated = audit_revision(revision)
    known = {}
    for finding in report.get('findings', []):
        if finding.get('resolution'):
            known.setdefault(_signature(finding), []).append(finding['resolution'])
    resolutions = []
    for finding in updated['findings']:
        if finding['severity'] != 'info' and known.get(_signature(finding)):
            resolution = known[_signature(finding)].pop(0)
            resolutions.append({k: resolution[k] for k in ('action', 'page', 'notes') if k in resolution}
                               | {'finding_id': finding['id']})
    if resolutions:
        audit_revision(revision, resolutions=resolutions)


def carry_reviews(output, destination, *, progress=print):
    """Devolve `{'corrections': [...], 'decisions': [...], 'pending': [{document, what, reason}]}`."""
    from .revisions import active_version
    from .validation import _decision, _load, _verified, decide, review_head

    output, destination = longpath(output).resolve(), longpath(destination).resolve()
    new = {d['relative_source']: d for d in _load(destination)['documents']}
    result = {'schema': 1, 'from': display(output), 'corrections': [], 'decisions': [], 'pending': []}

    def pending(relative, what, reason):
        result['pending'].append({'document': relative, 'what': what, 'reason': reason})

    for document in _load(output)['documents']:
        relative = document['relative_source']
        if relative not in new or not document.get('quality_status'):
            continue
        what = 'decisão'
        try:
            corrected = active_version(output, document) is not None
            what = 'correção' if corrected else 'decisão'
            if not corrected and review_head(output, relative) is None:
                continue
            target, report_path, report = _verified(output, document)
            decision = _decision(output, document, report_path)
            if not corrected and decision is None:
                pending(relative, what, 'a decisão era de uma versão anterior do documento')
                continue
            if corrected:
                same = (document.get('markdown_sha256') == new[relative].get('markdown_sha256')
                        and document.get('source_sha256') == new[relative].get('source_sha256')
                        and report.get('docling_document_sha256') == new[relative].get('docling_document_sha256'))
                if not same:
                    pending(relative, what, TEXT_CHANGED if report.get('docling_document_sha256')
                            == new[relative].get('docling_document_sha256') else 'incluía páginas relidas com OCR')
                    continue
                _carry_correction(destination, relative, target, report)
                result['corrections'].append(relative)
                if decision is None:
                    continue
                what = 'decisão'
            _, _, current = _verified(destination, new[relative])
            if any(current.get(k) != report.get(k) for k in ('source_sha256', 'markdown_sha256')):
                pending(relative, what, TEXT_CHANGED)
            elif _open_alerts(current) - _open_alerts(report):
                pending(relative, what, NEW_ALERTS)
            else:
                # Quem decidiu, quando e com que notas vem da decisão original.
                original = decision.get('carried_from') or {
                    'decision_id': decision.get('decision_id'), 'date_utc': decision['date_utc'],
                    'output': display(output)}
                decide(destination, relative, reviewer=decision['reviewer'], decision=decision['decision'],
                       scope=decision['scope'], notes=decision.get('notes', ''), carried_from=original)
                result['decisions'].append(relative)
        except (ValueError, KeyError, OSError) as error:
            pending(relative, what, str(error))
    atomic_write(destination / RECORD, json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    progress(f"Passaram {len(result['decisions'])} decisões e {len(result['corrections'])} correções; "
             f"{len(result['pending'])} por repetir.")
    for item in result['pending']:
        progress(f"Por repetir ({item['what']}): {item['document']}: {item['reason']}.")
    return result


def summary(result, limit=15):
    """Texto para a pessoa, com os nomes do que tem de repetir."""
    lines = [f"Decisões que passaram: {len(result['decisions'])}.",
             f"Correções que passaram: {len(result['corrections'])}."]
    if result['pending']:
        lines += ['', f"Por repetir ({len(result['pending'])}):"]
        lines += [f"{Path(i['document']).stem} ({i['what']}): {i['reason']}." for i in result['pending'][:limit]]
        if len(result['pending']) > limit:
            lines.append(f"… e mais {len(result['pending']) - limit}.")
        lines += ['', f'Lista completa em {RECORD}. A pasta anterior mantém tudo.']
    return '\n'.join(lines)

"""Reauditar com regras novas não obriga a repetir o que continua igual (ADR-0036)."""

import dataclasses
import json
from types import SimpleNamespace

import pytest
from docling_core.types.doc import DocItemLabel, DoclingDocument, Size

from crl_markdown import pipeline
from crl_markdown.passagem import carry_reviews, summary
from crl_markdown.pipeline import Options, run
from crl_markdown.reaudit import reaudit
from crl_markdown.revisions import audit_revision, create_revision
from crl_markdown.validation import _load, decide, decision_state, deliver
from tests.pdf_sintetico import escrever_pdf, pagina_bte

NOMES = ('certo', 'corrigido', 'falso_alarme', 'por_decidir')


@pytest.fixture
def lote(tmp_path):
    source = tmp_path / 'pdfs'
    source.mkdir()
    documents = {}
    for name in NOMES:
        lines = [f'Convenção de ensaio {name}', 'Cláusula 1.ª', 'Retribuição',
                 '1- O saldo é -125,00 euros.', 'Depositado em 1 de janeiro de 2026.']
        escrever_pdf(source / f'{name}.pdf', [pagina_bte(1, lines)])
        document = DoclingDocument(name=name)
        document.add_page(page_no=1, size=Size(width=595, height=842))
        for value in lines:
            wrong = name in {'corrigido', 'falso_alarme'}
            document.add_text(label=DocItemLabel.TEXT, text=value.replace('-125,00', '125,00') if wrong else value)
        documents[name] = document
    converter = SimpleNamespace(docling_version='fixture', convert=lambda pdf: SimpleNamespace(
        status='success', document=documents[pdf.stem]))
    output = tmp_path / 'texto'
    run(source, output, Options(), converter=converter, progress=lambda _: None)

    def approve(name):
        return decide(output, f'{name}.pdf', reviewer='Pessoa A', decision='aprovado', scope='integral',
                      notes='Conferido no PDF.')
    approve('certo')
    revision = create_revision(output, 'corrigido.pdf', 'Pessoa A')
    draft = revision / 'correcao.md'
    draft.write_text(draft.read_text(encoding='utf-8').replace('125,00', '-125,00'), encoding='utf-8')
    audit_revision(revision)
    approve('corrigido')
    revision = create_revision(output, 'falso_alarme.pdf', 'Pessoa A')
    _, report = audit_revision(revision)
    audit_revision(revision, resolutions=[
        {'finding_id': f['id'], 'action': 'falso_alarme', 'page': 1, 'notes': 'Visto na página.'}
        for f in report['findings'] if f['severity'] != 'info'])
    approve('falso_alarme')
    return output


def _states(output):
    from crl_markdown.revisions import active_version
    result = {}
    for document in _load(output)['documents']:
        active = active_version(output, document)
        result[document['relative_source'].removesuffix('.pdf')] = decision_state(
            output, {**document, **(active[2] if active else {}), 'relative_source': document['relative_source']})[0]
    return result


def test_o_que_tem_o_mesmo_texto_passa_com_nome_e_data_de_quem_decidiu(lote, tmp_path):
    before = {p.relative_to(lote): p.read_bytes() for p in lote.rglob('*') if p.is_file() and p.suffix != '.lock'}
    destination, _ = reaudit(lote, jobs=1, progress=lambda _: None, include_history=True)
    result = carry_reviews(lote, destination, progress=lambda _: None)
    assert result['pending'] == []
    assert sorted(result['corrections']) == ['corrigido.pdf', 'falso_alarme.pdf']
    assert _states(destination) == {'certo': 'aprovado', 'corrigido': 'aprovado', 'falso_alarme': 'aprovado',
                                    'por_decidir': 'por_decidir'}
    record = json.loads(deliver(destination, tmp_path / 'entrega').with_suffix('.json').read_text(encoding='utf-8'))
    assert len(record['documents']) == 3
    assert '-125,00' in (tmp_path / 'entrega/documentos/corrigido.md').read_text(encoding='utf-8')
    for document in record['documents']:
        review = document['human_review']
        assert review['reviewer'] == 'Pessoa A' and review['notes'] == 'Conferido no PDF.'
        assert review['carried_from']['date_utc'] < review['date_utc']
        assert review['carried_from']['date_utc'] in (tmp_path / 'entrega/conformidade.md').read_text(encoding='utf-8')
    assert before == {p.relative_to(lote): p.read_bytes() for p in lote.rglob('*')
                      if p.is_file() and p.suffix != '.lock'}
    # Uma segunda reauditoria conserva a data da decisão original.
    again, _ = reaudit(destination, jobs=1, progress=lambda _: None, include_history=True)
    assert len(carry_reviews(destination, again, progress=lambda _: None)['decisions']) == 3
    first = json.loads(next((lote / '_auditoria/revisoes').rglob('*.json')).read_text(encoding='utf-8'))
    last = json.loads(next((again / '_auditoria/revisoes' / next(
        p.parent.name for p in (lote / '_auditoria/revisoes').rglob('*.json'))).glob('*.json')).read_text(encoding='utf-8'))
    assert last['carried_from']['date_utc'] == first['date_utc']


def test_texto_ou_alertas_novos_ficam_por_decidir_e_sao_indicados(lote, monkeypatch):
    real_prepare, real_audit = pipeline.prepare, pipeline.audit_pdf

    def prepare(document, doc_id, *args, **kwargs):
        prepared = real_prepare(document, doc_id, *args, **kwargs)
        if doc_id == 'corrigido':
            return dataclasses.replace(prepared, markdown=prepared.markdown.replace('Retribuição', 'Retribuição base'))
        return prepared

    def audit(pdf, *args, **kwargs):
        metrics, findings, body = real_audit(pdf, *args, **kwargs)
        if pdf.stem == 'certo':
            from crl_markdown.quality import Finding
            findings = [*findings, Finding('FORMULA', 0, 'Fórmula por conferir.')]
        return metrics, findings, body
    monkeypatch.setattr(pipeline, 'prepare', prepare)
    monkeypatch.setattr(pipeline, 'audit_pdf', audit)
    destination, _ = reaudit(lote, jobs=1, progress=lambda _: None, include_history=True)
    result = carry_reviews(lote, destination, progress=lambda _: None)
    reasons = {item['document']: (item['what'], item['reason']) for item in result['pending']}
    assert reasons == {'certo.pdf': ('decisão', 'há alertas que não existiam quando foi decidido'),
                       'corrigido.pdf': ('correção', 'o texto mudou com as regras atuais')}
    assert _states(destination) == {'certo': 'por_decidir', 'corrigido': 'por_decidir',
                                    'falso_alarme': 'aprovado', 'por_decidir': 'por_decidir'}
    assert 'corrigido (correção)' in summary(result)

"""Aceitação: rodar páginas num documento já corrigido, na mesma pasta (issue #78, ADR-0031).

Pelo comando real (`reextract_pages`), com o Docling substituído pela releitura da cache.
"""
import json

import pytest

from crl_markdown import page_ocr
from crl_markdown.occurrences import history
from crl_markdown.pipeline import Options, run
from crl_markdown.revisions import active_version, audit_revision, create_revision
from crl_markdown.validation import _load
from tests import worker_fakes
from tests.pdf_sintetico import escrever_pdf, pagina_bte
from tests.test_caminhos_curtos_aceitacao import FAMILIA, LINHAS, NOME, _converter


@pytest.fixture
def corrigido(tmp_path, monkeypatch):
    """Lote com uma correção humana ativa publicada."""
    fontes = tmp_path / 'f'
    (fontes / FAMILIA).mkdir(parents=True)
    escrever_pdf(fontes / FAMILIA / (NOME + '.pdf'), [pagina_bte(1, LINHAS)])
    saida = tmp_path / 'texto'
    run(fontes, saida, Options(), converter=_converter(), progress=lambda _: None)
    relative = f'{FAMILIA}/{NOME}.pdf'
    revisao = create_revision(saida, relative, 'Pessoa A')
    rascunho = revisao / 'correcao.md'
    rascunho.write_text(rascunho.read_text(encoding='utf-8').replace('125,00', '-125,00'),
                        encoding='utf-8')
    audit_revision(revisao)
    monkeypatch.setattr(page_ocr, 'check_ocr_models', lambda *a, **k: None)
    monkeypatch.setattr(page_ocr, 'make_page_ocr_converter', worker_fakes.releitura_da_cache)
    return saida, relative, revisao


def _rodar(saida, relative, **kwargs):
    return page_ocr.reextract_pages(saida, relative, 'Pessoa B', saida, [1],
                                    progress=lambda _: None, rotation=90, ocr=False, **kwargs)


def test_sem_confirmacao_a_recusa_explica_o_que_fazer(corrigido):
    saida, relative, _revisao = corrigido
    with pytest.raises(page_ocr.CorrecaoAtiva, match='posta de lado'):
        _rodar(saida, relative)


def test_com_confirmacao_reextrai_do_original_e_a_correcao_fica_no_historico(corrigido):
    saida, relative, revisao = corrigido
    documento = next(d for d in _load(saida)['documents'] if d['relative_source'] == relative)
    _alvo, _rel, corrigida = active_version(saida, documento)

    publicacao, relatorio = _rodar(saida, relative, discard_active=True)

    # A nova versão ativa parte da extração original, na mesma pasta de saída.
    alvo, _rel, ativa = active_version(saida, documento)
    assert alvo == (publicacao / 'doc.md').resolve()
    assert '-125,00' not in alvo.read_text(encoding='utf-8')
    assert relatorio['revision']['parent']['markdown_sha256'] == documento['markdown_sha256']
    # A correção posta de lado fica guardada e registada no histórico, com responsável e data.
    assert (revisao / 'correcao.md').is_file()
    dados = history(saida, relative)
    [registo] = dados['set_aside']
    assert registo['reviewer'] == 'Pessoa B'
    assert registo['revision_id'] == revisao.name
    assert registo['markdown_sha256'] == corrigida['markdown_sha256']
    assert registo['at_utc']


def test_falha_na_reextracao_repoe_a_correcao_ativa(corrigido, monkeypatch):
    saida, relative, revisao = corrigido
    apontador = next((saida / '_auditoria/versoes').glob('*.json'))
    antes = json.loads(apontador.read_text(encoding='utf-8'))

    def avaria(*args, **kwargs):
        raise RuntimeError('avaria simulada')

    monkeypatch.setattr(page_ocr, 'run', avaria)
    with pytest.raises(RuntimeError, match='avaria simulada'):
        _rodar(saida, relative, discard_active=True)
    assert json.loads(apontador.read_text(encoding='utf-8')) == antes
    assert history(saida, relative)['set_aside'] == []

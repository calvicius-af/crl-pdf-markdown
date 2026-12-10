"""Ensaios Tk da janela de conferência para as correções da rc8 (spec #66).

Correm só com `CRL_TEST_TK=1`, numa sessão gráfica (no contentor, com `xvfb-run`).
"""
import os

import pytest

from crl_markdown.review_app import ReviewWindow
from tests.conftest import tk_root
from tests.test_desktop_distribution import (
    collect_destroyed_tk_windows_on_main_thread,  # noqa: F401
)
from tests.test_revisions import damaged_output  # noqa: F401
from tests.test_validation import reviewed_output  # noqa: F401

tk_explicito = pytest.mark.skipif(os.environ.get('CRL_TEST_TK') != '1',
                                  reason='Ensaio Tk explícito numa sessão gráfica')


@tk_explicito
def test_estado_mostra_o_perfil_e_a_sua_origem(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        root.update()
        assert 'Não identificado (pelo nome do ficheiro)' in view.status.get()
    finally:
        root.destroy()


def _esperar(root, view, limite=10):
    import time
    fim = time.monotonic() + limite
    while view.busy and time.monotonic() < fim:
        root.update()
        time.sleep(.01)
    root.update()


@tk_explicito
def test_aprovado_sai_da_lista_por_omissao_e_aparece_no_filtro_aprovado(
        reviewed_output, monkeypatch):  # noqa: F811
    from tests.test_review_exchange import add_second
    add_second(reviewed_output)
    avisos = []
    monkeypatch.setattr('tkinter.messagebox.showinfo', lambda t, m, **k: avisos.append(m))
    root = tk_root()
    try:
        view = ReviewWindow(root, reviewed_output)
        assert view.decision.get() == 'Por decidir'
        assert list(view.choices['values']) == ['a.pdf', 'b.pdf']
        view.reviewer.set('Pessoa de ensaio')
        view.notes.insert('1.0', 'Avisos conferidos.')
        view.record('aprovado')
        assert 'Entregar aprovados' in view.status.get()
        view.window.destroy()

        view = ReviewWindow(root, reviewed_output)
        assert list(view.choices['values']) == ['b.pdf']
        view.decision.set('Aprovado')
        view.filter_documents()
        assert list(view.choices['values']) == ['a.pdf']
        assert 'Aprovado por Pessoa de ensaio' in view.status.get()
    finally:
        root.destroy()


@tk_explicito
def test_correcao_publicada_depois_da_aprovacao_volta_a_por_decidir(
        damaged_output, monkeypatch):  # noqa: F811
    from crl_markdown.revisions import audit_revision, create_revision
    from crl_markdown.validation import decide
    revision = create_revision(damaged_output, 'source.pdf', 'Pessoa de ensaio')
    draft = revision / 'correcao.md'
    draft.write_text(draft.read_text(encoding='utf-8').replace('125,00', '-125,00'),
                     encoding='utf-8')
    audit_revision(revision)
    decide(damaged_output, 'source.pdf', reviewer='Pessoa de ensaio', decision='aprovado',
           scope='integral', notes='Conferido.')
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        assert list(view.choices['values']) == []
        revision = create_revision(damaged_output, 'source.pdf', 'Pessoa de ensaio')
        draft = revision / 'correcao.md'
        draft.write_text(draft.read_text(encoding='utf-8') + '\nNota acrescentada.\n',
                         encoding='utf-8')
        audit_revision(revision)
        view.filter_documents()
        assert list(view.choices['values']) == ['source.pdf']
    finally:
        root.destroy()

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


@pytest.fixture(autouse=True)
def sem_dialogos_bloqueantes(monkeypatch):
    """Um diálogo real bloqueia o ensaio; cada teste diz que respostas espera."""
    def inesperado(*args, **kwargs):
        raise AssertionError(f'Diálogo inesperado: {args[:2]}')
    for nome in ('askyesno', 'askyesnocancel', 'showinfo', 'showerror', 'showwarning',
                 'askokcancel'):
        monkeypatch.setattr(f'tkinter.messagebox.{nome}', inesperado)


tk_explicito = pytest.mark.skipif(os.environ.get('CRL_TEST_TK') != '1',
                                  reason='Ensaio Tk explícito numa sessão gráfica')


@tk_explicito
def test_estado_mostra_o_perfil_e_a_sua_origem(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        root.update()
        assert 'Tipo de documento: Não identificado (segundo o nome do ficheiro)' in view.status.get()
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


def _evidencia(view):
    return view.evidence.get('1.0', 'end-1c')


@tk_explicito
def test_ao_carregar_um_documento_o_primeiro_aviso_fica_selecionado(
        damaged_output, monkeypatch):  # noqa: F811
    monkeypatch.setattr('tkinter.messagebox.askyesno', lambda *a, **k: True)
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        root.update()
        primeiro = view.findings.get_children()[0]
        assert view.findings.selection() == (primeiro,)
        assert view.findings.item(primeiro)['values'][3] in _evidencia(view)
        # «Marcar todos…» continua a ser o caminho para todos os alertas, com confirmação.
        view.reviewer.set('Pessoa de ensaio')
        view.resolve_all()
        _esperar(root, view)
        assert view.current[2]['quality_status'] == 'passed'
        assert not view.findings.get_children()
        assert _evidencia(view) == ''
    finally:
        root.destroy()


@tk_explicito
def test_falso_alarme_com_o_primeiro_selecionado_marca_so_esse(damaged_output, monkeypatch):  # noqa: F811
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        antes = len(view.findings.get_children())
        if antes < 2:
            pytest.skip('O ensaio precisa de pelo menos dois alertas.')
        view.reviewer.set('Pessoa de ensaio')
        view.answer_alerts()
        view.responses.tree.selection_set(view.responses.tree.get_children()[0])
        view.responses.apply()
        view.responses.finish()
        _esperar(root, view)
        assert len(view.findings.get_children()) == antes - 1
    finally:
        root.destroy()


@tk_explicito
def test_documento_bloqueado_diz_que_acoes_o_desbloqueiam(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        estado = view.status.get()
        assert 'Bloqueado por erros' in estado
        assert 'Para desbloquear' in estado
        assert '«Corrigir (PDF e Markdown lado a lado)»' in estado
        assert '«Responder aos alertas…»' in estado
        assert 'Bloqueado por erros' in view.filter_boxes['Estado']['values']
    finally:
        root.destroy()


def _abrir_editor(root, output):
    view = ReviewWindow(root, output)
    view.reviewer.set('Pessoa de ensaio')
    view.edit_revision()
    root.update()
    window, _guarda = view.editors[view.revision]
    return view, window.correction


@tk_explicito
def test_markdown_da_correcao_quebra_as_linhas_sem_as_gravar(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        view, editor = _abrir_editor(root, damaged_output)
        editor.show_code()
        longo = 'Parágrafo muito longo ' * 80
        editor.text.insert('end', '\n' + longo)
        root.update()
        assert editor.text.xview() == (0.0, 1.0)  # nada para lá da largura visível
        linha = int(editor.text.index('end-1c').split('.')[0])
        editor.mark_line(linha)
        assert editor.text.tag_ranges('ocorrencia')[0].string == f'{linha}.0'
        assert editor.save()
        gravado = (view.revision / 'correcao.md').read_text(encoding='utf-8')
        assert gravado.endswith('\n' + longo)
    finally:
        root.destroy()


@tk_explicito
def test_procurar_termo_sem_distinguir_maiusculas_nem_acentos(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        _view, editor = _abrir_editor(root, damaged_output)
        editor.show_code()
        editor.text.delete('1.0', 'end')
        editor.text.insert('1.0', 'Cláusula 1.ª\nA retribuição base.\n\nRetribuicao mínima.\nOutro texto.')
        editor.search_term.set('RETRIBUIÇÃO')
        editor.find(1)
        assert editor.search_count.get() == '1 de 2'
        assert editor.text.index('insert') == '2.2'
        assert len(editor.text.tag_ranges('procura')) == 4  # duas ocorrências destacadas
        editor.find(1)
        assert editor.search_count.get() == '2 de 2'
        assert editor.text.index('insert') == '4.0'
        editor.find(-1)
        assert editor.search_count.get() == '1 de 2'
        editor.search_term.set('inexistente')
        editor.find(1)
        assert editor.search_count.get() == 'sem ocorrências'
    finally:
        root.destroy()


@tk_explicito
def test_ir_para_uma_pagina_do_pdf(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        _view, editor = _abrir_editor(root, damaged_output)
        assert editor.pdf.go_to('1')
        assert editor.pdf.label.get() == 'Página 1 de 1'
        assert not editor.pdf.go_to('5')
        assert 'entre 1 e 1' in editor.pdf.label.get()
        assert not editor.pdf.go_to('abc')
    finally:
        root.destroy()


@tk_explicito
def test_painel_abre_na_pre_visualizacao_e_a_escolha_persiste(damaged_output,  # noqa: F811
                                                              monkeypatch):
    from crl_markdown import settings
    root = tk_root()
    try:
        view, editor = _abrir_editor(root, damaged_output)
        rascunho = view.revision / 'correcao.md'
        antes = rascunho.read_bytes()
        assert editor.mode == 'formatado'
        assert str(editor.preview['state']) == 'disabled'
        assert editor.preview.winfo_ismapped() and not editor.text.winfo_ismapped()
        primeira = editor.text.get('1.0', '1.end')
        assert primeira.startswith('# ')
        assert editor.preview.get('1.0', '1.end') == primeira[2:]  # título sem o código
        assert 'titulo1' in editor.preview.tag_names('1.0')
        editor.mark_line(3)  # «## Preâmbulo»
        assert editor.preview.tag_ranges('ocorrencia')[0].string == '3.0'
        assert rascunho.read_bytes() == antes  # a pré-visualização não grava

        editor.show_code()  # botão «Editar Markdown»
        root.update()
        assert editor.mode == 'codigo' and editor.text.winfo_ismapped()
        assert settings.markdown_view() == 'codigo'
        editor.window.destroy()
        monkeypatch.setattr('tkinter.messagebox.askyesnocancel', lambda *a, **k: True)  # retomar
        view, editor = _abrir_editor(root, damaged_output)
        assert editor.mode == 'codigo'
    finally:
        root.destroy()


def test_pre_visualizacao_formata_titulos_listas_tabelas_e_negrito():
    from crl_markdown.pre_visualizacao import preview_lines
    linhas = preview_lines('# Título\n\n## Cláusula 1.ª\n- item\n| A | B |\n|---|---|\n'
                           '| 1 | 2 |\nTexto **forte** e \\* asterisco.\n<!-- image -->')
    textos = [texto for texto, _, _ in linhas]
    assert textos[:4] == ['Título', '', 'Cláusula 1.ª', '• item']
    assert textos[4:9] == ['┌───┬───┐', '│ A │ B │', '├───┼───┤', '│ 1 │ 2 │', '└───┴───┘']
    assert textos[9] == 'Texto forte e * asterisco.'
    assert ('negrito', 6, 11) in linhas[9][1]
    assert textos[10] == '[imagem]'
    # Cada linha da vista sabe de que linha do Markdown veio, para os avisos apontarem certo.
    assert [origem for _, _, origem in linhas] == [1, 2, 3, 4, 5, 5, 6, 7, 7, 8, 9]


def test_tabela_larga_quebra_dentro_das_celulas_e_fica_alinhada():
    from crl_markdown.pre_visualizacao import preview_lines
    linhas = preview_lines(
        '| Nível qualificação | Gr. sal. | A |\n|---|---|---|\n'
        '| Série H - Carreira 1 - SEP - Altamente qualificados | L | 4.00 |\n|  | K | 10 % |', width=44)
    assert len({len(texto) for texto, _, _ in linhas}) == 1  # grelha direita
    assert len(linhas[0][0]) <= 44
    corpo = [texto for texto, _, origem in linhas if origem == 3]
    assert len(corpo) > 1 and corpo[0].endswith('4.00 │')
    assert ' '.join(linha.split('│')[1].strip() for linha in corpo) == (
        'Série H - Carreira 1 - SEP - Altamente qualificados')


@tk_explicito
def test_guardar_e_verificar_mostra_progresso_e_nao_deixa_fechar(damaged_output,  # noqa: F811
                                                                  monkeypatch):
    import threading
    libertar = threading.Event()
    verdadeira = __import__('crl_markdown.revisions', fromlist=['audit_revision']).audit_revision

    def lenta(revision, **kwargs):
        libertar.wait(10)
        return verdadeira(revision, **kwargs)

    monkeypatch.setattr('crl_markdown.revisions.audit_revision', lenta)
    avisos = []
    monkeypatch.setattr('tkinter.messagebox.showinfo', lambda t, m, **k: avisos.append(m))
    root = tk_root()
    try:
        view, editor = _abrir_editor(root, damaged_output)
        editor.audit()
        root.update()
        assert editor.progress.winfo_ismapped()
        assert editor.progress_text.get() == 'A verificar a correção…'
        assert all(str(b['state']) == 'disabled' for b in editor.buttons)
        editor.close()
        root.update()
        assert editor.window.winfo_exists() and avisos  # fecho recusado, com mensagem
        libertar.set()
        _esperar(root, view)
        assert not editor.window.winfo_exists()
    finally:
        libertar.set()
        root.destroy()


@tk_explicito
def test_erro_na_verificacao_aparece_na_janela_de_correcao(damaged_output, monkeypatch):  # noqa: F811
    def avaria(revision, **kwargs):
        raise ValueError('verificação recusada')

    monkeypatch.setattr('crl_markdown.revisions.audit_revision', avaria)
    erros = []
    monkeypatch.setattr('tkinter.messagebox.showerror',
                        lambda t, m, **k: erros.append((m, k.get('parent'))))
    root = tk_root()
    try:
        view, editor = _abrir_editor(root, damaged_output)
        editor.show_code()
        editor.text.insert('end', '\nTexto editado')
        editor.audit()
        _esperar(root, view)
        assert editor.window.winfo_exists()
        assert erros == [('verificação recusada', editor.window)]
        assert editor.text.get('1.0', 'end-1c').endswith('Texto editado')
        assert not editor.progress.winfo_ismapped()
        assert all(str(b['state']) == 'normal' for b in editor.buttons)
    finally:
        root.destroy()


@tk_explicito
def test_rodar_com_correcao_ativa_pergunta_se_a_poe_de_lado(damaged_output, monkeypatch):  # noqa: F811
    import tkinter as tk

    from crl_markdown.revisions import audit_revision, create_revision
    revision = create_revision(damaged_output, 'source.pdf', 'Pessoa de ensaio')
    draft = revision / 'correcao.md'
    draft.write_text(draft.read_text(encoding='utf-8').replace('125,00', '-125,00'),
                     encoding='utf-8')
    audit_revision(revision)
    perguntas, respostas = [], [False, True]
    monkeypatch.setattr('tkinter.messagebox.askyesno',
                        lambda t, m, **k: perguntas.append(m) or respostas.pop(0))
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        view.decision.set('Todas')
        view.filter_documents()
        view.reviewer.set('Pessoa de ensaio')

        def dialogos():
            return [w for w in view.window.winfo_children() if isinstance(w, tk.Toplevel)]

        view.rotate_pages()
        assert 'posta de lado' in perguntas[0] and not dialogos()
        view.rotate_pages()
        assert len(dialogos()) == 1 and view.discard_active
    finally:
        root.destroy()

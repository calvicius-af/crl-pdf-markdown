"""Observações do António sobre a rc9 no Mac (30/12/2026), pela janela de conferência."""
import json

from crl_markdown.review_app import ReviewWindow, family_choices
from crl_markdown.validation import _load, decision_state
from tests.conftest import tk_root
from tests.test_conferencia_rc8 import (  # noqa: F401
    _esperar,
    sem_dialogos_bloqueantes,
    tk_explicito,
)
from tests.test_desktop_distribution import (
    collect_destroyed_tk_windows_on_main_thread,  # noqa: F401
)
from tests.test_revisions import damaged_output  # noqa: F401
from tests.test_validation import reviewed_output  # noqa: F401


@tk_explicito
def test_aprovar_documento_bloqueado_mostra_os_erros_e_aprova_se_confirmado(
        damaged_output, monkeypatch):  # noqa: F811
    perguntas = []
    resposta = [False]
    monkeypatch.setattr('tkinter.messagebox.askyesno',
                        lambda t, m, **k: perguntas.append(m) or resposta[0])
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        view.reviewer.set('Pessoa de ensaio')
        assert view.current[2]['quality_status'] == 'blocked'
        view.approve.invoke()
        root.update()
        assert 'por resolver' in perguntas[0]
        documento = _load(damaged_output)['documents'][0]
        assert decision_state(damaged_output, documento)[0] == 'por_decidir'  # «Não» nada muda
        assert not (damaged_output / '_auditoria/correcoes').exists()

        resposta[0] = True
        nome = view.selected.get()
        view.approve.invoke()
        _esperar(root, view)
        registos = [json.loads(p.read_text(encoding='utf-8'))
                    for p in (damaged_output / '_auditoria/revisoes').rglob('*.json')]
        assert [(r['decision'], r['reviewer'], r['relative_source']) for r in registos] == [
            ('aprovado', 'Pessoa de ensaio', nome)]
        view.decision.set('Aprovado')
        view.filter_documents()
        assert view.selected.get() == nome
        resolvidos = [f for f in view.current[2]['findings'] if f.get('resolution')]
        assert resolvidos and all(f['resolution']['action'] == 'falso_alarme'
                                  and f['resolution']['reviewer'] == 'Pessoa de ensaio'
                                  for f in resolvidos)
    finally:
        root.destroy()


def test_filtro_familia_isola_deliberacoes_dentro_das_convencoes():
    documentos = [
        {'relative_source': 'convencoes/a.pdf', 'document_profile': 'convencao_privada'},
        {'relative_source': 'convencoes/b.pdf', 'document_profile': 'deliberacao_comissao_paritaria'},
        {'relative_source': 'portarias_extensao/c.pdf', 'document_profile': 'portaria'},
    ]
    assert list(family_choices(documentos)) == [
        'Convenções', 'Só: Convenção privada', 'Só: Deliberação de comissão paritária',
        'Portarias de extensão']


@tk_explicito
def test_filtro_familia_mostra_so_o_tipo_escolhido(reviewed_output):  # noqa: F811
    from tests.test_review_exchange import add_second
    add_second(reviewed_output)
    caminho = reviewed_output / '_auditoria/manifest.json'
    manifesto = json.loads(caminho.read_text(encoding='utf-8'))
    manifesto['documents'][0]['document_profile'] = 'convencao_privada'
    manifesto['documents'][1]['document_profile'] = 'deliberacao_comissao_paritaria'
    caminho.write_text(json.dumps(manifesto), encoding='utf-8')
    root = tk_root()
    try:
        view = ReviewWindow(root, reviewed_output)
        view.family.set('Só: Deliberação de comissão paritária')
        view.filter_documents()
        assert list(view.choices['values']) == [manifesto['documents'][1]['relative_source']]
    finally:
        root.destroy()


@tk_explicito
def test_fechar_a_janela_ativa_por_teclado_nao_fecha_a_aplicacao(damaged_output):  # noqa: F811
    from types import SimpleNamespace

    from crl_markdown.janelas import bind_system_commands, close_front_window
    root = tk_root()
    pedidos = []
    try:
        bind_system_commands(root, lambda: pedidos.append('sair'), aqua=True)
        assert str(root.cget('menu'))  # sem menu próprio, o do Tk fecha a principal com Cmd+W
        view = ReviewWindow(root, damaged_output)
        view.reviewer.set('Pessoa de ensaio')
        view.edit_revision()
        root.update()
        editor = next(iter(view.editors.values()))[0]
        close_front_window(SimpleNamespace(widget=editor.correction.text))
        root.update()
        assert not editor.winfo_exists()
        assert view.window.winfo_exists() and not pedidos
        assert close_front_window(SimpleNamespace(widget=root)) is None and root.winfo_exists()
        root.tk.call('::tk::mac::Quit')  # Cmd+Q passa pelas perguntas de fecho
        assert pedidos == ['sair']
    finally:
        root.destroy()


@tk_explicito
def test_tabela_larga_no_fundo_da_janela_nao_prende_a_vista_formatada(damaged_output):  # noqa: F811
    """A barra horizontal aparecia e desaparecia sem fim, consoante a tabela estava ou não à vista."""
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        view.reviewer.set('Pessoa de ensaio')
        view.edit_revision()
        editor = next(iter(view.editors.values()))[0]
        correcao = editor.correction
        colunas = range(14)
        tabela = [' | '.join(f'Coluna {n:02d} larga' for n in colunas), '|'.join('---' for _ in colunas),
                  ' | '.join(f'valor {n}' for n in colunas)]
        correcao.text.delete('1.0', 'end')
        correcao.text.insert('1.0', '\n\n'.join(f'Parágrafo {n}.' for n in range(12)) + '\n\n'
                             + '\n'.join(f'| {linha} |' for linha in tabela) + '\n\n'
                             + '\n\n'.join(f'Fim {n}.' for n in range(40)))
        mudancas = []

        def contar(_evento):
            mudancas.append(1)
            if len(mudancas) == 50:  # sem isto, o defeito deixava o teste preso
                correcao.preview.configure(xscrollcommand='')

        correcao.horizontal.bind('<Map>', contar)
        correcao.show_preview()
        for altura in range(300, 860, 8):
            editor.geometry(f'900x{altura}')
            root.update()
        assert len(mudancas) < 5
        assert correcao.horizontal.winfo_ismapped()
        correcao.toggle_view()
        root.update()
        assert not correcao.horizontal.winfo_ismapped()
    finally:
        root.destroy()


@tk_explicito
def test_conferencia_so_fica_ligada_a_uma_janela_principal_visivel(reviewed_output):  # noqa: F811
    """Ligada a uma janela escondida, no Mac, a conferência ficava invisível e presa a desenhar."""
    root = tk_root()
    try:
        root.withdraw()
        root.update()
        escondida = ReviewWindow(root, reviewed_output)
        root.update()
        assert not escondida.window.tk.call('wm', 'transient', escondida.window._w)
        assert escondida.window.winfo_viewable()
        escondida.window.destroy()
        root.deiconify()
        root.update()
        visivel = ReviewWindow(root, reviewed_output)
        assert str(visivel.window.tk.call('wm', 'transient', visivel.window._w)) == str(root)
    finally:
        root.destroy()

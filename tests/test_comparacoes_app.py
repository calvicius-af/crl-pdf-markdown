"""A janela «Comparar versões» usa as funções dos comandos e mostra o que acontece."""

import os

import pytest

from crl_markdown import comparacoes
from crl_markdown.pipeline import Options
from crl_markdown.progress import ProgressReporter
from tests.conftest import tk_root
from tests.convencoes_sinteticas import NOME, Convencao, Mesa
from tests.test_comparacoes_aceitacao import ANTERIOR, NOVA

pytestmark = pytest.mark.skipif(os.environ.get("CRL_TEST_TK") != "1", reason="Ensaio Tk explícito")


@pytest.fixture
def janela(tmp_path, monkeypatch):
    from crl_markdown import comparacoes_app

    mesa = Mesa(tmp_path)
    mesa.atual(Convencao(NOVA))
    original = comparacoes.converter
    monkeypatch.setattr(comparacoes, "converter", lambda *a, **k: original(*a, **{**k, "converter": mesa.conversor}))
    mensagens = []
    for nome, resposta in (("askyesno", True), ("askyesnocancel", False), ("showinfo", "ok")):
        monkeypatch.setattr(comparacoes_app.messagebox, nome,
                            lambda titulo, texto, resposta=resposta, **k: mensagens.append((titulo, texto)) or resposta)
    root = tk_root()
    registo, progresso, abertos = [], [], []

    def correr(titulo, trabalho, depois):
        reporter = ProgressReporter(registo.append, progresso.append)
        depois(trabalho(reporter.log, reporter))
    janela = comparacoes_app.ComparacoesWindow(root, mesa.root, correr, opcoes=lambda: Options(),
                                               abrir=abertos.append, conferir=abertos.append)
    janela.ensaio = (mesa, mensagens, registo, progresso, abertos)
    yield janela
    root.destroy()


def test_percurso_completo_pela_janela(janela):
    mesa, mensagens, registo, progresso, abertos = janela.ensaio
    assert janela.tree.set(NOME, "estado") == comparacoes.ESTADOS["a_criar"]
    janela.botoes["1. Preparar pastas…"].invoke()
    assert mensagens[-1][0] == "Preparar pastas" and mesa.pasta().is_dir()
    mesa.pdf(mesa.pasta() / "ACAP_SINDEL_2023.pdf", Convencao(ANTERIOR, pagina=501))
    janela.tree.selection_set(NOME)
    janela.botoes["3. Converter o que falta"].invoke()
    assert janela.tree.set(NOME, "estado") == comparacoes.ESTADOS["pronta"]
    janela.botoes["4. Conferir as conversões…"].invoke()
    assert abertos == [mesa.root / "2_processamento/comparacoes"]
    janela.botoes["5. Confirmar textos integrais…"].invoke()
    assert janela.tree.set(NOME, "textos_integrais") == "sim"
    janela.botoes["6. Comparar"].invoke()
    assert "Comparações feitas: 1" in mensagens[-1][1]
    assert janela.tree.set(NOME, "estado") == comparacoes.ESTADOS["comparada"]
    assert {e["stage"] for e in progresso} >= {"converting", "comparing"}
    assert any("1 nova" in linha for linha in registo)
    janela.botoes["7. Marcar no MAXQDA…"].invoke()
    assert (mesa.root / "3_analise/comparacoes/_marcacao/marcas_01.qdpx").is_file()
    assert "PRONTO, COM PONTOS A CONFERIR" in mensagens[-1][1]


def test_os_botoes_cabem_na_janela_minima(janela):
    janela.window.geometry("940x440")
    janela.window.update()
    for botao in janela.botoes.values():
        assert botao.winfo_ismapped() and botao.winfo_reqwidth() <= botao.winfo_width()
        assert botao.winfo_rooty() + botao.winfo_height() <= janela.window.winfo_rooty() + janela.window.winfo_height()


def test_o_botao_da_janela_principal_abre_a_comparacao_e_mostra_as_falhas(tmp_path, monkeypatch):
    import time
    from tkinter import ttk

    from crl_markdown import app, comparacoes_app, diagnostics, settings

    root, vistas, falhas = tk_root(), [], []
    monkeypatch.setattr(app.tk, "Tk", lambda: root)
    monkeypatch.setattr(settings, "load", lambda: settings.defaults(tmp_path / "dados"))
    monkeypatch.setattr(diagnostics, "support_dialog", lambda _root, erro, *a, **k: falhas.append(erro))
    original = comparacoes_app.ComparacoesWindow
    monkeypatch.setattr(comparacoes_app, "ComparacoesWindow", lambda *a, **k: vistas.append(original(*a, **k)))

    def descendentes(widget):
        for filho in widget.winfo_children():
            yield filho
            yield from descendentes(filho)

    def ensaiar():
        try:
            root.update()
            next(w for w in descendentes(root) if isinstance(w, ttk.Button)
                 and str(w.cget("text")) == "Comparar versões…").invoke()
            limite = time.monotonic() + 15
            while not falhas and time.monotonic() < limite:
                root.update()
                time.sleep(.02)
        finally:
            root.destroy()
    monkeypatch.setattr(root, "mainloop", ensaiar)
    app.main(["--installed", "--offline", "--models", str(tmp_path / "recursos/modelos")])
    # Sem registo de recolha, a janela abre e diz o que falta.
    assert len(vistas) == 1 and "Registo vazio" in str(falhas[0])

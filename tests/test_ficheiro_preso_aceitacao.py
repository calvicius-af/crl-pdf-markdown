"""Ficheiro preso, documentos por converter e pasta de trabalho (rc9).

Um «acesso negado» momentâneo, da sincronização ou do antivírus, interrompeu um
lote a meio. O lote tem de continuar e dizer o que ficou por converter.
"""

import csv
import errno
import io
import os
import zipfile
from pathlib import Path

import pytest

from crl_markdown import caminhos, diagnostics, naming, pipeline, settings
from crl_markdown.isolamento import ErroNoProcesso
from crl_markdown.pipeline import Options, run
from crl_markdown.validation import decide, deliver
from crl_markdown.workspace import initialize, workspace_root
from tests.test_pipeline import converter  # noqa: F401
from tests.test_validation import reviewed_output  # noqa: F401


@pytest.fixture
def sem_espera(monkeypatch):
    monkeypatch.setattr(caminhos.time, "sleep", lambda _seconds: None)


def prender(monkeypatch, quando):
    """`os.replace` recusa enquanto `quando(destino, tentativa)` for verdadeiro."""
    original, tentativas = os.replace, {}

    def replace(source, target):
        name = Path(target).name
        tentativas[name] = tentativas.get(name, 0) + 1
        if quando(Path(target), tentativas[name]):
            raise PermissionError(13, "Acesso negado", str(target))
        return original(source, target)

    monkeypatch.setattr(caminhos.os, "replace", replace)
    return tentativas


@pytest.mark.parametrize("escrever", [pipeline.atomic_write, diagnostics.atomic_write])
def test_ficheiro_preso_por_instantes_e_gravado(tmp_path, monkeypatch, sem_espera, escrever):
    tentativas = prender(monkeypatch, lambda _alvo, vez: vez <= 2)
    escrever(tmp_path / "relatorio.md", "novo")
    assert (tmp_path / "relatorio.md").read_text(encoding="utf-8") == "novo"
    assert tentativas == {"relatorio.md": 3}


def test_ficheiro_sempre_preso_da_erro_e_nao_deixa_temporarios(tmp_path, monkeypatch, sem_espera):
    prender(monkeypatch, lambda *_: True)
    with pytest.raises(PermissionError):
        pipeline.atomic_write(tmp_path / "relatorio.md", "novo")
    assert list(tmp_path.iterdir()) == []


def lote(tmp_path, total=3):
    entrada = tmp_path / "entrada"
    entrada.mkdir()
    for numero in range(1, total + 1):
        (entrada / f"doc{numero}.pdf").write_bytes(f"pdf {numero}".encode())
    return entrada, tmp_path / "saida"


def test_relatorio_preso_a_meio_nao_para_o_lote(tmp_path, monkeypatch, sem_espera, converter):  # noqa: F811
    entrada, saida = lote(tmp_path)
    presos = []

    def quando(alvo, _vez):
        # Preso só enquanto o segundo documento está a ser registado.
        preso = (alvo.name == "manifest.json" and (saida / "doc2.md").exists()
                 and not (saida / "doc3.md").exists())
        presos.append(preso)
        return preso

    prender(monkeypatch, quando)
    mensagens = []
    relatorios = run(entrada, saida, Options(), converter=converter, progress=mensagens.append)
    assert any(presos)
    assert [r["state"] == "falhou" for r in relatorios] == [False] * 3
    assert sorted(p.name for p in saida.glob("*.md")) == ["doc1.md", "doc2.md", "doc3.md"]
    assert any("relatório do lote não atualizado agora" in m for m in mensagens)
    assert '"status": "concluida"' in (saida / "_auditoria/manifest.json").read_text(encoding="utf-8")


def pendentes(saida):
    texto = (saida / "_auditoria/por_processar.csv").read_text(encoding="utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto), delimiter=";"))


def test_lista_os_documentos_por_converter_com_o_motivo(tmp_path, converter):  # noqa: F811
    entrada, saida = lote(tmp_path)
    original = converter.convert

    def convert(pdf):
        if Path(pdf).name == "doc2.pdf":
            raise RuntimeError("página\nilegível")
        return original(pdf)

    converter.convert = convert
    mensagens = []
    run(entrada, saida, Options(), converter=converter, progress=mensagens.append)
    [linha] = pendentes(saida)
    assert (linha["documento"], linha["estado"], linha["motivo"]) == ("doc2.pdf", "Falhou", "página ilegível")
    assert linha["o_que_fazer"]
    assert "## Documentos sem Markdown" in (saida / "_auditoria/diagnostico.md").read_text(encoding="utf-8")
    assert "  - doc2.pdf: página ilegível" in mensagens


def test_corrida_interrompida_diz_o_que_nao_chegou_a_processar(tmp_path, converter):  # noqa: F811
    entrada, saida = lote(tmp_path)
    original = converter.convert

    def convert(pdf):
        if Path(pdf).name == "doc2.pdf":
            raise KeyboardInterrupt
        return original(pdf)

    converter.convert = convert
    with pytest.raises(KeyboardInterrupt):
        run(entrada, saida, Options(), converter=converter)
    assert [(r["documento"], r["estado"]) for r in pendentes(saida)] == [
        ("doc2.pdf", "Não processado"), ("doc3.pdf", "Não processado")]


def test_lote_completo_nao_mostra_a_seccao(tmp_path, converter):  # noqa: F811
    entrada, saida = lote(tmp_path)
    run(entrada, saida, Options(), converter=converter)
    assert pendentes(saida) == []
    assert "Documentos sem Markdown" not in (saida / "_auditoria/diagnostico.md").read_text(encoding="utf-8")


def test_zip_de_apoio_leva_registo_e_lista_de_pendentes(tmp_path):
    lista = tmp_path / "por_processar.csv"
    lista.write_text("documento;motivo\ndoc2.pdf;preso\n", encoding="utf-8")
    destino = tmp_path / "apoio.zip"
    diagnostics.export_support(destino, error=PermissionError(13, "Acesso negado"),
                               log="linha do registo", attachments=[lista, tmp_path / "ausente.md"])
    with zipfile.ZipFile(destino) as arquivo:
        assert "linha do registo" in arquivo.read("operacao.txt").decode("utf-8")
        assert "doc2.pdf" in arquivo.read("relatorios/0-por_processar.csv").decode("utf-8")


@pytest.mark.parametrize("erro", [
    PermissionError(13, "Acesso negado"),
    ErroNoProcesso("PermissionError", "[Errno 13] Acesso negado: 'saida'"),
])
def test_mensagem_de_permissoes_diz_como_continuar(erro):
    info = diagnostics.explain(erro)
    assert info["code"] == "CRL-PERMISSOES"
    assert "sincronização em pausa" in info["action"] and "reaproveitados" in info["action"]


def test_subpasta_de_uma_arvore_rnc_leva_a_raiz(tmp_path):
    raiz = initialize(tmp_path / "RNC_Dados_2026")
    assert workspace_root(raiz) == raiz
    assert workspace_root(raiz / "0_gestao") == raiz
    assert workspace_root(raiz / "0_gestao/catalogo") == raiz
    assert workspace_root(raiz / "2_processamento/texto") == raiz


def test_pasta_nova_dentro_de_uma_pasta_parecida_nao_muda(tmp_path):
    # Sem `0_gestao` ao lado, `3_analise` pode ser só um nome coincidente.
    nova = tmp_path / "3_analise/RNC_Dados_2027"
    assert workspace_root(nova) == nova


@pytest.mark.skipif(os.environ.get("CRL_TEST_TK") != "1", reason="Ensaio Tk explícito numa sessão gráfica")
def test_configuracao_inicial_corrige_a_subpasta(tmp_path, monkeypatch):
    from tkinter import ttk

    from tests.conftest import tk_root
    raiz = initialize(tmp_path / "RNC_Dados_2026")
    valores = {**settings.defaults(raiz), "workspace": str(raiz / "0_gestao")}
    guardados = []
    monkeypatch.setattr(settings, "save", guardados.append)
    root = tk_root()

    def guardar():
        janela = next(w for w in root.winfo_children() if w.winfo_class() == "Toplevel")
        botoes = [w for frame in janela.winfo_children() for w in frame.winfo_children()
                  if isinstance(w, ttk.Button)]
        next(b for b in botoes if b.cget("text") == "Guardar e continuar").invoke()

    try:
        root.after(200, guardar)
        assert settings.dialog(root, valores)["workspace"] == str(raiz)
    finally:
        root.destroy()
    assert guardados[0]["workspace"] == str(raiz)


@pytest.mark.skipif(os.environ.get("CRL_TEST_TK") != "1", reason="Ensaio Tk explícito numa sessão gráfica")
def test_conferencia_filtra_nao_processados_e_mostra_o_motivo(tmp_path, converter):  # noqa: F811
    from crl_markdown.review_app import ReviewWindow
    from tests.conftest import tk_root
    entrada, saida = lote(tmp_path)
    original = converter.convert

    def convert(pdf):
        if Path(pdf).name == "doc3.pdf":
            raise KeyboardInterrupt
        return original(pdf)

    converter.convert = convert
    with pytest.raises(KeyboardInterrupt):
        run(entrada, saida, Options(), converter=converter)
    root = tk_root()
    try:
        view = ReviewWindow(root, saida)
        view.state.set("Não processado")
        view.filter_documents()
        root.update()
        assert view.selected.get() == "doc3.pdf"
        assert "sem Markdown" in view.status.get() and "antes de chegar" in view.status.get()
    finally:
        root.destroy()


def test_pasta_em_uso_no_primeiro_arranque_da_a_mensagem_certa(tmp_path):
    # Escrever no ficheiro antes de o bloquear dava «Permission denied» no Windows
    # a quem chegasse em segundo lugar a uma pasta nova (CI de 29/12/2026).
    from crl_markdown.locking import exclusive
    ficheiro = tmp_path / ".operacao.lock"
    with exclusive(ficheiro):
        assert ficheiro.stat().st_size == 0
        with pytest.raises(RuntimeError, match="está a ser usada por outra operação"):
            with exclusive(ficheiro):
                pass
    with exclusive(ficheiro):
        pass


def test_entrega_espera_por_uma_pasta_presa_por_instantes(reviewed_output, tmp_path, monkeypatch, sem_espera):  # noqa: F811
    """No Windows, um ficheiro novo a ser lido pela sincronização prende a pasta inteira."""
    decide(reviewed_output, "a.pdf", reviewer="Pessoa A", decision="aprovado", scope="integral", notes="Conferido.")
    original, tentativas = os.rename, []

    def rename(source, target):
        tentativas.append(Path(target).name)
        if len(tentativas) <= 2:
            raise PermissionError(13, "Acesso negado", str(target))
        return original(source, target)

    monkeypatch.setattr(caminhos.os, "rename", rename)
    assert deliver(reviewed_output, tmp_path / "entrega").is_file()
    assert tentativas == ["entrega"] * 3
    assert not list(tmp_path.glob(".crl-entrega-*"))


@pytest.mark.parametrize("codigo", [errno.EINVAL, errno.EACCES])
def test_organizar_pdf_numa_partilha_windows_sem_hard_links(tmp_path, monkeypatch, codigo):
    origem = tmp_path / "a.pdf"
    origem.write_bytes(b"%PDF de ensaio")

    def link(*_args, **_kwargs):
        raise OSError(codigo, "Função incorreta")

    monkeypatch.setattr(naming.os, "link", link)
    naming._copy_verified(origem, tmp_path / "irct/b.pdf", naming.sha256_ficheiro(origem))
    assert (tmp_path / "irct/b.pdf").read_bytes() == b"%PDF de ensaio"
    assert [p.name for p in (tmp_path / "irct").iterdir()] == ["b.pdf"]


def test_configuracao_presa_por_instantes_e_gravada(tmp_path, monkeypatch, sem_espera):
    prender(monkeypatch, lambda _alvo, vez: vez <= 2)
    settings.save(settings.defaults(tmp_path / "CRL"), tmp_path / "pastas.json")
    assert settings.load(tmp_path / "pastas.json")

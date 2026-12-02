"""Aprovar siglas pendentes na pasta de trabalho, sem a pasta scripts (02/12/2026)."""

import csv
from pathlib import Path

import pytest

from crl_markdown import nomeacao, siglas_decisoes

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src/crl_markdown/vocabularios"


def test_a_aplicacao_leva_a_mesma_lista_do_repositorio():
    # O siglas.csv da aplicação é gerado desta lista; a cópia não pode divergir.
    assert (PACOTE / "lista_siglas_global.csv").read_bytes() == \
        (RAIZ / "vocabularios/lista_siglas_global.csv").read_bytes()


def _pendente(workspace, nome, sigla, documentos="D1", id_entidade=""):
    pendentes = siglas_decisoes.ficheiro_pendentes(workspace)
    pendentes.parent.mkdir(parents=True, exist_ok=True)
    existentes = siglas_decisoes.ler_pendentes(workspace)
    existentes.append({"nome": nome, "sigla": sigla, "decisao": "", "id_entidade": id_entidade,
                       "documentos": documentos, "atencao": ""})
    with pendentes.open("w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=siglas_decisoes.CAMPOS_PENDENTES, delimiter=";",
                                  lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(existentes)


def _lista(workspace):
    pasta = siglas_decisoes.vocabularios(workspace)
    pasta.mkdir(parents=True, exist_ok=True)
    cabecalho = ";".join(nomeacao.COLUNAS_LISTA_GLOBAL)
    (pasta / "lista_siglas_global.csv").write_text("\n".join((
        cabecalho,
        "AP;Associação Pendente;Organização (DGERT);X;Activa;5.1;VERDADEIRO;DGERT-5.1;empregadores;;;;"
        "sigla fora do padrão;2026-11-25;;;;",
        "SX;Sindicato X;Organização (DGERT);X;Activa;1.1;VERDADEIRO;DGERT-1.1;trabalhadores;;;;"
        "nome por confirmar;2026-11-25;;;;",
    )) + "\n", encoding="utf-8")


def test_aprovar_na_pasta_desbloqueia_e_guarda_o_historico(tmp_path):
    _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AssociacaoPendente", "D1 D2")
    _pendente(tmp_path, "Sindicato X", "SX", "D3")
    pasta = siglas_decisoes.vocabularios(tmp_path)
    antes = (pasta / "lista_siglas_global.csv").read_bytes()
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    assert [linha["nome"] for linha in linhas] == ["Associação Pendente", "Sindicato X"]
    linhas[0].update(sigla="AP-NOVA", decisao="aprovar")

    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, responsavel="Equipa", hoje="2026-12-02")

    assert rel["aplicadas"] == ["Associação Pendente"]
    tabela = nomeacao.carregar_siglas(pasta / "siglas.csv")
    assert nomeacao.sigla("Associação Pendente", tabela) == ("APNOVA", None)
    assert nomeacao.origem_sigla("Sindicato X", tabela)[1] == "por_confirmar"
    assert (pasta / "siglas.manifest.json").is_file()
    anteriores = Path(rel["pasta_anteriores"])
    assert (anteriores / "lista_siglas_global.csv").read_bytes() == antes
    registo = list(csv.DictReader((pasta / "decisoes_siglas.csv").open(encoding="utf-8-sig"), delimiter=";"))
    assert [(r["nome"], r["sigla"], r["id_entidade"], r["resultado"], r["responsavel"]) for r in registo] == [
        ("Associação Pendente", "AP-NOVA", "DGERT-5.1", "aprovada", "Equipa")]
    # Só fica pendente o que não foi aprovado.
    assert [linha["nome"] for linha in siglas_decisoes.ler_pendentes(tmp_path)] == ["Sindicato X"]


def test_aprovar_tudo_apaga_o_ficheiro_de_pendentes_e_acrescenta_ao_registo(tmp_path):
    _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AP-NOVA")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-02")
    assert not siglas_decisoes.ficheiro_pendentes(tmp_path).exists()
    _pendente(tmp_path, "Sindicato X", "SX-NOVO")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-03")
    registo = (siglas_decisoes.vocabularios(tmp_path) / "decisoes_siglas.csv").read_text("utf-8-sig")
    assert registo.count("data;responsavel") == 1 and "AP-NOVA" in registo and "SX-NOVO" in registo


def test_sem_aprovadas_nada_muda(tmp_path):
    _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AP-NOVA")
    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, siglas_decisoes.ler_pendentes(tmp_path))
    assert rel["aplicadas"] == [] and rel["pasta_anteriores"] is None
    assert not (siglas_decisoes.vocabularios(tmp_path) / "siglas.csv").exists()
    assert len(siglas_decisoes.ler_pendentes(tmp_path)) == 1


def test_primeira_aprovacao_copia_a_lista_da_aplicacao(tmp_path):
    _pendente(tmp_path, "Nome que não existe em lado nenhum, Lda", "NQNE")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-02")
    pasta = siglas_decisoes.vocabularios(tmp_path)
    assert rel["aplicadas"] == ["Nome que não existe em lado nenhum, Lda"]
    assert (pasta / "lista_siglas_global.csv").stat().st_size > 1_000_000
    tabela = nomeacao.carregar_siglas(pasta / "siglas.csv")
    assert nomeacao.sigla("Nome que não existe em lado nenhum, Lda", tabela) == ("NQNE", None)


@pytest.mark.parametrize("sigla, erro", [
    ("", "Escreva a sigla."),
    ("AÇO", "Use só letras sem acentos, algarismos e hífenes."),
    ("A B", "Use só letras sem acentos, algarismos e hífenes."),
    ("-AB", "Use só letras sem acentos, algarismos e hífenes."),
    ("A" * 26, "A sigla tem mais de 25 letras e algarismos."),
    ("JF-AGUALONGA-VIANA-DO-CASTELO", ""),
    ("AP-NOVA", ""),
])
def test_validar_sigla(sigla, erro):
    assert siglas_decisoes.validar_sigla(sigla) == erro


def test_sigla_invalida_nao_muda_nada(tmp_path):
    _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AÇO")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    with pytest.raises(ValueError, match="Associação Pendente"):
        siglas_decisoes.aplicar_na_pasta(tmp_path, linhas)
    assert not (siglas_decisoes.vocabularios(tmp_path) / "anteriores").exists()


def test_documento_bloqueado_fica_desbloqueado_depois_de_aprovar_na_pasta(tmp_path):
    from crl_markdown.naming import execute_records
    from crl_markdown.recolha import Registo, ler_indice, sha256_ficheiro
    from crl_markdown.workspace import initialize

    entrada = next(e for e in ler_indice(RAIZ / "docs/BTE_2026_01_10_CRL_b.xlsx")
                   if nomeacao._familia(e) == "convencao")
    pdf = tmp_path / "original.pdf"
    pdf.write_bytes(b"%PDF-1.4\nfixture\n")
    entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}
    entrada["outorgantes"] = "ANO; CESP"
    for campo in ("outorgantes_origem",):
        entrada.pop(campo, None)
    registo = Registo(tmp_path / "registo.jsonl", {entrada["chave"]: entrada})
    workspace = initialize(tmp_path / "RNC")
    siglas = siglas_decisoes.vocabularios(workspace) / "siglas.csv"

    def estado():
        tabela = nomeacao.tabela_de_siglas(equipa=siglas)
        return execute_records(registo, workspace, tabela, apply=True)[0]["estado"]

    assert estado() == "por_confirmar"
    _pendente(workspace, "ANO", "ANO-TERAP", entrada["chave"])
    linhas = siglas_decisoes.ler_pendentes(workspace)
    linhas[0]["decisao"] = "aprovar"
    siglas_decisoes.aplicar_na_pasta(workspace, linhas, hoje="2026-12-02")
    assert estado() == "nomeado"


@pytest.mark.skipif(__import__("os").environ.get("CRL_TEST_TK") != "1",
                    reason="Ensaio Tk explícito numa sessão gráfica")
def test_janela_aprova_corrige_e_aplica(tmp_path, monkeypatch):
    from tkinter import messagebox

    from crl_markdown import settings, siglas_app
    from tests.conftest import tk_root

    _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AssociacaoPendente", "D1 D2")
    _pendente(tmp_path, "Sindicato X", "SX", "D3")
    monkeypatch.setattr(settings, "reviewer", lambda: "Equipa CRL")
    monkeypatch.setattr(settings, "remember_reviewer", lambda nome: None)
    avisos = []
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    monkeypatch.setattr(messagebox, "showinfo", lambda titulo, texto, **k: avisos.append((titulo, texto)))
    monkeypatch.setattr(messagebox, "showwarning", lambda titulo, texto, **k: avisos.append((titulo, texto)))
    aplicadas = []
    root = tk_root()
    try:
        janela = siglas_app.open_siglas_window(root, tmp_path, on_applied=aplicadas.append)
        root.update()
        assert janela.tree.item("0")["values"][0] == "Pendente"
        assert janela.sigla.get() == "AssociacaoPendente"
        janela.sigla.set("AÇO")
        janela._aprovar()
        assert avisos[-1][0] == "Sigla por corrigir"
        janela.sigla.set("AP-NOVA")
        janela._aprovar()
        assert janela.tree.item("0")["values"][:3] == ["Aprovar", "Associação Pendente", "AP-NOVA"]
        assert janela.tree.selection() == ("1",)  # passa à linha seguinte
        janela._aplicar()
        assert avisos[-1][0] == "Decisões aplicadas"
        assert aplicadas and aplicadas[0]["aplicadas"] == ["Associação Pendente"]
        assert [linha["nome"] for linha in siglas_decisoes.ler_pendentes(tmp_path)] == ["Sindicato X"]
    finally:
        root.destroy()


def test_janela_sem_pendentes_explica_e_nao_abre(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import messagebox

    from crl_markdown import siglas_app
    avisos = []
    monkeypatch.setattr(messagebox, "showinfo", lambda titulo, texto, **k: avisos.append(titulo))
    assert siglas_app.open_siglas_window(tk, tmp_path) is None
    assert avisos == ["Sem siglas pendentes"]

"""Aceitação do issue #48 pelos dois comandos reais: `name --aplicar` e `maxqda-variables`.

Cada linha de `Variaveis` tem de corresponder a um PDF nomeado que existe com esse
nome e com o SHA-256 registado, nunca a dois documentos, e o comando de recuperação
que a nomeação sugere tem de dar o mesmo XLSX que a nomeação teria escrito.
"""

import shlex
from pathlib import Path

import pytest
from openpyxl import load_workbook

from crl_markdown import variaveis_maxqda
from crl_markdown.cli import main
from crl_markdown.recolha import Registo, sha256_ficheiro
from crl_markdown.workspace import initialize
from tests.test_variaveis_maxqda import _cae_validada, _documentos  # noqa: F401 (fixture)

ID = 5  # coluna IDDocumento em Variaveis
ID_REVISAO = 3  # coluna IDDocumento em Revisao


def _pasta(tmp_path, seqs=(49, 61, 1), repetir=()):
    """Pasta de trabalho com o registo e os PDF descarregados, ainda sem nomeação."""
    pasta = initialize(tmp_path / "RNC")
    origem = tmp_path / "recolha"
    origem.mkdir()
    entradas = {}
    for entrada, _ in _documentos(*seqs, *repetir):
        pdf = origem / entrada["ficheiro"]
        pdf.write_bytes(b"%PDF-1.4\n" + entrada["id_dgert"].encode())
        if entrada["chave"] in entradas:  # o mesmo documento duas vezes no registo
            entrada["chave"] += "-repetida"
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}
        entradas[entrada["chave"]] = entrada
    Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", entradas).guardar()
    return pasta


def _nomear(pasta, *extra):
    return main(["name", "--workspace", str(pasta), "--aplicar", *extra])


def _regenerar(pasta, *extra):
    assert main(["maxqda-variables", "--workspace", str(pasta), *extra]) == 0


def _xlsx(pasta):
    livro = load_workbook(pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS["A"])
    linhas = [[c.value for c in r] for r in livro["Variaveis"].iter_rows(min_row=2)]
    revisao = [[c.value for c in r] for r in livro["Revisao"].iter_rows(min_row=2)]
    return linhas, revisao


def _entrada(pasta, id_dgert):
    registo = Registo.carregar(pasta / "0_gestao/catalogo/registo_bte.jsonl")
    return registo, next(e for e in registo.entradas.values() if e["id_dgert"] == id_dgert)


def _cada_linha_tem_o_seu_pdf(pasta):
    registo = Registo.carregar(pasta / "0_gestao/catalogo/registo_bte.jsonl")
    pdfs = {e["nomeacao"]["nome"]: e["nomeacao"] for e in registo.entradas.values() if e.get("nomeacao")}
    linhas, _ = _xlsx(pasta)
    nomes = [linha[1] for linha in linhas]
    assert len(nomes) == len(set(nomes))
    for nome in nomes:
        caminho = Path(pdfs[nome]["caminho"])
        assert caminho.name == nome + ".pdf" and caminho.is_file()
        assert sha256_ficheiro(caminho) == pdfs[nome]["sha256"]


def test_nomeacao_e_regeneracao_exportam_os_mesmos_documentos_verificados(tmp_path):
    pasta = _pasta(tmp_path)
    _nomear(pasta)
    automatica = _xlsx(pasta)
    assert sorted(r[ID] for r in automatica[0]) == ["49/2026", "61/2026"] and automatica[1] == []
    _cada_linha_tem_o_seu_pdf(pasta)
    _regenerar(pasta)
    assert _xlsx(pasta) == automatica


# Critério 1: o PDF de destino tem de existir com o nome a importar.

@pytest.mark.parametrize("alteracao", ["apagado", "outro.pdf"])
def test_pdf_de_destino_ausente_ou_com_outro_nome_fica_em_revisao(tmp_path, alteracao):
    pasta = _pasta(tmp_path)
    _nomear(pasta)
    registo, entrada = _entrada(pasta, "49/2026")
    nomeado = Path(entrada["nomeacao"]["caminho"])
    assert Path(entrada["descarga"]["caminho"]).is_file()  # o original descarregado fica
    if alteracao == "outro.pdf":
        outro = nomeado.with_name("outro.pdf")
        nomeado.rename(outro)  # conteúdo certo, nome errado
        entrada["nomeacao"]["caminho"] = str(outro)
        registo.guardar()
    else:
        nomeado.unlink()
    _regenerar(pasta)
    linhas, revisao = _xlsx(pasta)
    assert [r[ID] for r in linhas] == ["61/2026"]
    assert [r[ID_REVISAO] for r in revisao] == ["49/2026"]
    _cada_linha_tem_o_seu_pdf(pasta)


def test_nomeacao_aplicada_nunca_exporta_um_nome_sem_o_pdf_com_esse_nome(tmp_path):
    pasta = _pasta(tmp_path)
    _nomear(pasta)
    registo, entrada = _entrada(pasta, "49/2026")
    nomeado = Path(entrada["nomeacao"]["caminho"])
    outro = nomeado.with_name("outro.pdf")
    nomeado.rename(outro)
    entrada["nomeacao"]["caminho"] = str(outro)
    registo.guardar()
    _nomear(pasta)
    assert [r[ID] for r in _xlsx(pasta)[0]] == ["61/2026"]
    _cada_linha_tem_o_seu_pdf(pasta)


# Critério 2: um nome de importação repetido é sinalizado.

def test_nome_repetido_no_registo_vai_para_revisao_e_nunca_da_duas_linhas(tmp_path):
    pasta = _pasta(tmp_path, repetir=(49,))
    _nomear(pasta)
    linhas, revisao = _xlsx(pasta)
    assert [r[ID] for r in linhas] == ["61/2026"]
    assert sorted(r[ID_REVISAO] for r in revisao) == ["49/2026", "49/2026"]
    assert all("mesmo nome" in r[5] for r in revisao)
    _regenerar(pasta)
    assert _xlsx(pasta) == (linhas, revisao)


# Critério 3: o comando de recuperação conserva a configuração da nomeação.

def _comando_sugerido(capsys):
    mensagem = capsys.readouterr().err
    comando = mensagem.split("corra: ", 1)[1].splitlines()[0].strip()
    argumentos = [a.strip('"') for a in shlex.split(comando, posix=False)]
    assert argumentos[0] == "crl-md"
    return argumentos[1:]


def test_comando_de_recuperacao_conserva_a_configuracao_e_da_o_mesmo_xlsx(tmp_path, monkeypatch, capsys):
    ambitos = tmp_path / "ambitos_alternativos.csv"
    ambitos.write_text("nome;ambito;fonte;data;responsavel\n"
                       "Confederação dos Agricultores de Portugal (CAP);SPE;teste;2026-12-04;teste\n",
                       encoding="utf-8")
    referencia = _pasta(tmp_path / "referencia")
    _nomear(referencia, "--ambitos", str(ambitos))
    esperado = _xlsx(referencia)
    assert "61/2026" in [r[ID] for r in esperado[0]]  # sem --ambitos, a 061 iria para Revisao

    pasta = _pasta(tmp_path / "bloqueada")
    escrever = variaveis_maxqda.escrever

    def bloqueado(*_args, **_kwargs):
        raise PermissionError("ficheiro aberto no Excel")

    monkeypatch.setattr(variaveis_maxqda, "escrever", bloqueado)
    assert _nomear(pasta, "--ambitos", str(ambitos)) != 0
    monkeypatch.setattr(variaveis_maxqda, "escrever", escrever)
    assert main(_comando_sugerido(capsys)) == 0
    assert _xlsx(pasta) == esperado

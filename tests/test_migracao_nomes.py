"""Versão pela data de publicação e renomeação única para crl2026 (README de organização, 4.7 e 10)."""

import csv
import json
from datetime import datetime

import pytest

from crl_markdown import comparacoes, metadados, nomeacao
from crl_markdown.cli import main
from crl_markdown.migracao_nomes import SIMULACAO, TABELA, migrar
from crl_markdown.naming import execute_records, key
from crl_markdown.recolha import Registo, sha256_ficheiro
from crl_markdown.workspace import initialize
from tests.test_rnc import entry

TABELA_SIGLAS = {key(s): s for s in ["ACRAL", "CESP", "STRUP"]}


@pytest.mark.parametrize("valor, esperado", [
    ("2026-08-22 00:00:00", "20260822"), ("22/08/2026", "20260822"),
    (datetime(2026, 8, 22), "20260822"), ("", ""), ("sem data", ""),
])
def test_data_publicacao(valor, esperado):
    assert nomeacao.data_publicacao({"data_bte": valor}) == esperado


@pytest.mark.parametrize("tipo, consolidado, esperado", [
    ("CCT", False, "027251-20260822C"),
    ("CCT-ALT", False, "027251-20260822P"),
    ("CCT-ALT", True, "027251-20260822C"),
    ("CCT-ALT-RECT", False, ""),  # retificações e deliberações não são versões
    ("AE-DELI", False, ""),
])
def test_chave_versao(tipo, consolidado, esperado):
    entrada = {"tipo": tipo, "tipo_documental": tipo, "familia": "convencao",
               "texto_consolidado": consolidado, "data_bte": "2026-08-22 00:00:00"}
    assert nomeacao.chave_versao(entrada, "027251") == esperado


def test_chave_versao_vazia_fora_das_convencoes_ou_sem_data():
    pe = {"tipo": "PE", "tipo_documental": "PE", "familia": "extensao", "data_bte": "2026-01-08"}
    assert nomeacao.chave_versao(pe, "027157") == ""
    assert nomeacao.chave_versao({"tipo": "CCT", "familia": "convencao"}, "027251") == ""


def test_versoes_do_mesmo_dia_levam_o_seq():
    versoes = nomeacao.desambiguar_versoes({
        "a": ("044980-20260108P", 18), "b": ("044980-20260108P", 19),
        "c": ("044980-20260108P", 21), "d": ("027251-20260822C", 377), "e": ("", 5)})
    assert versoes == {"a": "044980-20260108-018P", "b": "044980-20260108-019P",
                       "c": "044980-20260108-021P", "d": "027251-20260822C", "e": ""}


def _registo(tmp_path, n=1):
    entradas = {}
    for i in range(n):
        fonte = tmp_path / f"fonte{i}.pdf"
        fonte.write_bytes(b"%PDF-1.7\n" + str(i).encode())
        item = {**entry(), "chave": f"2026/31/doc{i}", "id_dgert": f"{377 + i}/2026",
                "data_bte": "2026-08-22 00:00:00",
                "descarga": {"estado": "descarregado", "caminho": str(fonte),
                             "sha256": sha256_ficheiro(fonte)}}
        entradas[item["chave"]] = item
    registo = Registo(tmp_path / "registo.jsonl", entradas)
    registo.guardar()
    return registo


def _nomeado_em_adr0022(tmp_path, n=1):
    registo = _registo(tmp_path, n)
    root = initialize(tmp_path / "RNC")
    execute_records(registo, root, TABELA_SIGLAS, {}, apply=True, scheme="adr0022")
    return registo, root


def _ler(caminho):
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def test_simulacao_nao_move_nada_e_escreve_a_tabela_proposta(tmp_path):
    registo, root = _nomeado_em_adr0022(tmp_path)
    antigo = registo.entradas["2026/31/doc0"]["nomeacao"]["nome"]
    texto = root / "2_processamento/texto" / (antigo + ".md")
    texto.write_text("# texto")
    antes = registo.caminho.read_bytes()
    linhas = migrar(registo, root, TABELA_SIGLAS, {})
    assert [r["estado"] for r in linhas] == ["proposto"]
    assert linhas[0]["nome_novo"] == "2026_31_P_C_377_027251_ACRAL-CESP"
    assert linhas[0]["outros_ficheiros"] == "2_processamento/texto/" + antigo + ".md"
    assert registo.caminho.read_bytes() == antes
    assert (root / "1_fontes/irct/convencoes/PRI" / (antigo + ".pdf")).is_file()
    assert not (root / TABELA).exists()
    assert _ler(root / SIMULACAO)[0]["nome_antigo"] == antigo


def test_aplicar_renomeia_atualiza_registo_catalogo_metadados_e_comparacoes(tmp_path):
    registo, root = _nomeado_em_adr0022(tmp_path)
    antigo = registo.entradas["2026/31/doc0"]["nomeacao"]["nome"]
    novo = "2026_31_P_C_377_027251_ACRAL-CESP"
    comparacao = root / comparacoes.PASTA / antigo
    comparacao.mkdir(parents=True)
    (comparacao / (antigo + ".pdf")).write_bytes(b"pdf")
    (comparacao / (antigo + comparacoes.SUFIXO_EXCEL)).write_bytes(b"xlsx")
    (comparacao / "versao_anterior.pdf").write_bytes(b"anterior")
    (root / comparacoes.PASTA / comparacoes.PENDENTES).write_text(
        f"pasta;estado;comparacao;observacoes\n{antigo};comparada;{antigo}_comparacao.xlsx;ver cláusula 3\n", encoding="utf-8")

    linhas = migrar(registo, root, TABELA_SIGLAS, {}, apply=True)

    assert [r["estado"] for r in linhas] == ["renomeado"]
    pasta = root / "1_fontes/irct/convencoes"
    assert [p.name for p in pasta.rglob("*.pdf")] == [novo + ".pdf"]
    assert not (pasta / "PRI").exists()
    nomeado = Registo.carregar(registo.caminho).entradas["2026/31/doc0"]["nomeacao"]
    assert nomeado["nome"] == novo and nomeado["esquema"] == "crl2026"
    assert nomeado["nome_anterior"] == antigo
    assert nomeado["caminho"] == str(pasta / (novo + ".pdf"))
    tabela = _ler(root / TABELA)
    assert [(r["nome_antigo"], r["nome_novo"], r["estado"]) for r in tabela] == [(antigo, novo, "renomeado")]
    nova_comparacao = root / comparacoes.PASTA / novo
    assert sorted(p.name for p in nova_comparacao.iterdir()) == sorted(
        [novo + ".pdf", novo + comparacoes.SUFIXO_EXCEL, "versao_anterior.pdf"])
    assert not comparacao.exists()
    pendente = _ler(root / comparacoes.PASTA / comparacoes.PENDENTES)[0]
    assert (pendente["pasta"], pendente["comparacao"]) == (novo, novo + comparacoes.SUFIXO_EXCEL)
    assert pendente["observacoes"] == "ver cláusula 3"
    catalogo = _ler(root / "0_gestao/catalogo/catalogo_irct_2026.csv")[0]
    assert catalogo["nome_canonico"] == novo
    assert catalogo["versao"] == "027251-20260822C"
    from openpyxl import load_workbook
    folha = load_workbook(root / metadados.FICHEIRO).active
    linhas_xlsx = [dict(zip(metadados.COLUNAS, r)) for r in folha.iter_rows(min_row=2, values_only=True)]
    assert linhas_xlsx[0]["Nome"] == novo
    assert linhas_xlsx[0]["Chave do ficheiro"] == "2026_31_P_C_377"
    assert linhas_xlsx[0]["Versão"] == "027251-20260822C"

    # Segunda execução: nada a renomear e a tabela conserva-se.
    assert migrar(registo, root, TABELA_SIGLAS, {}, apply=True) == []
    assert _ler(root / TABELA) == tabela
    # O `name` volta a reconhecer o nome atribuído, sem propor outro.
    again = execute_records(registo, root, TABELA_SIGLAS, {}, apply=False)
    assert again[0]["nome"] == novo and "nome_proposto" not in again[0]


def test_execucao_interrompida_retoma_sem_mover_duas_vezes(tmp_path):
    registo, root = _nomeado_em_adr0022(tmp_path)
    atual = registo.entradas["2026/31/doc0"]["nomeacao"]
    novo = root / "1_fontes/irct/convencoes/2026_31_P_C_377_027251_ACRAL-CESP.pdf"
    (root / "1_fontes/irct/convencoes/PRI" / (atual["nome"] + ".pdf")).rename(novo)
    linhas = migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    assert [r["estado"] for r in linhas] == ["ja_renomeado"]
    assert registo.entradas["2026/31/doc0"]["nomeacao"]["caminho"] == str(novo)


def test_destino_ocupado_ou_hash_diferente_nao_renomeia(tmp_path):
    registo, root = _nomeado_em_adr0022(tmp_path, n=2)
    ocupado = root / "1_fontes/irct/convencoes/2026_31_P_C_377_027251_ACRAL-CESP.pdf"
    ocupado.write_bytes(b"outro documento")
    segundo = registo.entradas["2026/31/doc1"]["nomeacao"]
    with open(segundo["caminho"], "ab") as f:
        f.write(b"alterado")
    linhas = {r["chave"]: r for r in migrar(registo, root, TABELA_SIGLAS, {}, apply=True)}
    assert linhas["2026/31/doc0"]["estado"] == "por_confirmar"
    assert "não substituir" in linhas["2026/31/doc0"]["motivo"]
    assert linhas["2026/31/doc1"]["estado"] == "por_confirmar"
    assert "SHA-256" in linhas["2026/31/doc1"]["motivo"]
    assert len(list((root / "1_fontes/irct/convencoes/PRI").glob("*.pdf"))) == 2
    assert all(e["nomeacao"]["esquema"] == "adr0022" for e in registo.entradas.values())


def test_comando_migrate_names_simula_por_omissao(tmp_path, capsys):
    registo, root = _nomeado_em_adr0022(tmp_path)
    siglas = tmp_path / "siglas.csv"
    siglas.write_text("nome;sigla\nACRAL;ACRAL\nCESP - Sindicato dos Trabalhadores;CESP\nSTRUP;STRUP\n",
                      encoding="utf-8")
    argumentos = ["migrate-names", "--workspace", str(root), "--registo", str(registo.caminho),
                  "--siglas", str(siglas)]
    assert main(argumentos) == 0
    assert json.loads(capsys.readouterr().out.split("\nTabela:")[0]) == {"proposto": 1}
    assert (root / SIMULACAO).is_file()
    assert main([*argumentos, "--aplicar"]) == 0
    assert (root / TABELA).is_file()


def test_destino_criado_em_simultaneo_nao_e_substituido(tmp_path, monkeypatch):
    from crl_markdown import migracao_nomes
    registo, root = _nomeado_em_adr0022(tmp_path)
    original = migracao_nomes._copy_verified

    def concorrente(origem, destino, sha):
        destino.write_bytes(b"PDF criado por outro processo")  # entre a verificação e a instalação
        return original(origem, destino, sha)

    monkeypatch.setattr(migracao_nomes, "_copy_verified", concorrente)
    linhas = migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    assert linhas[0]["estado"] == "por_confirmar"
    novo = root / "1_fontes/irct/convencoes/2026_31_P_C_377_027251_ACRAL-CESP.pdf"
    assert novo.read_bytes() == b"PDF criado por outro processo"
    antigo = registo.entradas["2026/31/doc0"]["nomeacao"]
    assert antigo["esquema"] == "adr0022" and __import__("pathlib").Path(antigo["caminho"]).is_file()


def test_pendentes_concluido_ao_repetir_depois_de_interrupcao(tmp_path, monkeypatch):
    from crl_markdown import migracao_nomes
    registo, root = _nomeado_em_adr0022(tmp_path)
    antigo = registo.entradas["2026/31/doc0"]["nomeacao"]["nome"]
    novo = "2026_31_P_C_377_027251_ACRAL-CESP"
    pendentes = root / comparacoes.PASTA / comparacoes.PENDENTES
    pendentes.write_text(f"pasta;estado;comparacao\n{antigo};pronta;\n", encoding="utf-8")

    def interrompe(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(migracao_nomes, "_atualizar_pendentes", interrompe)
    with pytest.raises(KeyboardInterrupt):
        migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    monkeypatch.undo()
    assert _ler(pendentes)[0]["pasta"] == antigo
    retomado = Registo.carregar(registo.caminho)
    assert migrar(retomado, root, TABELA_SIGLAS, {}, apply=True) == []
    assert _ler(pendentes)[0]["pasta"] == novo


def test_versao_do_mesmo_dia_considera_publicacoes_ainda_nao_nomeadas(tmp_path):
    registo, root = _nomeado_em_adr0022(tmp_path)
    segundo = {**entry(), "chave": "2026/31/doc9", "id_dgert": "378/2026", "tipo": "CCT-ALT",
               "data_bte": "2026-08-22 00:00:00", "descarga": {"estado": "erro"}}
    registo.entradas[segundo["chave"]] = segundo  # conhecido no índice, PDF ainda por descarregar
    migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    catalogo = {r["chave"]: r for r in _ler(root / "0_gestao/catalogo/catalogo_irct_2026.csv")}
    assert catalogo["2026/31/doc0"]["versao"] == "027251-20260822-377C"


def test_interrupcao_entre_registo_e_tabela_e_retomada(tmp_path, monkeypatch):
    registo, root = _nomeado_em_adr0022(tmp_path)
    antigo = registo.entradas["2026/31/doc0"]["nomeacao"]["nome"]
    novo = "2026_31_P_C_377_027251_ACRAL-CESP"
    pendentes = root / comparacoes.PASTA / comparacoes.PENDENTES
    pendentes.write_text(f"pasta;estado;comparacao\n{antigo};pronta;\n", encoding="utf-8")
    guardar = Registo.guardar

    def guarda_e_interrompe(self):
        guardar(self)
        raise KeyboardInterrupt

    monkeypatch.setattr(Registo, "guardar", guarda_e_interrompe)
    with pytest.raises(KeyboardInterrupt):
        migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    monkeypatch.undo()
    assert _ler(root / TABELA)[0]["estado"] == "proposto"
    retomado = Registo.carregar(registo.caminho)
    assert migrar(retomado, root, TABELA_SIGLAS, {}, apply=True) == []
    assert [(r["nome_novo"], r["estado"]) for r in _ler(root / TABELA)] == [(novo, "renomeado")]
    assert _ler(pendentes)[0]["pasta"] == novo


@pytest.mark.parametrize("falha", ["interrupcao", "remocao_recusada"])
def test_origem_que_ficou_depois_da_copia_e_removida_na_retoma(tmp_path, monkeypatch, falha):
    from pathlib import Path

    from crl_markdown import migracao_nomes
    registo, root = _nomeado_em_adr0022(tmp_path)
    original = migracao_nomes._copy_verified

    def copia_e_falha(origem, destino, sha):
        original(origem, destino, sha)
        raise KeyboardInterrupt if falha == "interrupcao" else PermissionError("bloqueado")

    monkeypatch.setattr(migracao_nomes, "_copy_verified", copia_e_falha)
    if falha == "interrupcao":
        with pytest.raises(KeyboardInterrupt):
            migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    else:
        assert migrar(registo, root, TABELA_SIGLAS, {}, apply=True)[0]["estado"] == "por_confirmar"
    monkeypatch.undo()
    assert len(list((root / "1_fontes/irct").rglob("*.pdf"))) == 2
    retomado = Registo.carregar(registo.caminho)
    linhas = migrar(retomado, root, TABELA_SIGLAS, {}, apply=True)
    assert [r["estado"] for r in linhas] == ["ja_renomeado"]
    assert [p.name for p in (root / "1_fontes/irct").rglob("*.pdf")] == [
        "2026_31_P_C_377_027251_ACRAL-CESP.pdf"]
    assert not (root / "1_fontes/irct/convencoes/PRI").exists()
    assert Path(retomado.entradas["2026/31/doc0"]["nomeacao"]["caminho"]).is_file()


def test_origem_com_conteudo_diferente_fica_por_confirmar(tmp_path):
    registo, root = _nomeado_em_adr0022(tmp_path)
    atual = registo.entradas["2026/31/doc0"]["nomeacao"]
    from pathlib import Path
    antigo = Path(atual["caminho"])
    novo = root / "1_fontes/irct/convencoes/2026_31_P_C_377_027251_ACRAL-CESP.pdf"
    novo.write_bytes(antigo.read_bytes())
    antigo.write_bytes(b"outro conteudo")
    linhas = migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    assert linhas[0]["estado"] == "por_confirmar"
    assert antigo.read_bytes() == b"outro conteudo"


@pytest.mark.parametrize("estado_destino", ["ausente", "corrompido"])
def test_reconciliacao_conserva_a_origem_se_o_destino_falta_ou_difere(tmp_path, estado_destino):
    from pathlib import Path
    registo, root = _nomeado_em_adr0022(tmp_path)
    antigo = Path(registo.entradas["2026/31/doc0"]["nomeacao"]["caminho"])
    conteudo = antigo.read_bytes()
    migrar(registo, root, TABELA_SIGLAS, {}, apply=True)
    novo = Path(registo.entradas["2026/31/doc0"]["nomeacao"]["caminho"])
    antigo.parent.mkdir(exist_ok=True)
    antigo.write_bytes(conteudo)  # reposição parcial de uma cópia de segurança
    if estado_destino == "ausente":
        novo.unlink()
    else:
        novo.write_bytes(b"corrompido")
    linhas = migrar(Registo.carregar(registo.caminho), root, TABELA_SIGLAS, {}, apply=True)
    assert [r["estado"] for r in linhas] == ["por_confirmar"]
    assert "conservado" in linhas[0]["motivo"]
    assert antigo.read_bytes() == conteudo


def test_falha_de_reconciliacao_chega_ao_resumo_e_ao_codigo_de_saida(tmp_path, capsys):
    from pathlib import Path
    registo, root = _nomeado_em_adr0022(tmp_path)
    antigo = Path(registo.entradas["2026/31/doc0"]["nomeacao"]["caminho"])
    siglas = tmp_path / "siglas.csv"
    siglas.write_text("nome;sigla\nACRAL;ACRAL\nCESP - Sindicato dos Trabalhadores;CESP\nSTRUP;STRUP\n",
                      encoding="utf-8")
    argumentos = ["migrate-names", "--workspace", str(root), "--registo", str(registo.caminho),
                  "--siglas", str(siglas), "--aplicar"]
    assert main(argumentos) == 0
    capsys.readouterr()
    assert main(argumentos) == 0  # repetição sem pendências: resposta vazia
    assert json.loads(capsys.readouterr().out.split("\nTabela:")[0]) == {}
    antigo.parent.mkdir(exist_ok=True)
    antigo.write_bytes(b"conteudo diferente")
    assert main(argumentos) == 1
    assert json.loads(capsys.readouterr().out.split("\nTabela:")[0]) == {"por_confirmar": 1}
    assert antigo.read_bytes() == b"conteudo diferente"

"""XLSX de variáveis de documento para o MAXQDA, tipologia A (issue #48, spec #47)."""

import copy
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import pytest
from openpyxl import load_workbook

from crl_markdown import nomeacao, variaveis_maxqda
from crl_markdown.recolha import ler_indice

RAIZ = Path(__file__).resolve().parents[1]

# Nomes crl2026 que a aplicação atribui a estes documentos do índice de 2026
# (docs/maxqda/tipologia-e-exemplos.md, secção 11.3).
NOMES = {
    49: "2026_04_P_C_049_027101_AHETA-SITESE",
    61: "2026_06_P_C_061_027208_CAP-SETAAB",
    18: "2026_01_S_C_018_044980_STCP-SMTP",
    16: "2026_01_P_C_016_017203_BRISA-SETACCOP",
    34: "2026_03_A_C_034_EP001-2026_JFVILANOVADEMILFONTES-STAL",
    36: "2026_03_P_C_036_047048_537-2024_TAP-SITAVA",
    220: "2026_18_P_C_220_047048_136-2026_TAP-SITAVA",
    38: "2026_03_P_D_038_026262_329-2025_APICCAPS-SIMA",
    1: "2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB",
    39: "2026_04_A_C_039_EP053-2016_CMFIGUEIRODOSVINHOS-SINTAP",
    331: "2026_27_P_X_331_025859_APAT-FETESE",
    348: "2026_28_P_J_348_046278_PORTUGALIA-SNPVAC",
}


@lru_cache(maxsize=1)
def _indice():
    entradas = ler_indice(RAIZ / "docs/BTE_2026_01_10_CRL_b.xlsx")
    nomeacao.resolver_convencoes_base(entradas)
    return {nomeacao.sequencial_bte(e): e for e in entradas}


def _documentos(*seqs, nomes=NOMES):
    indice = _indice()
    return [(copy.deepcopy(indice[s]), nomes.get(s, "")) for s in seqs]


def _linha(resultado, nome):
    return next(r for r in resultado.linhas["A"] if r["Nome do documento"] == nome)


def test_convencao_alterada_tem_as_variaveis_do_indice():
    resultado = variaveis_maxqda.gerar(_documentos(49))
    linha = _linha(resultado, NOMES[49])
    assert linha == {
        "Grupo do documento": "Convencoes_2026",
        "Nome do documento": "2026_04_P_C_049_027101_AHETA-SITESE",
        "Num_BTE": 4,
        "Data_pub": date(2026, 1, 29),
        "Ano_pub": 2026,
        "IDDocumento": "49/2026",
        "TipoSubTipoDoc": "CCT-ALT",
        "Tipo_conv": "CC",
        "CodigoGEPDGERT": "27101",
        "Doc_base": "295/2025",
    }
    assert list(linha) == list(variaveis_maxqda.COLUNAS["A"])
    assert resultado.revisao == []


@pytest.mark.parametrize("seq, tipo_conv, tipo, codigo, doc_base", [
    (61, "CC", "CCT", "27208", "45/2025"),
    (18, "AE", "AE-ALT", "44980", "250/2023"),
    (16, "AC", "ACT", "17203", "484/2024"),
    (34, "ACEP", "ACT", None, None),
    (36, "AE", "AE-DELI", "47048", "537/2024"),
    (220, "AE", "AE-ALT-RECT", "47048", "136/2026"),
])
def test_exemplos_reais_da_tipologia_a(seq, tipo_conv, tipo, codigo, doc_base):
    resultado = variaveis_maxqda.gerar(_documentos(seq))
    linha = _linha(resultado, NOMES[seq])
    assert linha["Tipo_conv"] == tipo_conv
    assert linha["TipoSubTipoDoc"] == tipo
    assert linha["CodigoGEPDGERT"] == codigo
    assert linha["Doc_base"] == doc_base
    assert linha["IDDocumento"] == f"{seq}/2026"
    assert resultado.revisao == []


def test_acep_reconhecido_pelo_titulo_mesmo_sem_metadados_da_tipologia():
    (entrada, nome), = _documentos(34)
    for campo in ("tipo_acordo_base", "ambito_documental", "regra_tipologia"):
        entrada.pop(campo, None)
    linha = _linha(variaveis_maxqda.gerar([(entrada, nome)]), nome)
    assert linha["Tipo_conv"] == "ACEP"
    assert linha["CodigoGEPDGERT"] is None  # nunca inventar um código DGERT


def test_so_as_convencoes_entram_no_xlsx_a():
    """Adesões, portarias, avisos (mesmo de família convenção) e acórdãos ficam
    para as tipologias B a E (#53); o 039/2026 não entra no A."""
    resultado = variaveis_maxqda.gerar(_documentos(49, 38, 1, 335, 39, 331, 348))
    assert [r["Nome do documento"] for r in resultado.linhas["A"]] == [NOMES[49]]
    assert resultado.revisao == []


def test_documento_sem_nome_crl2026_vai_para_revisao():
    nomes = {**NOMES, 61: "2026_BTE_06_PRI_061_CCT_27208_CAP-SETAAB", 16: ""}
    resultado = variaveis_maxqda.gerar(_documentos(49, 61, 16, nomes=nomes))
    assert [r["Nome do documento"] for r in resultado.linhas["A"]] == [NOMES[49]]
    revisao = {r["IDDocumento"]: r for r in resultado.revisao}
    assert set(revisao) == {"61/2026", "16/2026"}
    assert revisao["61/2026"]["Variável"] == "Nome do documento"
    assert revisao["61/2026"]["Nome do documento"] == nomes[61]
    assert "crl2026" in revisao["61/2026"]["Motivo"]
    assert "sem nome" in revisao["16/2026"]["Motivo"]
    assert revisao["16/2026"]["Tipologia"] == "A"


def test_convencao_sem_codigo_que_nao_e_acep_vai_para_revisao():
    (entrada, nome), = _documentos(49)
    entrada["cod_irct"] = ""
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["CodigoGEPDGERT"] is None
    assert [(r["Variável"], r["Nome do documento"]) for r in resultado.revisao] == [("CodigoGEPDGERT", nome)]


def test_documento_alterado_sem_referencia_do_bte_vai_para_revisao():
    (entrada, nome), = _documentos(49)
    entrada["altera"] = "Convenção publicada noutro sítio"
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Doc_base"] is None
    assert [r["Variável"] for r in resultado.revisao] == ["Doc_base"]


def test_acep_que_altera_acordo_do_diario_da_republica_fica_sem_doc_base_e_sem_revisao():
    (entrada, nome), = _documentos(34)
    entrada["altera"] = "Acordo Colectivo de Trabalho n.º 106/2025"  # forma do 268/2026
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Doc_base"] is None
    assert resultado.revisao == []


def test_doc_base_usa_a_referencia_mais_recente():
    (entrada, nome), = _documentos(49)
    entrada["altera"] = "CCT.20240611.252/2024; CCT-ALT.20250429.193/2025"
    linha = _linha(variaveis_maxqda.gerar([(entrada, nome)]), nome)
    assert linha["Doc_base"] == "193/2025"


def test_proveniencia_regista_a_origem_de_cada_valor():
    resultado = variaveis_maxqda.gerar(_documentos(49, 34))
    origens = {(p["IDDocumento"], p["Variável"]): p["Origem"] for p in resultado.proveniencia}
    assert origens[("49/2026", "Nome do documento")].startswith("nomeação")
    assert origens[("49/2026", "IDDocumento")].startswith("índice")
    assert origens[("49/2026", "Tipo_conv")].startswith("regra")
    assert origens[("49/2026", "Doc_base")].startswith("índice")
    assert "titulo_empregador_publico" in origens[("34/2026", "Tipo_conv")]
    # Sem valor, sem linha de proveniência.
    assert ("34/2026", "CodigoGEPDGERT") not in origens


def test_escrita_tem_folhas_colunas_celulas_vazias_e_nenhuma_formula(tmp_path):
    docs = _documentos(49, 34, 16)
    docs[0][0]["tipo"] = "=CCT-ALT"  # texto do índice, nunca fórmula
    docs[2] = (docs[2][0], "=HYPERLINK(\"x\")")  # nome que não é crl2026: vai para Revisao
    resultado = variaveis_maxqda.gerar(docs)
    caminhos = variaveis_maxqda.escrever(tmp_path / "2_processamento/maxqda", resultado)
    assert [p.name for p in caminhos] == [variaveis_maxqda.FICHEIROS["A"]]
    livro = load_workbook(caminhos[0])
    assert livro.sheetnames == ["Variaveis", "Revisao", "Proveniencia"]
    folha = livro["Variaveis"]
    assert [c.value for c in folha[1]] == list(variaveis_maxqda.COLUNAS["A"])
    assert folha.max_row == 3
    for nome_folha in livro.sheetnames:
        for linha in livro[nome_folha].iter_rows():
            for celula in linha:
                assert celula.data_type != "f"
                assert celula.value != 0
                assert celula.value != ""
    cabecalho = [c.value for c in folha[1]]
    linhas = [dict(zip(cabecalho, (c.value for c in r))) for r in folha.iter_rows(min_row=2)]
    acep = next(r for r in linhas if r["IDDocumento"] == "34/2026")
    assert acep["CodigoGEPDGERT"] is None and acep["Doc_base"] is None
    assert next(r for r in linhas if r["Nome do documento"] == NOMES[49])["TipoSubTipoDoc"] == "=CCT-ALT"
    assert livro["Revisao"].max_row == 2
    assert livro["Revisao"]["C2"].value == "=HYPERLINK(\"x\")"


def test_escrita_aceita_caminhos_longos(tmp_path):
    pasta = tmp_path / ("SharePoint - Centro de Relações Laborais " * 3).strip() / "RNC_Dados_2026" \
        / ("pasta com nome muito comprido " * 3).strip() / "2_processamento/maxqda"
    caminhos = variaveis_maxqda.escrever(pasta, variaveis_maxqda.gerar(_documentos(49)))
    assert len(str(caminhos[0])) > 260
    assert caminhos[0].is_file()


def test_nomeacao_escreve_o_xlsx_e_o_comando_regenera_sem_renomear(tmp_path, capsys):
    from crl_markdown.cli import main
    from crl_markdown.naming import execute_records
    from crl_markdown.recolha import Registo, sha256_ficheiro
    from crl_markdown.workspace import initialize

    entradas = ler_indice(RAIZ / "docs/BTE_2026_01_10_CRL_b.xlsx")
    origem = tmp_path / "original.pdf"
    origem.write_bytes(b"%PDF-1.4\nsynthetic copy fixture, no extraction\n")
    for entrada in entradas:
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(origem),
                               "sha256": sha256_ficheiro(origem)}
    registo_path = tmp_path / "RNC/0_gestao/catalogo/registo_bte.jsonl"
    pasta = initialize(tmp_path / "RNC")
    registo = Registo(registo_path, {e["chave"]: e for e in entradas})
    tabela = nomeacao.tabela_de_siglas(equipa=pasta / "0_gestao/vocabularios/siglas.csv")
    execute_records(registo, pasta, tabela, apply=True)
    xlsx = pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS["A"]
    livro = load_workbook(xlsx)
    folha = livro["Variaveis"]
    nomes = [r[1].value for r in folha.iter_rows(min_row=2)]
    assert len(nomes) == 280  # tipologia A do índice de 2026 (tipologia-e-exemplos.md, 3)
    nomes_pdf = {p.stem for p in (pasta / "1_fontes/irct").rglob("*.pdf")}
    assert set(nomes) <= nomes_pdf  # o nome de cada linha é o do ficheiro
    assert {r[0].value for r in folha.iter_rows(min_row=2)} == {"Convencoes_2026"}
    assert NOMES[34] in nomes and NOMES[39] not in nomes
    revisao_antes = livro["Revisao"].max_row

    xlsx.unlink()
    registo_antes = registo_path.read_bytes()
    pdfs_antes = sorted(p.name for p in (pasta / "1_fontes/irct").rglob("*.pdf"))
    assert main(["maxqda-variables", "--workspace", str(pasta)]) == 0
    assert "280" in capsys.readouterr().out
    assert registo_path.read_bytes() == registo_antes
    assert sorted(p.name for p in (pasta / "1_fontes/irct").rglob("*.pdf")) == pdfs_antes
    regenerado = load_workbook(xlsx)
    assert [r[1].value for r in regenerado["Variaveis"].iter_rows(min_row=2)] == nomes
    assert regenerado["Revisao"].max_row == revisao_antes


# ------------------------------------------------- revisão do PR 55 (04/12/2026)


def test_doc_base_le_as_referencias_como_a_nomeacao():
    (entrada, nome), = _documentos(49)
    entrada["altera"] = "CCT.21/2024; CCT (295/2025)"
    linha = _linha(variaveis_maxqda.gerar([(entrada, nome)]), nome)
    assert linha["Doc_base"] == "295/2025"
    assert nomeacao.referencias_dgcp(entrada["altera"]) == [(295, 2025), (21, 2024)]


def test_estados_com_nome_tem_uma_so_fonte():
    from crl_markdown import comparacoes, naming
    assert naming.ASSIGNED is nomeacao.ESTADOS_COM_NOME
    assert comparacoes.NOMEADOS is nomeacao.ESTADOS_COM_NOME


@pytest.mark.parametrize("campo, variavel", [
    ("num_bte", "Num_BTE"), ("data_bte", "Data_pub"), ("id_dgert", "IDDocumento"),
])
def test_identificacao_por_resolver_vai_para_revisao(campo, variavel):
    (entrada, nome), = _documentos(49)
    entrada[campo] = ""
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)[variavel] is None
    assert variavel in {r["Variável"] for r in resultado.revisao}


def test_data_invalida_vai_para_revisao_sem_parar_o_lote():
    docs = _documentos(49, 61)
    docs[0][0]["data_bte"] = "2026-02-30 00:00:00"
    resultado = variaveis_maxqda.gerar(docs)
    assert len(resultado.linhas["A"]) == 2
    assert _linha(resultado, NOMES[49])["Data_pub"] is None
    assert [(r["IDDocumento"], r["Variável"]) for r in resultado.revisao] == [("49/2026", "Data_pub")]


def test_ano_pub_sem_data_vem_do_ano_e_a_proveniencia_diz_isso():
    (entrada, nome), = _documentos(49)
    entrada["data_bte"] = ""
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Ano_pub"] == 2026
    origem = next(p["Origem"] for p in resultado.proveniencia if p["Variável"] == "Ano_pub")
    assert origem == "índice (ano do registo, sem data do BTE)"


def _pasta_nomeada(tmp_path, seqs=(49, 61)):
    from crl_markdown.recolha import Registo
    from crl_markdown.workspace import initialize

    pasta = initialize(tmp_path / "RNC")
    entradas = {}
    for entrada, nome in _documentos(*seqs):
        pdf = pasta / "1_fontes/irct/convencoes" / (nome + ".pdf")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"%PDF-1.4\n")
        entrada["nomeacao"] = {"estado": "nomeado", "nome": nome, "caminho": str(pdf)}
        entradas[entrada["chave"]] = entrada
    Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", entradas).guardar()
    return pasta


def test_regeneracao_manda_para_revisao_o_nome_sem_pdf(tmp_path):
    pasta = _pasta_nomeada(tmp_path)
    (pasta / "1_fontes/irct/convencoes" / (NOMES[61] + ".pdf")).unlink()
    _, resultado = variaveis_maxqda.regenerar(pasta)
    assert [r["Nome do documento"] for r in resultado.linhas["A"]] == [NOMES[49]]
    assert [(r["Nome do documento"], r["Variável"]) for r in resultado.revisao] == \
        [(NOMES[61], "Nome do documento")]
    assert "PDF" in resultado.revisao[0]["Motivo"]


def test_pdf_encontrado_pelo_nome_quando_a_pasta_mudou_de_sitio(tmp_path):
    pasta = _pasta_nomeada(tmp_path)
    movida = pasta.rename(tmp_path / "RNC_sincronizada")
    _, resultado = variaveis_maxqda.regenerar(movida)
    assert len(resultado.linhas["A"]) == 2 and resultado.revisao == []


def test_regeneracao_le_registo_e_vocabulario_com_caminho_longo(tmp_path, monkeypatch):
    pasta = _pasta_nomeada(tmp_path)
    pedidos = []
    original = variaveis_maxqda.longpath

    def registar(caminho):
        pedidos.append(Path(caminho).name)
        return original(caminho)

    monkeypatch.setattr(variaveis_maxqda, "longpath", registar)
    variaveis_maxqda.regenerar(pasta)
    assert {"registo_bte.jsonl", "tipologias_documentais.json", "irct"} <= set(pedidos)


def test_nomeacao_com_lote_todo_pendente_escreve_revisao_e_simulacao_nao_escreve(tmp_path):
    from crl_markdown.naming import execute_records
    from crl_markdown.recolha import Registo
    from crl_markdown.workspace import initialize

    pasta = initialize(tmp_path / "RNC")
    entradas = {e["chave"]: e for e, _ in _documentos(49, 61)}  # sem PDF: ficam pendentes
    registo = Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", entradas)
    xlsx = pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS["A"]
    execute_records(registo, pasta, {}, apply=False)
    assert not xlsx.exists()
    resultados = execute_records(registo, pasta, {}, apply=True)
    assert {r["estado"] for r in resultados} == {"por_confirmar"}
    livro = load_workbook(xlsx)
    assert livro["Variaveis"].max_row == 1
    assert livro["Revisao"].max_row == 3


# ------------------------------------------- segunda revisão do PR 55 (04/12/2026)


@pytest.mark.parametrize("alvo", ["outro.pdf", "nome.txt", "pasta"])
def test_caminho_registado_tem_de_ser_o_pdf_com_o_nome(tmp_path, alvo):
    from crl_markdown.recolha import Registo

    pasta = _pasta_nomeada(tmp_path)
    registo_path = pasta / "0_gestao/catalogo/registo_bte.jsonl"
    registo = Registo.carregar(registo_path)
    entrada = next(e for e in registo.entradas.values() if e["id_dgert"] == "61/2026")
    pdf = Path(entrada["nomeacao"]["caminho"])
    pdf.unlink()
    if alvo == "outro.pdf":
        falso = pdf.with_name("outro.pdf")
        falso.write_bytes(b"%PDF-1.4\n")
    elif alvo == "nome.txt":
        falso = pdf.with_suffix(".txt")
        falso.write_bytes(b"texto")
    else:
        falso = pdf  # pasta com o nome esperado terminado em .pdf
        falso.mkdir()
    entrada["nomeacao"]["caminho"] = str(falso)
    registo.guardar()
    _, resultado = variaveis_maxqda.regenerar(pasta)
    assert [r["Nome do documento"] for r in resultado.linhas["A"]] == [NOMES[49]]
    assert [(r["IDDocumento"], r["Variável"]) for r in resultado.revisao] == \
        [("61/2026", "Nome do documento")]


@pytest.mark.parametrize("campo, valor, variavel", [
    ("num_bte", -4, "Num_BTE"), ("num_bte", "4a", "Num_BTE"),
    ("ano", -2026, "Ano_pub"), ("id_dgert", "inválido", "IDDocumento"),
    ("id_dgert", "0/2026", "IDDocumento"), ("data_bte", "0026-01-29", "Data_pub"),
])
def test_identificacao_invalida_vai_para_revisao(campo, valor, variavel):
    (entrada, nome), = _documentos(49)
    entrada[campo] = valor
    if campo == "ano":
        entrada["data_bte"] = ""  # sem data, o ano vem do registo
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)[variavel] is None
    assert any(r["Variável"] == variavel and str(valor) in r["Motivo"] for r in resultado.revisao)


def test_proveniencia_do_acep_diz_a_regra_de_tipologia_aplicada():
    entrada = next(e for e in _indice().values() if e["id_dgert"] == "130/2026")
    assert "cmpregador" in entrada["titulo"]  # gralha real do índice
    resultado = variaveis_maxqda.gerar([(copy.deepcopy(entrada), "2026_11_A_C_130_EP017-2026_JF-STAL")])
    origem = next(p["Origem"] for p in resultado.proveniencia if p["Variável"] == "Tipo_conv")
    assert resultado.linhas["A"][0]["Tipo_conv"] == "ACEP"
    assert "titulo_empregador_publico" in origem and "«empregador público»" not in origem
    # Sem metadados da tipologia, a mesma regra do título, com a mesma tolerância.
    for campo in ("tipo_acordo_base", "regra_tipologia", "ambito_documental"):
        entrada = {**entrada, campo: ""}
    resultado = variaveis_maxqda.gerar([(entrada, "2026_11_A_C_130_EP017-2026_JF-STAL")])
    assert resultado.linhas["A"][0]["Tipo_conv"] == "ACEP"


# -------------------------------------------- terceira revisão do PR 55 (04/12/2026)


def test_empregador_publico_em_qualquer_ponto_do_titulo_da_acep_e_pede_revisao():
    (entrada, nome), = _documentos(16)
    entrada["titulo"] = "Acordo coletivo de trabalho entre o empregador público Município de X e o STAL"
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Tipo_conv"] == "ACEP"
    origem = next(p["Origem"] for p in resultado.proveniencia if p["Variável"] == "Tipo_conv")
    assert "«empregador público» no título" in origem
    # A nomeação não o reconheceu como ACEP: o âmbito do nome tem de ser confirmado.
    assert [r["Variável"] for r in resultado.revisao] == ["Tipo_conv"]


@pytest.mark.parametrize("campo, valor, variavel", [
    ("id_dgert", "49/2025", "IDDocumento"), ("num_bte", 100, "Num_BTE"),
])
def test_identificacao_com_os_criterios_da_nomeacao(campo, valor, variavel):
    (entrada, nome), = _documentos(49)
    entrada[campo] = valor
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)[variavel] is None
    assert any(r["Variável"] == variavel and str(valor) in r["Motivo"] for r in resultado.revisao)


@pytest.mark.parametrize("valor", ["2026-01-290", "29/01/20260", "2026-01-29x", date(2101, 1, 1),
                                   datetime(1899, 12, 31)])
def test_data_valida_da_mesma_forma_em_qualquer_formato(valor):
    (entrada, nome), = _documentos(49)
    entrada["data_bte"] = valor
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Data_pub"] is None
    assert "Data_pub" in {r["Variável"] for r in resultado.revisao}


@pytest.mark.parametrize("valor", ["2026-01-29 00:00:00", "2026-01-29T00:00:00", "29/01/2026",
                                   date(2026, 1, 29), datetime(2026, 1, 29, 0, 0)])
def test_formatos_de_data_aceites(valor):
    (entrada, nome), = _documentos(49)
    entrada["data_bte"] = valor
    assert _linha(variaveis_maxqda.gerar([(entrada, nome)]), nome)["Data_pub"] == date(2026, 1, 29)


# --------------------------------------------- quarta revisão do PR 55 (04/12/2026)


def test_acep_so_pelo_titulo_vai_sempre_para_revisao_mesmo_com_regra_personalizada():
    (entrada, nome), = _documentos(34)
    # Uma regra de tipologia da equipa manteve o âmbito privado: sem tipo_acordo_base.
    entrada.update(tipo_acordo_base="", ambito_documental="", regra_tipologia="regra_da_equipa")
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Tipo_conv"] == "ACEP"
    assert [r["Variável"] for r in resultado.revisao] == ["Tipo_conv"]


def test_acep_reconhecido_pela_tipologia_nao_pede_revisao():
    resultado = variaveis_maxqda.gerar(_documentos(34))
    assert _linha(resultado, NOMES[34])["Tipo_conv"] == "ACEP" and resultado.revisao == []


def test_cct_com_empregador_publico_no_titulo_continua_a_precisar_de_codigo():
    (entrada, nome), = _documentos(49)
    entrada["titulo"] += " (empregador público)"
    entrada["cod_irct"] = ""
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Tipo_conv"] == "CC"
    assert [r["Variável"] for r in resultado.revisao] == ["CodigoGEPDGERT"]


@pytest.mark.parametrize("altera", ["Diário da República", "Acordo Coletivo de Trabalho n.º 11/2021"])
def test_referencia_ao_diario_da_republica_so_dispensa_doc_base_num_acep(altera):
    (entrada, nome), = _documentos(49)
    entrada["altera"] = altera
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert _linha(resultado, nome)["Doc_base"] is None
    assert [r["Variável"] for r in resultado.revisao] == ["Doc_base"]


def test_acep_com_referencia_incompleta_ao_diario_da_republica_vai_para_revisao():
    (entrada, nome), = _documentos(34)
    entrada["altera"] = "Diário da República"
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert [r["Variável"] for r in resultado.revisao] == ["Doc_base"]


def test_nomeacao_le_registo_e_vocabularios_com_caminho_longo(tmp_path, monkeypatch):
    from crl_markdown import naming
    from crl_markdown.recolha import Registo
    from crl_markdown.workspace import initialize

    pasta = initialize(tmp_path / "RNC")
    registo_path = pasta / "0_gestao/catalogo/registo_bte.jsonl"
    Registo(registo_path, {e["chave"]: e for e, _ in _documentos(49)}).guardar()
    pedidos = []
    original = naming.longpath

    def registar(caminho):
        pedidos.append(Path(caminho).name)
        return original(caminho)

    monkeypatch.setattr(naming, "longpath", registar)
    naming.name_records(registo_path, pasta, pasta / "0_gestao/vocabularios/siglas.csv",
                        pasta / "0_gestao/vocabularios/empregadores_ambito.csv", apply=True)
    assert {"registo_bte.jsonl", "siglas.csv", "empregadores_ambito.csv",
            "tipologias_documentais.json", "catalogo_irct_2026.csv"} <= set(pedidos)
    assert (pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS["A"]).is_file()


# ---------------------------------------------- quinta revisão do PR 55 (04/12/2026)


@pytest.mark.parametrize("altera, revisao", [
    ("Acordo Coletivo de Trabalho n.° 11/2021", []),  # sinal de grau, como a tipologia aceita
    ("Acordo Coletivo de Trabalho n.º 11/2021 - Diário da República", []),
    ("Acordo Coletivo de Trabalho n.º 11/20210", ["Doc_base"]),  # ano com cinco dígitos
])
def test_referencia_dr_do_acep_lida_como_na_tipologia(altera, revisao):
    from crl_markdown import tipologias

    (entrada, nome), = _documentos(34)
    entrada["altera"] = altera
    resultado = variaveis_maxqda.gerar([(entrada, nome)])
    assert [r["Variável"] for r in resultado.revisao] == revisao
    assert bool(tipologias.RE_ACORDO.search(tipologias.normalizar(altera))) is (not revisao)


def test_xlsx_bloqueado_nao_impede_o_catalogo(tmp_path, monkeypatch):
    from crl_markdown.naming import execute_records

    pasta = _pasta_nomeada(tmp_path)
    from crl_markdown.recolha import Registo, sha256_ficheiro
    registo = Registo.carregar(pasta / "0_gestao/catalogo/registo_bte.jsonl")
    for entrada in registo.entradas.values():  # PDF recolhidos, ainda por nomear
        pdf = Path(entrada.pop("nomeacao")["caminho"])
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}

    def bloqueado(*_args, **_kwargs):
        raise PermissionError("ficheiro aberto no Excel")

    monkeypatch.setattr(variaveis_maxqda, "escrever", bloqueado)
    with pytest.raises(OSError, match="maxqda-variables"):
        execute_records(registo, pasta, {}, apply=True, accept_warnings=True)
    assert (pasta / "0_gestao/catalogo/catalogo_irct_2026.csv").is_file()
    assert (pasta / "0_gestao/catalogo/metadados_sharepoint.xlsx").is_file()


def test_nomeacao_usa_caminho_longo_na_inicializacao_e_no_pdf_de_origem(tmp_path, monkeypatch):
    from crl_markdown import naming, workspace
    from crl_markdown.recolha import Registo, sha256_ficheiro

    pedidos = []

    def registar(original):
        def chamar(caminho):
            pedidos.append(Path(caminho).name)
            return original(caminho)
        return chamar

    monkeypatch.setattr(workspace, "longpath", registar(workspace.longpath))
    pasta = workspace.initialize(tmp_path / "RNC")
    assert pasta == tmp_path / "RNC" and "RNC" in pedidos
    origem = tmp_path / "origem.pdf"
    origem.write_bytes(b"%PDF-1.4\n")
    (entrada, _), = _documentos(49)
    entrada["descarga"] = {"estado": "descarregado", "caminho": str(origem), "sha256": sha256_ficheiro(origem)}
    registo = Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", {entrada["chave"]: entrada})
    monkeypatch.setattr(naming, "longpath", registar(naming.longpath))
    naming.execute_records(registo, pasta, {}, apply=True, accept_warnings=True)
    assert "origem.pdf" in pedidos


# ------------------------------------------------ sexta revisão do PR 55 (04/12/2026)


def test_pdf_com_conteudo_diferente_do_registado_vai_para_revisao(tmp_path):
    from crl_markdown.naming import execute_records
    from crl_markdown.recolha import Registo, sha256_ficheiro

    pasta = _pasta_nomeada(tmp_path)
    registo = Registo.carregar(pasta / "0_gestao/catalogo/registo_bte.jsonl")
    for entrada in registo.entradas.values():
        pdf = Path(entrada["nomeacao"]["caminho"])
        entrada["nomeacao"]["sha256"] = sha256_ficheiro(pdf)
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}
    registo.guardar()
    (pasta / "1_fontes/irct/convencoes" / (NOMES[49] + ".pdf")).write_bytes(b"%PDF-1.4\noutro\n")
    # Regeneração: o hash do PDF não é o registado.
    _, resultado = variaveis_maxqda.regenerar(pasta)
    assert [r["Nome do documento"] for r in resultado.linhas["A"]] == [NOMES[61]]
    assert [(r["IDDocumento"], r["Variável"]) for r in resultado.revisao] == [("49/2026", "Nome do documento")]
    assert "conteúdo" in resultado.revisao[0]["Motivo"]
    # Exportação automática: o conflito da nomeação vai para Revisao, com o motivo dela.
    resultados = execute_records(registo, pasta, {}, apply=True, accept_warnings=True)
    conflito = next(r for r in resultados if r["chave"].endswith("00340036"))
    assert conflito["estado"] == "por_confirmar"
    livro = load_workbook(pasta / variaveis_maxqda.PASTA / variaveis_maxqda.FICHEIROS["A"])
    assert [r[1].value for r in livro["Variaveis"].iter_rows(min_row=2)] == [NOMES[61]]
    revisao = [[c.value for c in r] for r in livro["Revisao"].iter_rows(min_row=2)]
    assert [(r[3], r[4]) for r in revisao] == [("49/2026", "Nome do documento")]


def test_nomeacao_usa_caminho_longo_no_destino(tmp_path, monkeypatch):
    from crl_markdown import naming
    from crl_markdown.recolha import Registo, sha256_ficheiro
    from crl_markdown.workspace import initialize

    pasta = initialize(tmp_path / "RNC")
    origem = tmp_path / "origem.pdf"
    origem.write_bytes(b"%PDF-1.4\n")
    (entrada, _), = _documentos(49)
    entrada["descarga"] = {"estado": "descarregado", "caminho": str(origem), "sha256": sha256_ficheiro(origem)}
    registo = Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", {entrada["chave"]: entrada})
    destinos = []
    original = naming.longpath

    def registar(caminho):
        if Path(caminho).name == NOMES[49] + ".pdf":
            destinos.append(caminho)
        return original(caminho)

    monkeypatch.setattr(naming, "longpath", registar)
    naming.execute_records(registo, pasta, {}, apply=True, accept_warnings=True)
    # Planeamento (existência e hash) e aplicação, antes da cópia.
    assert len(destinos) >= 2
    assert registo.entradas[entrada["chave"]]["nomeacao"]["caminho"] == str(
        pasta / "1_fontes/irct/convencoes" / (NOMES[49] + ".pdf"))


def test_mensagem_de_xlsx_bloqueado_traz_o_comando_completo(tmp_path, monkeypatch):
    from crl_markdown.naming import execute_records
    from crl_markdown.recolha import Registo

    pasta = _pasta_nomeada(tmp_path)
    registo = Registo.carregar(pasta / "0_gestao/catalogo/registo_bte.jsonl")
    outro = tmp_path / "outro_registo.jsonl"
    registo.caminho = outro
    monkeypatch.setattr(variaveis_maxqda, "escrever",
                        lambda *_a, **_k: (_ for _ in ()).throw(PermissionError("aberto no Excel")))
    with pytest.raises(OSError) as erro:
        execute_records(registo, pasta, {}, apply=True)
    assert f'crl-md maxqda-variables --workspace "{pasta}" --registo "{outro}"' in str(erro.value)

"""Variáveis MAXQDA, tickets #49 a #54 (spec #47, ADR-0024).

Subtipos pelo título e tabela da equipa (#49), marcação manual de IPT (#50),
Natureza e SetorPublicoEmpresarial (#51), entidades e CAE (#52), tipologias B a
E (#53) e geração pela janela (#54). Os exemplos são os do índice de 2026 usados
em `docs/maxqda/tipologia-e-exemplos.md`.
"""

import ast
import copy
from pathlib import Path

import pytest
from openpyxl import load_workbook

from crl_markdown import variaveis_maxqda as vm
from crl_markdown.cli import main
from crl_markdown.recolha import Registo, sha256_ficheiro
from crl_markdown.workspace import initialize
from tests.test_variaveis_maxqda import NOMES as NOMES_A
from tests.test_variaveis_maxqda import _cae_validada, _documentos  # noqa: F401 (fixture)

RAIZ = Path(__file__).resolve().parents[1]
NOMES = {**NOMES_A, 335: "2026_28_P_E_335_030350_427-2025_PCT"}
# BTE 43/2015: a designação está no título (tipologia-e-exemplos.md, secção 11.2).
TITULO_IPT_2015 = ("Acordo coletivo entre o Centro Hospitalar do Algarve, EPE e outros e o Sindicato "
                   "dos Enfermeiros Portugueses - SEP (instrumento parcelar e transitório aplicável aos "
                   "trabalhadores enfermeiros em regime de contrato de trabalho).")


def _docs(*seqs):
    return _documentos(*seqs, nomes=NOMES)


def _uma(seq, *, tabelas=None, **campos):
    """`(linha, revisão, proveniência)` de um documento, com campos alterados."""
    (entrada, nome), = _docs(seq)
    nome = campos.pop("nome", nome)
    entrada.update(campos)
    resultado = vm.gerar([(entrada, nome)], tabelas)
    linha = next((r for linhas in resultado.linhas.values() for r in linhas), None)
    revisao = {(r["Variável"], r["Motivo"]) for r in resultado.revisao}
    origem = {p["Variável"]: p["Origem"] for p in resultado.proveniencia}
    return linha, revisao, origem


def _variaveis(revisao):
    return sorted({v for v, _ in revisao})


# ---------------------------------------------------------------- #49 subtipos


@pytest.mark.parametrize("seq, sub, reg", [
    (49, "Alt. salarial e outras", "Revisão Parcial"),
    (61, "Revisão Global", "Revisão Global"),
    (18, "Alt. salarial e outras e texto consolidado", "Revisão Parcial"),
    (16, "Revisão Global", "Revisão Global"),
    (34, "1ª Convenção", "1ª Convenção"),  # ACEP sem sufixo
    (36, "Deliberação", "Deliberação"),
    (220, "Retificação", "Retificação"),
])
def test_subtipo_dos_exemplos_reais(seq, sub, reg):
    linha, revisao, _ = _uma(seq)
    assert (linha["SubTipo_conv"], linha["SubTipo_conv_Reg"]) == (sub, reg)
    assert revisao == set()


@pytest.mark.parametrize("sufixo, sub", [
    ("Alteração salarial e outra", "Alt. salarial e outras"),
    ("Alteração salarial e outras", "Alt. salarial e outras"),
    ("Alteração salarial e outra e texto consolidado", "Alt. salarial e outras e texto consolidado"),
    ("Alteração salarial e outras/texto consolidado", "Alt. salarial e outras / texto consolidado"),
    ("Alteração salarial e outra/texto consolidado", "Alt. salarial e outras / texto consolidado"),
    ("Alteração salarial/texto consolidado", "Alt. salarial / texto consolidado"),
    ("Alterações", "Alteração"),
])
def test_outra_junta_se_a_outras_e_a_barra_fica_distinta(sufixo, sub):
    (entrada, _), = _docs(49)
    titulo = entrada["titulo"].rsplit(" - ", 1)[0] + f" - {sufixo}."
    linha, revisao, origem = _uma(49, titulo=titulo)
    assert linha["SubTipo_conv"] == sub and linha["SubTipo_conv_Reg"] == "Revisão Parcial"
    assert "maxqda_subtipos.csv" in origem["SubTipo_conv"] and revisao == set()


def _sem_sufixo(seq, tipo):
    (entrada, _), = _docs(seq)
    return {"tipo": tipo, "titulo": entrada["titulo"].rsplit(" - ", 1)[0] + "."}


@pytest.mark.parametrize("tipo", ["CCT", "AE", "ACT"])
def test_sem_sufixo_e_sem_documento_alterado_e_primeira_convencao(tipo):
    linha, revisao, _ = _uma(49, altera="", **_sem_sufixo(49, tipo))
    assert (linha["SubTipo_conv"], linha["SubTipo_conv_Reg"]) == ("1ª Convenção", "1ª Convenção")
    assert revisao == set()


@pytest.mark.parametrize("tipo", ["CCT", "AE", "ACT"])
def test_sem_sufixo_com_documento_alterado_fica_a_rever(tipo):
    linha, _, origem = _uma(49, **_sem_sufixo(49, tipo))
    assert linha["SubTipo_conv"] == "1ª Convenção A_rever"
    assert "documento alterado" in origem["SubTipo_conv"]


def test_acordo_de_carreira_sem_sufixo_com_documento_alterado_nao_fica_a_rever():
    """A_rever só cobre ACT, CCT e AE (decisão de 09/12/2026); o ACC vai para Revisao."""
    linha, revisao, _ = _uma(49, tipo_acordo_base="ACCE", **_sem_sufixo(49, "ACT"))
    assert linha["Tipo_conv"] == "ACC" and linha["SubTipo_conv"] is None
    assert any(v == "SubTipo_conv" and "ACT, CCT e AE" in m for v, m in revisao)


def test_acep_sem_sufixo_e_sempre_primeira_convencao_mesmo_com_documento_alterado():
    linha, revisao, _ = _uma(34, altera="Acordo Coletivo de Trabalho n.º 11/2021")
    assert linha["SubTipo_conv"] == "1ª Convenção" and revisao == set()


@pytest.mark.parametrize("titulo", [TITULO_IPT_2015,
                                    TITULO_IPT_2015.rstrip(".") + " - Alteração salarial e outras."])
def test_ipt_pelo_titulo_prevalece_sobre_o_sufixo(titulo):
    linha, revisao, origem = _uma(49, titulo=titulo)
    assert (linha["SubTipo_conv"], linha["SubTipo_conv_Reg"]) == ("IPT", "IPT")
    assert "instrumento parcelar e transitório" in origem["SubTipo_conv"]
    assert "SubTipo_conv" not in _variaveis(revisao)


@pytest.mark.parametrize("tipo, sufixo", [("CCT-ALT", "Alteração ao clausulado"),
                                          ("CCT", "Texto consolidado")])
def test_sufixo_sem_correspondencia_fica_vazio_e_vai_para_revisao(tipo, sufixo):
    (entrada, _), = _docs(49)
    linha, revisao, _ = _uma(49, tipo=tipo, titulo=entrada["titulo"].rsplit(" - ", 1)[0] + f" - {sufixo}.")
    assert linha["SubTipo_conv"] is None and linha["SubTipo_conv_Reg"] is None
    assert any(v == "SubTipo_conv" and sufixo in m for v, m in revisao)


def test_tabela_de_subtipos_e_copiada_so_se_nao_existir_e_relida_em_cada_geracao(tmp_path):
    pasta = initialize(tmp_path / "RNC")
    tabela = pasta / vm.VOCABULARIOS / vm.TABELA_SUBTIPOS
    # O texto, e não os bytes: no Windows o checkout do pacote pode trazer CRLF.
    assert tabela.read_text(encoding="utf-8-sig").splitlines() == (
        vm.PACOTE / vm.TABELA_SUBTIPOS).read_text(encoding="utf-8-sig").splitlines()
    texto = tabela.read_text(encoding="utf-8-sig").replace(
        "A;Alteração salarial e outras;Alt. salarial e outras;", "A;Alteração salarial e outras;Alt. sal. equipa;")
    tabela.write_text(texto, encoding="utf-8")
    initialize(pasta)  # não repõe a tabela do pacote
    assert "Alt. sal. equipa" in tabela.read_text(encoding="utf-8")
    linha, _, origem = _uma(49, tabelas=vm.carregar_tabelas(pasta / vm.VOCABULARIOS))
    assert linha["SubTipo_conv"] == "Alt. sal. equipa"
    assert origem["SubTipo_conv"].startswith("tabela da equipa (maxqda_subtipos.csv, linha 2)")


def test_cada_sufixo_do_indice_de_2026_tem_correspondencia():
    """Os 280 documentos da tipologia A do índice de teste: nenhum subtipo por resolver."""
    from tests.test_variaveis_maxqda import _indice
    docs = [(copy.deepcopy(e), "2026_01_P_C_001_000001_A-B") for e in _indice().values()]
    resultado = vm.gerar(docs)
    assert len(resultado.linhas["A"]) == 280
    assert [r for r in resultado.revisao if r["Variável"] == "SubTipo_conv"] == []


# ------------------------------------------------------------ #50 marcação IPT


def _tabelas_ipt(tmp_path, linhas):
    pasta = tmp_path / "vocabularios"
    pasta.mkdir()
    (pasta / vm.TABELA_IPT).write_text("IDDocumento;SubTipo_conv;nota\n" + "".join(
        f"{linha}\n" for linha in linhas), encoding="utf-8")
    return vm.carregar_tabelas(pasta)


def test_marcacao_manual_de_ipt_prevalece_e_fica_na_proveniencia(tmp_path):
    """Como o BTE 18/2024: o título tem sufixo de alteração e não diz IPT."""
    tabelas = _tabelas_ipt(tmp_path, ["18/2026;IPT;designação só no articulado"])
    linha, revisao, origem = _uma(18, tabelas=tabelas)
    assert (linha["SubTipo_conv"], linha["SubTipo_conv_Reg"]) == ("IPT", "IPT")
    assert origem["SubTipo_conv"] == "marcação manual (maxqda_marcacoes_ipt.csv, linha 2)"
    assert "SubTipo_conv" not in _variaveis(revisao)


def test_marcacao_para_documento_inexistente_ou_invalida_vai_para_revisao(tmp_path):
    tabelas = _tabelas_ipt(tmp_path, ["999/2026;IPT;", "1/2026;IPT;", "abc;IPT;", "49/2026;Outro;"])
    resultado = vm.gerar(_docs(49, 1), tabelas)
    motivos = {r["IDDocumento"]: r["Motivo"] for r in resultado.revisao if r["Variável"] == "SubTipo_conv"}
    assert "não está no registo" in motivos["999/2026"]
    assert "não é convenção" in motivos["1/2026"]
    assert "inválido" in motivos["abc"]
    assert "use IPT" in motivos["49/2026"] and "ignorada" in motivos["49/2026"]
    # A marcação inválida não apaga o subtipo: o sufixo do título continua a decidir.
    linha = next(r for r in resultado.linhas["A"])
    assert (linha["SubTipo_conv"], linha["SubTipo_conv_Reg"]) == ("Alt. salarial e outras", "Revisão Parcial")


# ------------------------------------------- #51 Natureza e SetorPublicoEmpresarial


def test_ae_018_stcp_e_privada_com_setor_local():
    linha, revisao, origem = _uma(18)
    assert (linha["Natureza"], linha["SetorPublicoEmpresarial"]) == ("Privada", "Local")
    assert origem["Natureza"] == "nome crl2026 (âmbito S)"
    assert "SEL" in origem["SetorPublicoEmpresarial"] and revisao == set()


@pytest.mark.parametrize("subsetor, valor", [("SEE", "Central"), ("SEL", "Local"), ("SER", "SPE")])
def test_cada_subsetor_da_lista(subsetor, valor):
    tabelas = vm.carregar_tabelas()
    (entrada, _), = _docs(49)
    patronal = entrada["outorgantes"].split(";")[0]
    tabelas.subsetores[vm.nomeacao.chave_entidade(patronal)] = (subsetor, patronal)
    linha, revisao, _ = _uma(49, tabelas=tabelas, nome=NOMES[49].replace("_P_", "_S_", 1))
    assert (linha["Natureza"], linha["SetorPublicoEmpresarial"]) == ("Privada", valor)
    assert revisao == set()


def test_subsetor_pela_sigla_do_nome_quando_a_grafia_do_outorgante_difere():
    """O índice escreve «EPAL - Empresa Portuguesa das Águas Livres, SA»; a lista não."""
    linha, revisao, origem = _uma(
        49, nome="2026_04_S_C_049_027101_EPAL-SITESE",
        outorgantes="EPAL - Empresa Portuguesa das Águas Livres, SA; "
                    "Sindicato dos Trabalhadores do Setor de Serviços - SITESE")
    assert linha["SetorPublicoEmpresarial"] == "Central"
    assert "sigla EPAL" in origem["SetorPublicoEmpresarial"] and revisao == set()


def test_ambito_vem_do_nome_e_nao_da_lista():
    """A TAP tem âmbito P no nome (resposta 20): sem setor, mesmo que a lista o tivesse."""
    tabelas = vm.carregar_tabelas()
    tabelas.subsetores[vm.nomeacao.chave_entidade("Transportes Aéreos Portugueses, SA")] = ("SEE", "TAP")
    linha, revisao, _ = _uma(36, tabelas=tabelas)
    assert (linha["Natureza"], linha["SetorPublicoEmpresarial"]) == ("Privada", None)
    # Com S no nome e entidade sem subsetor na lista: vazio e Revisao.
    linha, revisao, _ = _uma(49, nome=NOMES[49].replace("_P_", "_S_", 1))
    assert linha["SetorPublicoEmpresarial"] is None
    assert _variaveis(revisao) == ["SetorPublicoEmpresarial"]


def test_acep_e_publica():
    linha, _, _ = _uma(34)
    assert (linha["Natureza"], linha["SetorPublicoEmpresarial"]) == ("Pública", None)


# ------------------------------------------------------- #52 entidades e CAE


@pytest.mark.parametrize("seq", [49, 18, 16, 34, 220, 38, 1, 39, 331])
def test_siglas_das_variaveis_sao_as_do_nome(seq):
    linha, _, origem = _uma(seq)
    siglas = NOMES[seq].rsplit("_", 1)[1].split("-")
    assert [linha["Entidade_patronal_1"], linha["Entidade_sindical_1"]] == siglas
    assert origem["Entidade_patronal_1"].startswith("nome crl2026 (sigla patronal")


def test_siglas_encurtadas_no_nome_ficam_encurtadas_nas_variaveis():
    linha, _, _ = _uma(49, nome="2026_04_P_C_049_027101_AHET-SITE")
    assert (linha["Entidade_patronal_1"], linha["Entidade_sindical_1"]) == ("AHET", "SITE")


def test_pct_sem_outorgantes_fica_sem_entidades_e_sem_revisao():
    linha, revisao, _ = _uma(335)
    assert (linha["Entidade_patronal_1"], linha["Entidade_sindical_1"]) == (None, None)
    assert not {"Entidade_patronal_1", "Entidade_sindical_1"} & set(_variaveis(revisao))


def _tabelas_cae(tmp_path, linhas):
    pasta = tmp_path / "vocabularios"
    pasta.mkdir()
    (pasta / vm.TABELA_CAE).write_text(
        "descritor;CAE_sec;CAE_div;EtiquetaCAE_rev4;validado;nota\n" + "".join(f"{linha}\n" for linha in linhas),
        encoding="utf-8")
    return vm.carregar_tabelas(pasta)


HOTELARIA = "I - Atividades de alojamento e restauração."


def test_cae_vazia_com_correspondencia_validada_preenche_as_tres_variaveis(tmp_path):
    tabelas = _tabelas_cae(tmp_path, [f"HOTELARIA;I;55;{HOTELARIA};sim;",
                                      "REMUNERAÇÕES;;;;sim;não classificante"])
    linha, revisao, origem = _uma(49, tabelas=tabelas, cae="", sectores="HOTELARIA; REMUNERAÇÕES")
    assert (linha["CAE_sec"], linha["CAE_div"], linha["EtiquetaCAE_rev4"]) == ("I", 55, HOTELARIA)
    assert origem["CAE_sec"] == "tabela da equipa (maxqda_cae_setores.csv, linhas 2)"
    assert revisao == set()


@pytest.mark.parametrize("linhas, sectores, motivo", [
    ([f"HOTELARIA;I;55;{HOTELARIA};;"], "HOTELARIA", "sem correspondência validada"),  # por validar
    ([f"HOTELARIA;I;55;{HOTELARIA};sim;"], "HOTELARIA; PESCA", "PESCA"),
    ([f"HOTELARIA;I;55;{HOTELARIA};sim;", "PESCA;A;03;A - Agricultura;sim;"], "HOTELARIA; PESCA",
     "secções A, I"),
    (["REMUNERAÇÕES;;;;sim;"], "REMUNERAÇÕES", "não classificantes"),
])
def test_cae_em_falta_ou_ambigua_fica_vazia_com_motivo(tmp_path, linhas, sectores, motivo):
    linha, revisao, _ = _uma(49, tabelas=_tabelas_cae(tmp_path, linhas), cae="", sectores=sectores)
    assert (linha["CAE_sec"], linha["CAE_div"], linha["EtiquetaCAE_rev4"]) == (None, None, None)
    assert _variaveis(revisao) == ["CAE_div", "CAE_sec", "EtiquetaCAE_rev4"]
    assert all(motivo in m for _, m in revisao)


def test_cae_do_indice_prevalece_sobre_os_setores(tmp_path):
    tabelas = _tabelas_cae(tmp_path, [f"HOTELARIA;I;55;{HOTELARIA};sim;"])
    linha, revisao, origem = _uma(49, tabelas=tabelas, cae="55101", sectores="PESCA")
    assert (linha["CAE_sec"], linha["CAE_div"], linha["EtiquetaCAE_rev4"]) == ("I", 55, HOTELARIA)
    assert origem["CAE_sec"] == "índice (CAE 55101)" and revisao == set()


# -------------------------------------------------------- #53 tipologias B a E


def test_adesao_038():
    linha, revisao, _ = _uma(38)
    assert linha["Grupo do documento"] == "Adesoes_2026"
    assert (linha["Tipo_conv"], linha["SubTipo_conv"]) == ("ADESÃO", None)
    assert (linha["CodigoGEPDGERT"], linha["Doc_base"]) == ("26262", "329/2025")
    assert revisao == set()


@pytest.mark.parametrize("seq, tipo_conv, sub, portaria", [
    (1, "PE", None, "457/2025"),
    (335, "PCT", "Alteração", "306/2026"),
])
def test_portarias_com_numero_e_ano_da_portaria(seq, tipo_conv, sub, portaria):
    linha, revisao, origem = _uma(seq)
    assert linha["Grupo do documento"] == "Portarias_2026"
    assert (linha["Tipo_conv"], linha["SubTipo_conv"], linha["Portaria"]) == (tipo_conv, sub, portaria)
    assert "DocumentosEmVigor" in origem["Portaria"] and revisao == set()


def test_aviso_039_entra_no_d_com_o_nome_da_familia_c():
    resultado = vm.gerar(_docs(39))
    assert resultado.linhas["A"] == []
    linha, = resultado.linhas["D"]
    assert linha["Nome do documento"] == NOMES[39] and "_C_" in linha["Nome do documento"]
    assert (linha["Tipo_conv"], linha["SubTipo_conv"]) == ("AVISO", "Alteração e texto consolidado")
    assert linha["Natureza"] == "Pública"
    assert (linha["CodigoGEPDGERT"], linha["Doc_base"]) == (None, None)  # acordo do Diário da República
    assert resultado.revisao == []


@pytest.mark.parametrize("inicio, sub", [
    ("Alteração ao", "Alteração"), ("Alterações ao", "Alterações"),
    ("Alteração / texto consolidado do", "Alteração / texto consolidado"),
    ("Deliberação da comissão paritária ao", "Deliberação"),
])
def test_categorias_de_alteracao_dos_avisos(inicio, sub):
    (entrada, _), = _docs(39)
    titulo = entrada["titulo"].replace("Alteração e texto consolidado ao", inicio, 1)
    linha, revisao, _ = _uma(39, titulo=titulo)
    assert linha["SubTipo_conv"] == sub and revisao == set()


def test_aviso_331_de_cessacao_fica_no_d_com_av_ces_e_nome_da_familia_x():
    resultado = vm.gerar(_docs(331))
    linha, = resultado.linhas["D"]
    assert "_X_" in linha["Nome do documento"]
    assert (linha["Tipo_conv"], linha["SubTipo_conv"], linha["SubTipo_conv_Reg"]) == ("AV", "AV-CES", "AV-CES")
    assert resultado.revisao == []


def test_acordao_348_sem_entidades_nem_cae():
    linha, revisao, _ = _uma(348)
    assert list(linha) == list(vm.COLUNAS["E"])
    assert linha["Tipo_conv"] == "ACÓRDÃO" and linha["Grupo do documento"] == "DecisoesJudiciais_2026"
    assert not {"Natureza", "Entidade_patronal_1", "CAE_sec", "Portaria"} & set(linha)
    assert revisao == set()


def test_colunas_que_nao_se_aplicam_sao_omitidas():
    assert [tip for tip, colunas in vm.COLUNAS.items() if "Portaria" in colunas] == ["C"]
    assert "Natureza" not in vm.COLUNAS["E"] and "CAE_sec" not in vm.COLUNAS["E"]
    for tip in "ABCD":
        assert {"Natureza", "SetorPublicoEmpresarial", "Entidade_patronal_1", "CAE_sec"} <= set(vm.COLUNAS[tip])
    for colunas in vm.COLUNAS.values():
        assert colunas[:2] == ("Grupo do documento", "Nome do documento")
        # Obrigatória em todas, mesmo vazia (adesões, PE, acórdãos): interoperabilidade.
        assert {"SubTipo_conv", "SubTipo_conv_Reg"} <= set(colunas)
        assert not {"Num_trab_abrangidos", "Vigencia_conv", "Amb_Geografico", "Paralelos_Grupo"} & set(colunas)


# ---------------------------- aceitação pelos comandos reais (#49 a #53, #54)


def _pasta(tmp_path, seqs):
    pasta = initialize(tmp_path / "RNC")
    origem = tmp_path / "recolha"
    origem.mkdir()
    entradas = {}
    for entrada, _ in _docs(*seqs):
        pdf = origem / entrada["ficheiro"]
        pdf.write_bytes(b"%PDF-1.4\n" + entrada["id_dgert"].encode())
        entrada["descarga"] = {"estado": "descarregado", "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}
        entradas[entrada["chave"]] = entrada
    Registo(pasta / "0_gestao/catalogo/registo_bte.jsonl", entradas).guardar()
    return pasta


def _ler(pasta, tip):
    livro = load_workbook(pasta / vm.PASTA / vm.FICHEIROS[tip])
    cabecalho = [c.value for c in livro["Variaveis"][1]]
    linhas = [dict(zip(cabecalho, (c.value for c in r))) for r in livro["Variaveis"].iter_rows(min_row=2)]
    revisao = [[c.value for c in r] for r in livro["Revisao"].iter_rows(min_row=2)]
    return cabecalho, linhas, revisao


def test_aceitacao_um_xlsx_por_tipologia_pelos_comandos(tmp_path, capsys):
    pasta = _pasta(tmp_path, (49, 18, 38, 1, 335, 39, 331, 348))
    (pasta / vm.VOCABULARIOS / vm.TABELA_IPT).write_text(
        "IDDocumento;SubTipo_conv;nota\n18/2026;IPT;só no articulado\n", encoding="utf-8")
    assert main(["name", "--workspace", str(pasta), "--aplicar"]) == 0
    capsys.readouterr()
    nomeados = {p.stem for p in (pasta / "1_fontes/irct").rglob("*.pdf")}
    ids = {}
    for tip in "ABCDE":
        cabecalho, linhas, _ = _ler(pasta, tip)
        assert cabecalho == list(vm.COLUNAS[tip])
        assert {r["Nome do documento"] for r in linhas} <= nomeados
        ids[tip] = sorted(r["IDDocumento"] for r in linhas)
    assert ids == {"A": ["18/2026", "49/2026"], "B": ["38/2026"], "C": ["1/2026", "335/2026"],
                   "D": ["331/2026", "39/2026"], "E": ["348/2026"]}
    a = {r["IDDocumento"]: r for r in _ler(pasta, "A")[1]}
    assert a["18/2026"]["SubTipo_conv"] == "IPT"  # marcação na pasta de trabalho
    assert a["18/2026"]["SetorPublicoEmpresarial"] == "Local"
    antes = {tip: _ler(pasta, tip) for tip in "ABCDE"}
    assert main(["maxqda-variables", "--workspace", str(pasta)]) == 0
    saida = capsys.readouterr().out
    assert str(pasta / vm.PASTA) in saida and "Linhas em Revisao: " in saida
    assert {tip: _ler(pasta, tip) for tip in "ABCDE"} == antes


def test_aceitacao_tabelas_gravadas_pelo_excel_em_windows(tmp_path, capsys):
    """CSV em cp1252 é lido; CSV com «,» é ignorado com aviso em Revisao e na mensagem."""
    pasta = _pasta(tmp_path, (49, 18))
    vocab = pasta / vm.VOCABULARIOS
    (vocab / vm.TABELA_IPT).write_bytes(
        "IDDocumento;SubTipo_conv;nota\n18/2026;IPT;designação só no articulado\n".encode("cp1252"))
    (vocab / vm.TABELA_CAE).write_text(
        "descritor,CAE_sec,CAE_div,EtiquetaCAE_rev4,validado,nota\nHOTELARIA,I,55,x,sim,\n", encoding="utf-8")
    assert main(["name", "--workspace", str(pasta), "--aplicar"]) == 0
    capsys.readouterr()
    assert main(["maxqda-variables", "--workspace", str(pasta)]) == 0
    saida = capsys.readouterr().out
    assert "ATENÇÃO" in saida and "separador «,»" in saida
    _, linhas, revisao = _ler(pasta, "A")
    assert {r["IDDocumento"]: r["SubTipo_conv"] for r in linhas}["18/2026"] == "IPT"
    assert any(r[4] == vm.TABELA_CAE and "separador «,»" in r[5] for r in revisao)


# ------------------------------------------------------------------ #54 janela


def test_comando_e_janela_usam_a_mesma_funcao(tmp_path, monkeypatch, capsys):
    chamadas = []

    def falsa(*args):
        chamadas.append(args)
        return [], vm.Resultado(), "resumo de teste"

    monkeypatch.setattr(vm, "gerar_e_resumir", falsa)
    assert main(["maxqda-variables", "--workspace", str(tmp_path / "RNC")]) == 0
    assert chamadas and "resumo de teste" in capsys.readouterr().out
    arvore = ast.parse((RAIZ / "src/crl_markdown/app.py").read_text(encoding="utf-8"))
    chamadas_app = {f"{n.func.value.id}.{n.func.attr}" for n in ast.walk(arvore)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and isinstance(n.func.value, ast.Name)}
    assert "variaveis_maxqda.gerar_e_resumir" in chamadas_app
    assert "Gerar variáveis MAXQDA" in (RAIZ / "src/crl_markdown/app.py").read_text(encoding="utf-8")
    # Como o comando, a janela inicializa a pasta antes de gerar (tabelas em falta numa pasta antiga).
    funcao = next(n for n in ast.walk(arvore) if isinstance(n, ast.FunctionDef) and n.name == "generate_maxqda")
    ordem = [n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in ast.walk(funcao)
             if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))]
    assert ordem.index("initialize") < ordem.index("gerar_e_resumir")


def test_mensagem_final_diz_a_pasta_e_as_linhas_em_revisao(tmp_path):
    resultado = vm.gerar(_docs(49, 1))
    resultado.revisao.append({"Tipologia": "A"})
    caminhos = vm.escrever(tmp_path / vm.PASTA, resultado)
    texto = vm.texto_resumo(caminhos, resultado)
    assert str(tmp_path / vm.PASTA) in texto
    assert "A 1, B 0, C 1, D 0, E 0" in texto and "Linhas em Revisao: 1." in texto

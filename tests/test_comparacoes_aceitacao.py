"""Comparar uma convenção com a versão anterior, pelos comandos reais (issue #82)."""

import csv
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import openpyxl
import pytest

from crl_markdown import cli, comparacoes, naming
from crl_markdown.recolha import Registo
from crl_markdown.revisions import audit_revision, create_revision
from crl_markdown.validation import decide
from tests.convencoes_sinteticas import EQUIPA, NOME, OUTRA, Convencao, Mesa

ANTERIOR = [
    "Contrato coletivo entre a ACAP e o SINDEL",
    "Cláusula 1.ª", "Âmbito e vigência",
    "1- O presente contrato obriga as empresas e os trabalhadores filiados.",
    "2- O respectivo contrato vigora pelo prazo de doze meses.",
    "Cláusula 2.ª", "Subsídio de refeição",
    "1- O subsídio de refeição é de 4,29 euros por cada dia de trabalho.",
    "2- O subsídio é pago com a retribuição do mês seguinte.",
    "Cláusula 3.ª", "Deveres do empregador",
    "São deveres do empregador, entre outros previstos na lei:",
    "a) Respeitar e tratar com urbanidade cada trabalhador;",
    "b) Pagar pontualmente a retribuição devida;",
    "c) Proporcionar boas condições de segurança no trabalho.",
    "Cláusula 4.ª", "Formação profissional",
    "1- O empregador proporciona acções de formação contínua a todos os trabalhadores.",
    "Cláusula 5.ª", "Feriado municipal",
    "1- Além dos obrigatórios, observa-se o feriado municipal da localidade.",
    "Cláusula 6.ª", "Valor da hora",
    "1- O valor da hora de trabalho obtém-se pela expressão seguinte:",
    "VH = RM x 12 / 52 x PNT",
    "ANEXO I", "Tabela salarial",
    [["Nível", "Categoria", "Retribuição"], ["I", "Encarregado", "900,00"], ["II", "Operador", "850,00"]],
]
NOVA = [
    "Contrato coletivo entre a ACAP e o SINDEL",
    "Cláusula 1.ª", "Âmbito e vigência",
    "1-O presente contrato obriga as empresas e os trabalhadores filiados.",
    "2- O respetivo contrato vigora pelo prazo de doze meses.",
    "Cláusula 2.ª", "Subsídio de refeição",
    "1- O subsídio de refeição é de 4,42 euros por cada dia de trabalho.",
    "2- O subsídio é pago com a retribuição do mês seguinte.",
    "Cláusula 3.ª", "Deveres do empregador",
    "São deveres do empregador, entre outros previstos na lei:",
    "a) Respeitar e tratar com urbanidade cada trabalhador;",
    "b) Prevenir situações de assédio em toda a organização;",
    "c) Pagar pontualmente a retribuição devida;",
    "d) Proporcionar boas condições de segurança no trabalho.",
    "Cláusula 4.ª", "Teletrabalho",
    "1- A prestação em regime remoto depende sempre de acordo escrito entre as partes.",
    "Cláusula 5.ª", "Formação profissional",
    "1- O empregador proporciona ações de formação contínua a todos os trabalhadores.",
    "Cláusula 6.ª", "Valor da hora",
    "1- O valor da hora de trabalho obtém-se pela expressão seguinte:",
    "VH = RM x 12 / 52 x PNT",
    "ANEXO I", "Tabela salarial",
    [["Nível", "Categoria", "Retribuição"], ["I", "Encarregado", "950,00"], ["II", "Operador", "850,00"]],
]


@pytest.fixture
def mesa(tmp_path, monkeypatch):
    mesa = Mesa(tmp_path)
    original = comparacoes.converter
    monkeypatch.setattr(comparacoes, "converter", lambda *a, **k: original(*a, **{**k, "converter": mesa.conversor}))
    return mesa


def preparar_par(mesa, anterior=ANTERIOR, nova=NOVA, **opcoes):
    mesa.atual(Convencao(nova, pagina=101, **opcoes))
    comando(mesa, "prepare-comparisons", "--aplicar")
    mesa.pdf(mesa.pasta() / "ACAP_SINDEL_2023.pdf", Convencao(anterior, pagina=501, **opcoes))
    return mesa


def comando(mesa, nome, *opcoes):
    return cli.main([nome, "--workspace", str(mesa.root), *map(str, opcoes)])


def comparar(mesa, *opcoes):
    assert comando(mesa, "convert-comparisons") == 0
    return comando(mesa, "compare", "--pasta", NOME, "--textos-integrais", *opcoes)


def tabela(mesa, nome=NOME):
    folha = openpyxl.load_workbook(mesa.pasta(nome) / "clausulas.xlsx").active
    cabecalho, *linhas = folha.iter_rows(values_only=True)
    return [dict(zip(cabecalho, ["" if v is None else v for v in linha])) for linha in linhas]


def por_titulo(mesa):
    return {linha["Título"] or linha["ID"]: linha for linha in tabela(mesa)}


def pendentes(mesa):
    with (mesa.root / "3_analise/comparacoes/pendentes.csv").open(encoding="utf-8", newline="") as f:
        return {linha["pasta"]: linha for linha in csv.DictReader(f, delimiter=";")}


def resultado(mesa, nome=NOME):
    return json.loads((mesa.pasta(nome) / "resultado.json").read_text(encoding="utf-8"))


# Do princípio ao fim ------------------------------------------------------------

def test_percurso_completo_diz_o_que_mudou_e_onde(mesa):
    preparar_par(mesa)
    assert comando(mesa, "prepare-comparisons", "--aplicar") == 0
    assert pendentes(mesa)[NOME]["estado"] == "por_extrair"
    assert comparar(mesa) == 0
    linhas = por_titulo(mesa)
    estados = {titulo: linha["Estado"] for titulo, linha in linhas.items()}
    assert estados == {
        "Preâmbulo": "Igual", "Âmbito e vigência": "Alterada só na forma", "Subsídio de refeição": "Alterada",
        "Deveres do empregador": "Alterada", "Teletrabalho": "Nova", "Formação profissional": "Renumerada",
        "Valor da hora": "Por validar", "Tabela salarial": "Alterada", "Feriado municipal": "Eliminada"}
    assert linhas["Subsídio de refeição"]["O que mudou"] == "n.º 1, texto alterado."
    deveres = linhas["Deveres do empregador"]["O que mudou"]
    assert "alínea b) nova" in deveres
    assert "alínea b) passa a alínea c)" in deveres and "alínea c) passa a alínea d)" in deveres
    assert "alínea a)" not in deveres and "posição" not in deveres
    formacao = linhas["Formação profissional"]
    assert (formacao["Cláusula anterior"], formacao["Cláusula nova"]) == ("Cláusula 4.ª", "Cláusula 5.ª")
    assert formacao["O que mudou"].startswith("Renumerada de Cláusula 4.ª para Cláusula 5.ª. n.º 1, só forma")
    assert linhas["Valor da hora"]["O que mudou"] == "fórmula: por validar."
    assert linhas["Tabela salarial"]["O que mudou"] == "tabela, texto alterado."
    assert pendentes(mesa)[NOME]["estado"] == "comparada"
    assert sorted(p.name for p in mesa.pasta().iterdir()) == sorted([
        NOME + ".pdf", "ACAP_SINDEL_2023.pdf", "escolha.json", "clausulas.xlsx", "leitura.docx", "tecnico.xlsx",
        "resultado.json"])


def test_a_tabela_abre_no_maxqda_e_tem_as_paginas_do_bte(mesa):
    preparar_par(mesa)
    comparar(mesa)
    linhas = tabela(mesa)
    assert list(linhas[0])[:2] == ["ID", "Document Group"]
    assert all(linha["Document Group"] == linha["Estado"] for linha in linhas)
    assert len({linha["ID"] for linha in linhas}) == len(linhas) and all(len(linha["ID"]) <= 60 for linha in linhas)
    refeicao = por_titulo(mesa)["Subsídio de refeição"]
    assert (str(refeicao["Páginas BTE anterior"]), str(refeicao["Páginas BTE nova"])) == ("501", "101")
    assert "4,29" in refeicao["Texto anterior"] and "4,42" in refeicao["Texto novo"]


def test_o_documento_de_leitura_assinala_so_o_que_mudou(mesa):
    preparar_par(mesa)
    comparar(mesa)
    with zipfile.ZipFile(mesa.pasta() / "leitura.docx") as arquivo:
        assert arquivo.testzip() is None
        for parte in arquivo.namelist():
            ET.fromstring(arquivo.read(parte))
        xml = arquivo.read("word/document.xml").decode("utf-8")
    assert re.search(r"<w:strike/>[^>]*/></w:rPr><w:t [^>]*>4,29</w:t>", xml)
    assert re.search(r'<w:u w:val="single"/></w:rPr><w:t [^>]*>4,42</w:t>', xml)
    assert "Alterada só na forma (1)" in xml


def test_o_relatorio_tecnico_guarda_a_proveniencia(mesa):
    preparar_par(mesa)
    comparar(mesa)
    livro = openpyxl.load_workbook(mesa.pasta() / "tecnico.xlsx")
    assert livro.sheetnames == ["Resumo", "Correspondência", "Por validar", "Alternativas", "Excluído", "Proveniência"]
    valores = [linha[:2] for linha in livro["Proveniência"].iter_rows(min_row=2, values_only=True)]
    dados = dict(valores)
    assert dados["Versão anterior: ficheiro"] == "ACAP_SINDEL_2023.pdf"
    assert dados["Versão nova: conferência"] == "por conferir"
    assert dados["Impressão digital do resultado"] == resultado(mesa)["sha256_resultado"]
    assert any(campo == "Aviso" and "por conferir" in valor for campo, valor in valores)


def test_cada_unidade_aparece_uma_so_vez(mesa):
    preparar_par(mesa)
    comparar(mesa)
    linhas = resultado(mesa)["resultado"]["linhas"]
    for lado, texto in (("anterior", ANTERIOR), ("novo", NOVA)):
        ids = [r[lado]["id"] for r in linhas if r[lado]]
        assert len(ids) == len(set(ids))
        escrito = "\n".join(r[lado]["texto"] for r in linhas if r[lado] and r["nivel"] == "grupo")
        for linha in texto:
            for pedaco in [linha] if isinstance(linha, str) else sum(linha, []):
                assert pedaco in escrito


# O que as regras decidem, e o que deixam às pessoas -------------------------------

def test_sem_confirmar_textos_integrais_nada_fica_novo_nem_eliminado(mesa, capsys):
    preparar_par(mesa)
    comando(mesa, "convert-comparisons")
    assert comando(mesa, "compare") == 0
    assert "Falta confirmar" in capsys.readouterr().out
    linhas = por_titulo(mesa)
    assert linhas["Teletrabalho"]["Estado"] == linhas["Feriado municipal"]["Estado"] == "Por validar"
    # Dentro de uma cláusula que existe nas duas, uma alínea nova não depende disso.
    assert "alínea b) nova" in linhas["Deveres do empregador"]["O que mudou"]
    # Confirmar depois deixa o resultado desatualizado, e refazer é um pedido explícito.
    assert comando(mesa, "compare", "--pasta", NOME, "--textos-integrais") == 0
    assert por_titulo(mesa)["Teletrabalho"]["Estado"] == "Por validar"
    assert pendentes(mesa)[NOME]["estado"] == "desatualizada"
    comando(mesa, "compare", "--substituir")
    assert por_titulo(mesa)["Teletrabalho"]["Estado"] == "Nova"


CORPO = ["Contrato coletivo entre a ACAP e o SINDEL", "Cláusula 1.ª", "Âmbito",
         "1- O presente contrato obriga as empresas e os trabalhadores filiados."]


def uma_clausula(mesa, antes, depois, titulo="Férias"):
    preparar_par(mesa, [*CORPO, "Cláusula 2.ª", titulo, *antes], [*CORPO, "Cláusula 2.ª", titulo, *depois])
    assert comparar(mesa) == 0
    linha = por_titulo(mesa)[titulo]
    return linha["Estado"], linha["O que mudou"], linha["Por validar"]


@pytest.mark.parametrize("antes,depois,estado,nota", [
    (["1- O período de férias é de 22 dias úteis."], ["1- O período de férias é de 25 dias úteis."],
     "Alterada", "n.º 1, texto alterado."),
    (["1- A entidade regista as inspecções efectuadas no sector."], ["1 - A entidade regista as inspeções efetuadas no setor"],
     "Alterada só na forma", "n.º 1, só forma."),
    (["1- O trabalhador pode recusar- se a cumprir ordens ilegais."], ["1- O trabalhador pode recusar-se a cumprir ordens ilegais."],
     "Alterada só na forma", "n.º 1, só forma."),
    # O Acordo Ortográfico: consoantes, hífenes e acentos retirados.
    (["1- O objecto, os factores e a acta do fim-de-semana hão-de constar; quem vêem pára."],
     ["1- O objeto, os fatores e a ata do fim de semana hão de constar; quem veem para."],
     "Alterada só na forma", "n.º 1, só forma."),
    # Uma vírgula no meio da frase é conteúdo; a pontuação de fecho não.
    (["1- O trabalhador não pode recusar o serviço."], ["1- O trabalhador não, pode recusar o serviço."],
     "Alterada", "n.º 1, texto alterado."),
    (["a) O registo das horas, sempre atual;"], ["a) O registo das horas, sempre atual,"],
     "Alterada só na forma", "alínea a), só forma."),
    # Um acento que muda a palavra é conteúdo.
    (["1- A pessoa é nomeada pela direção do serviço."], ["1- A pessoa e nomeada pela direção do serviço."],
     "Alterada", "n.º 1, texto alterado."),
    (["1- Os montantes a pagar constam do anexo."], ["1- Os montantes apagar constam do anexo."],
     "Alterada", "n.º 1, texto alterado."),
    (["8- O gozo é interpolado por acordo.", "9- A marcação é anual."],
     ["8- O aviso é afixado na empresa.", "9- O gozo é interpolado por acordo.", "10- A marcação é anual."],
     "Alterada", "n.º 8 novo; n.º 8 passa a n.º 9; n.º 9 passa a n.º 10."),
    # A mesma alínea, uma vez na mesma linha e outra em linha própria.
    (["1- O gozo depende de acordo; b) Pode ser interpolado."], ["1- O gozo depende de acordo;", "b) Pode ser interpolado."],
     "Igual", ""),
    # Um parágrafo que a mudança de página partiu em dois.
    (["1- O período de férias é marcado por acordo entre o empregador e o trabalhador interessado."],
     ["1- O período de férias é marcado por acordo entre o empregador", "e o trabalhador interessado."],
     "Igual", ""),
])
def test_diferencas_dentro_de_uma_clausula(mesa, antes, depois, estado, nota):
    assert uma_clausula(mesa, antes, depois) == (estado, nota, "Não")


def test_um_marcador_perdido_na_leitura_fica_por_validar(mesa):
    estado, nota, validar = uma_clausula(mesa, ["1- O gozo depende sempre de acordo escrito."],
                                         ["O gozo depende sempre de acordo escrito."])
    assert (estado, validar) == ("Por validar", "Sim") and nota.endswith(": por validar.")


def test_texto_repetido_associa_se_pela_ordem(mesa):
    linhas = ["1- Igual ao previsto na lei geral.", "2- O registo é obrigatório.", "Igual ao previsto na lei geral."]
    assert uma_clausula(mesa, linhas, linhas)[0] == "Igual"


def test_clausulas_trocadas_ficam_as_duas_deslocadas(mesa):
    a = ["Cláusula 2.ª", "Férias", "1- O registo das férias é obrigatório."]
    b = ["Cláusula 3.ª", "Horários", "1- A folga semanal coincide com o domingo."]
    preparar_par(mesa, CORPO + a + b, [*CORPO, "Cláusula 2.ª", *b[1:], "Cláusula 3.ª", *a[1:]])
    comparar(mesa)
    linhas = por_titulo(mesa)
    for titulo in ("Férias", "Horários"):
        assert linhas[titulo]["Estado"] == "Renumerada"
        assert "Mudou de posição" in linhas[titulo]["O que mudou"] and "Renumerada" in linhas[titulo]["O que mudou"]
    assert linhas["Âmbito"]["Estado"] == "Igual"


def test_correspondencia_ambigua_mostra_as_alternativas(mesa):
    regra = "1- O registo é obrigatório e fica arquivado na sede."
    preparar_par(mesa, [*CORPO, "Cláusula 2.ª", "Férias", regra, "Cláusula 3.ª", "Horários", regra],
                 [*CORPO, "Cláusula 4.ª", "Boletim", regra])
    comparar(mesa)
    linhas = por_titulo(mesa)
    assert {linhas[t]["Estado"] for t in ("Férias", "Horários", "Boletim")} == {"Por validar"}
    folha = openpyxl.load_workbook(mesa.pasta() / "tecnico.xlsx")["Alternativas"]
    alternativas = {linha[1].split(" [")[0] for linha in folha.iter_rows(min_row=2, values_only=True)}
    assert alternativas == {"Cláusula 2.ª", "Cláusula 3.ª"}


def test_tabela_com_celulas_fundidas_fica_por_validar(mesa):
    preparar_par(mesa, fundidas=True)
    comparar(mesa)
    linha = por_titulo(mesa)["Tabela salarial"]
    assert (linha["Estado"], linha["O que mudou"]) == ("Por validar", "tabela: por validar.")


def test_texto_do_bte_nunca_e_formula_do_excel(mesa):
    preparar_par(mesa)
    comparar(mesa)
    for nome in ("clausulas.xlsx", "tecnico.xlsx"):
        for folha in openpyxl.load_workbook(mesa.pasta() / nome):
            assert not any(c.data_type == "f" for linha in folha.iter_rows() for c in linha)


def test_um_texto_maior_do_que_a_celula_remete_para_o_integral(mesa):
    longas = [f"{n}- Regra número {n} do regulamento interno, com o texto próprio desta empresa e deste local." for n in range(1, 420)]
    preparar_par(mesa, [*CORPO, "Cláusula 2.ª", "Regras", *longas], [*CORPO, "Cláusula 2.ª", "Regras", *longas])
    comparar(mesa)
    texto = por_titulo(mesa)["Regras"]["Texto novo"]
    assert len(texto) <= 32767 and texto.endswith("está em leitura.docx e em resultado.json.]")
    assert longas[-1] in json.dumps(resultado(mesa), ensure_ascii=False)


# Extração -----------------------------------------------------------------------

def test_converte_so_o_que_falta_e_fora_das_convencoes_do_ano(mesa):
    mesa.atual(Convencao(NOVA))
    mesa.converter_ano()
    preparar_par(mesa)
    mesa.convertidos.clear()
    assert comando(mesa, "convert-comparisons") == 0
    assert mesa.convertidos == ["ACAP_SINDEL_2023.pdf"]
    assert comando(mesa, "convert-comparisons") == 0
    assert mesa.convertidos == ["ACAP_SINDEL_2023.pdf"]
    area = mesa.root / "2_processamento/comparacoes"
    assert [p.stem for p in area.glob("*.md")] == ["2026_31_P_C_000_027204_ACAP-SINDEL"]
    assert [p.stem for p in (mesa.root / "2_processamento/texto").glob("*.md")] == [NOME]
    nomes = [r["nome"] for r in naming.name_records(
        mesa.root / "0_gestao/catalogo/registo_bte.jsonl", mesa.root, mesa.root / "0_gestao/vocabularios/siglas.csv",
        mesa.root / "0_gestao/vocabularios/empregadores_ambito.csv")]
    assert not any("_31_" in n for n in nomes)


@pytest.mark.parametrize("cabecalho, bte, esperado", [
    # O índice diz CCT.20231229.511/2023: o número só vale para a publicação dessa data.
    ("Boletim do Trabalho e Emprego {bte} 29 dezembro 2023", 48, "2023_48_P_C_511_027204_ACAP-SINDEL"),
    ("Boletim do Trabalho e Emprego, n.º {bte}, 8/12/2018", 45, "2018_45_P_C_000_027204_ACAP-SINDEL"),
    ("Sem cabeçalho", 6, "2021_06_P_C_000_027204_ACAP-SINDEL"),
])
def test_a_versao_anterior_tem_nome_proprio_pela_regra_do_ano(mesa, cabecalho, bte, esperado):
    """31/12/2026: a versão anterior não pode parecer uma convenção do ano."""
    mesa.atual(Convencao(NOVA))
    comando(mesa, "prepare-comparisons", "--aplicar")
    mesa.pdf(mesa.pasta() / "ACAP_SINDEL_6_2021.pdf", Convencao(ANTERIOR, cabecalho=cabecalho, bte=bte))
    comando(mesa, "convert-comparisons")
    area = mesa.root / "2_processamento/comparacoes"
    assert {p.stem for p in area.glob("*.md")} == {esperado, NOME}
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert pendentes(mesa)[NOME]["markdown_anterior"] == esperado
    assert list(comparacoes.pares(mesa.root).values()) == [[NOME]]


def test_sem_bte_nem_ano_pede_que_se_indiquem_no_nome_do_ficheiro(mesa, capsys):
    mesa.atual(Convencao(NOVA))
    comando(mesa, "prepare-comparisons", "--aplicar")
    mesa.pdf(mesa.pasta() / "anterior.pdf", Convencao(ANTERIOR, cabecalho="Sem cabeçalho"))
    comando(mesa, "convert-comparisons")
    assert "BRISA_41_2024.pdf" in capsys.readouterr().out
    assert mesa.convertidos == [NOME + ".pdf"]


def test_sem_conversao_pede_a_e_so_le_de_outra_forma_a_pedido(mesa, capsys):
    preparar_par(mesa)
    assert comando(mesa, "compare") == 0
    assert "Falta converter" in capsys.readouterr().out and not (mesa.pasta() / "resultado.json").exists()
    assert comando(mesa, "compare", "--leitura-simples") == 0
    assert "leitura simples (pdfplumber)" == resultado(mesa)["resultado"]["documentos"]["anterior"]["extracao"]
    assert "método simples" in (zipfile.ZipFile(mesa.pasta() / "leitura.docx").read("word/document.xml").decode("utf-8"))
    comando(mesa, "convert-comparisons")
    assert pendentes(mesa)[NOME]["estado"] == "desatualizada"


def test_usa_a_correcao_humana_e_avisa_quando_ela_chega_depois(mesa):
    preparar_par(mesa)
    comparar(mesa)
    area = mesa.root / "2_processamento/comparacoes"
    anterior = next(area.glob("*_000_*.md")).stem + ".pdf"
    revisao = create_revision(area, anterior, "Pessoa A")
    rascunho = revisao / "correcao.md"
    rascunho.write_text(rascunho.read_text(encoding="utf-8").replace("4,29", "4,42"), encoding="utf-8")
    audit_revision(revisao)
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert pendentes(mesa)[NOME]["estado"] == "desatualizada"
    comando(mesa, "compare", "--substituir")
    assert por_titulo(mesa)["Subsídio de refeição"]["Estado"] == "Igual"
    assert "correção humana" in resultado(mesa)["ambiente"]["conferencia"]["anterior"]


# Pastas -------------------------------------------------------------------------

def test_a_simulacao_nao_escreve_nada(mesa, capsys):
    mesa.atual(Convencao(NOVA))
    mesa.pdf(mesa.pasta(EQUIPA) / "ACAP_SINDEL_2023.pdf", Convencao(ANTERIOR))
    antes = {p: p.stat().st_mtime_ns for p in mesa.root.rglob("*")}
    assert comando(mesa, "prepare-comparisons") == 0
    saida = capsys.readouterr().out
    assert "Simulação" in saida and "Pastas da equipa associadas: 1" in saida
    assert {p: p.stat().st_mtime_ns for p in mesa.root.rglob("*")} == antes


def test_associa_a_pasta_da_equipa_sem_lhe_tocar(mesa):
    atual = mesa.atual(Convencao(NOVA))
    equipa = mesa.pasta(EQUIPA)
    mesa.pdf(equipa / "ACAP_SINDEL_29_2023.pdf", Convencao(ANTERIOR))
    (equipa / "2026_BTE_01_PRI_041.pdf").write_bytes(atual.read_bytes())
    antes = {p.name: p.read_bytes() for p in equipa.iterdir()}
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert {p.name: p.read_bytes() for p in equipa.iterdir()} == antes
    assert sorted(p.name for p in mesa.pasta().glob("*.pdf")) == [NOME + ".pdf", "ACAP_SINDEL_29_2023.pdf"]
    linha = pendentes(mesa)[NOME]
    assert (linha["pasta_equipa"], linha["estado"]) == (EQUIPA, "por_extrair")


def test_o_que_nao_e_seguro_fica_por_decidir(mesa):
    mesa.atual(Convencao(NOVA))
    for pasta in ("versao1_pastas", "053_BTE_05_2026_ACAP_SINDEL", "041_BTE_01_2026_OUTRAS_PARTES"):
        mesa.pdf(mesa.pasta(pasta) / "documento_2023.pdf", Convencao(ANTERIOR))
    # O PDF «atual» da equipa não é o que a aplicação recolheu.
    mesa.pdf(mesa.pasta(EQUIPA) / "2026_BTE_01_PRI_041.pdf", Convencao(ANTERIOR, pagina=7))
    comando(mesa, "prepare-comparisons", "--aplicar")
    with (mesa.root / "3_analise/comparacoes/pastas_por_decidir.csv").open(encoding="utf-8", newline="") as f:
        motivos = {linha["pasta_equipa"]: linha["motivo"] for linha in csv.DictReader(f, delimiter=";")}
    assert set(motivos) == {"versao1_pastas", "053_BTE_05_2026_ACAP_SINDEL", "041_BTE_01_2026_OUTRAS_PARTES", EQUIPA}
    assert "não é o PDF registado" in motivos[EQUIPA]
    assert [p.name for p in mesa.pasta().iterdir()] == [NOME + ".pdf"]


def test_com_varios_anteriores_a_escolha_e_da_equipa(mesa, capsys):
    preparar_par(mesa)
    mesa.pdf(mesa.pasta() / "ACAP_SINDEL_2018.pdf", Convencao(CORPO))
    (mesa.pasta() / "copia.pdf").write_bytes((mesa.pasta() / (NOME + ".pdf")).read_bytes())
    comando(mesa, "convert-comparisons")
    assert comando(mesa, "compare") == 0
    assert "falta escolher" in capsys.readouterr().out and not (mesa.pasta() / "resultado.json").exists()
    assert comando(mesa, "compare", "--pasta", NOME, "--anterior", "ACAP_SINDEL_2018.pdf") == 0
    comando(mesa, "convert-comparisons")
    comando(mesa, "compare")
    assert resultado(mesa)["resultado"]["documentos"]["anterior"]["nome"] == "ACAP_SINDEL_2018.pdf"
    assert comando(mesa, "compare", "--pasta", NOME, "--anterior", "copia.pdf") == 1


def test_o_proprio_atual_nao_serve_de_anterior_e_as_notas_ficam(mesa):
    mesa.atual(Convencao(NOVA))
    comando(mesa, "prepare-comparisons", "--aplicar")
    caminho = mesa.root / "3_analise/comparacoes/pendentes.csv"
    linhas = list(pendentes(mesa).values())
    linhas[0]["observacoes"] = "Pedido à DGERT"
    with caminho.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, list(linhas[0]), delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)
    (mesa.pasta() / "duplicado.pdf").write_bytes((mesa.pasta() / (NOME + ".pdf")).read_bytes())
    comando(mesa, "prepare-comparisons", "--aplicar")
    linha = pendentes(mesa)[NOME]
    assert (linha["estado"], linha["observacoes"]) == ("anterior_igual_ao_actual", "Pedido à DGERT")


def test_a_falha_de_uma_convencao_nao_interrompe_as_outras(mesa, capsys):
    preparar_par(mesa)
    mesa.atual(Convencao(NOVA, pagina=301), OUTRA, 52, "Contrato coletivo entre a ANIVEC e a FESETE")
    comando(mesa, "prepare-comparisons", "--aplicar")
    mesa.pdf(mesa.pasta(OUTRA) / "ANIVEC_2022.pdf", Convencao(["Aviso sem articulado.", "Nada mais a declarar."]))
    comando(mesa, "convert-comparisons")
    assert comando(mesa, "compare") == 1
    assert (mesa.pasta() / "resultado.json").is_file() and not (mesa.pasta(OUTRA) / "resultado.json").exists()
    assert "não encontrou cláusulas" in capsys.readouterr().out
    assert sorted(p.name for p in mesa.pasta(OUTRA).iterdir()) == [OUTRA + ".pdf", "ANIVEC_2022.pdf"]


def test_repetir_noutro_processo_da_o_mesmo_resultado(mesa):
    preparar_par(mesa)
    comparar(mesa)
    primeiro = resultado(mesa)["sha256_resultado"]
    leitura = (mesa.pasta() / "leitura.docx").read_bytes()
    raiz = Path(__file__).parents[1]
    for semente in ("1", "2"):
        subprocess.run([sys.executable, "-m", "crl_markdown", "compare", "--workspace", str(mesa.root), "--substituir"],
                       check=True, capture_output=True,
                       env={**os.environ, "PYTHONHASHSEED": semente, "PYTHONPATH": str(raiz / "src")})
        assert resultado(mesa)["sha256_resultado"] == primeiro
        assert (mesa.pasta() / "leitura.docx").read_bytes() == leitura


# Marcação no MAXQDA -------------------------------------------------------------

ESPACO = "{urn:QDA-XML:project:1.0}"


def ler_marcas(qdpx):
    """`{código: [texto marcado]}`, com as posições aplicadas ao texto que vai no ficheiro."""
    with zipfile.ZipFile(qdpx) as arquivo:
        raiz = ET.fromstring(arquivo.read("project.qde"))
        codigos = {c.get("guid"): c.get("name") for c in raiz.iter(ESPACO + "Code")}
        marcas = {nome: [] for nome in codigos.values()}
        for fonte in raiz.iter(ESPACO + "TextSource"):
            texto = arquivo.read("Sources/" + fonte.get("plainTextPath").removeprefix("internal://")).decode("utf-8")
            for selecao in fonte.iter(ESPACO + "PlainTextSelection"):
                nome = codigos[selecao.find(f"{ESPACO}Coding/{ESPACO}CodeRef").get("targetGUID")]
                marcas[nome].append(texto[int(selecao.get("startPosition")):int(selecao.get("endPosition"))])
        comentarios = {s.get("name"): s.find(ESPACO + "Description").text for s in raiz.iter(ESPACO + "PlainTextSelection")
                       if s.find(ESPACO + "Description") is not None}
    return marcas, comentarios


def exportacao_maxqda(qdpx, destino, trocar=None):
    """Uma exportação REFI-QDA com o texto que o MAXQDA teria."""
    with zipfile.ZipFile(qdpx) as origem, zipfile.ZipFile(destino, "w") as saida:
        for nome in origem.namelist():
            dados = origem.read(nome)
            saida.writestr(nome, dados.replace(*trocar) if trocar and nome.startswith("Sources/") else dados)
    return destino


def aprovar(mesa):
    for area in ("texto", "comparacoes"):
        pasta = mesa.root / "2_processamento" / area
        for md in pasta.glob("*.md"):
            decide(pasta, md.stem + ".pdf", reviewer="Pessoa A", decision="aprovado", scope="integral", notes="Visto no PDF.")


def test_marca_as_clausulas_no_texto_certo(mesa, capsys):
    preparar_par(mesa)
    comparar(mesa)
    assert comando(mesa, "mark-comparisons") == 0
    saida = capsys.readouterr().out
    assert "PRONTO, COM PONTOS A CONFERIR: 6 de 6" in saida and "não foi confirmado" in saida
    base = mesa.root / "3_analise/comparacoes/_marcacao"
    marcas, comentarios = ler_marcas(base / "marcas_01.qdpx")
    assert len(marcas["Alterado em 2026"]) == 6
    assert [m.split(" \n")[0] for m in marcas["Alterado em 2026"]] == [
        "Cláusula 2.ª - Subsídio de refeição", "Cláusula 3.ª - Deveres do empregador", "Cláusula 4.ª - Teletrabalho",
        "Cláusula 5.ª - Formação profissional", "Cláusula 6.ª - Valor da hora", "ANEXO I - Tabela salarial"]
    assert marcas["Alterado em 2026"][0].endswith("2- O subsídio é pago com a retribuição do mês seguinte.")
    assert marcas["Alterado em 2026"][-1].endswith("850,00")
    assert [m.split(" \n")[0] for m in marcas["Cláusula nova"]] == ["Cláusula 4.ª - Teletrabalho"]
    assert [m.split(" \n")[0] for m in marcas["Só partes por validar"]] == ["Cláusula 6.ª - Valor da hora"]
    assert marcas["Validada pela equipa"] == []
    assert comentarios["Cláusula 3.ª (Deveres do empregador)"] == "Novo: alínea b). Renumerações internas: 2."
    assert all(len(c) <= 500 for c in comentarios.values())
    assert "Feriado municipal" in (base / "marcas_01_verificacao.md").read_text(encoding="utf-8")
    primeiro = (base / "marcas_01.qdpx").read_bytes()
    comando(mesa, "mark-comparisons")
    assert (base / "marcas_02.qdpx").read_bytes() == primeiro


def test_so_marca_se_o_texto_do_maxqda_coincidir(mesa, tmp_path, capsys):
    preparar_par(mesa)
    comando(mesa, "convert-comparisons")
    aprovar(mesa)
    comando(mesa, "compare", "--pasta", NOME, "--textos-integrais")
    comando(mesa, "mark-comparisons")
    base = mesa.root / "3_analise/comparacoes/_marcacao"
    igual = exportacao_maxqda(base / "marcas_01.qdpx", tmp_path / "igual.qdpx")
    outra = exportacao_maxqda(base / "marcas_01.qdpx", tmp_path / "outra.qdpx", (b"4,42", b"4,4"))
    capsys.readouterr()
    assert comando(mesa, "mark-comparisons", "--qdpx", igual) == 0
    assert capsys.readouterr().out.startswith("PRONTO: 6 de 6")
    assert comando(mesa, "mark-comparisons", "--qdpx", outra) == 1
    assert "BLOQUEADO" in capsys.readouterr().out
    assert not (base / "marcas_03.qdpx").exists() and (base / "marcas_03_verificacao.md").exists()


def test_nao_marca_com_uma_comparacao_desatualizada(mesa, capsys):
    preparar_par(mesa)
    comparar(mesa)
    area = mesa.root / "2_processamento/comparacoes"
    revisao = create_revision(area, NOME + ".pdf", "Pessoa A")
    rascunho = revisao / "correcao.md"
    rascunho.write_text(rascunho.read_text(encoding="utf-8").replace("4,42", "4,50"), encoding="utf-8")
    audit_revision(revisao)
    assert comando(mesa, "mark-comparisons") == 1
    assert "mudou depois da comparação" in capsys.readouterr().out


def test_marca_varias_convencoes_num_so_ficheiro(mesa):
    preparar_par(mesa)
    mesa.atual(Convencao(NOVA, pagina=301), OUTRA, 52, "Contrato coletivo entre a ANIVEC e a FESETE")
    comando(mesa, "prepare-comparisons", "--aplicar")
    mesa.pdf(mesa.pasta(OUTRA) / "ANIVEC_2022.pdf", Convencao(ANTERIOR, pagina=601))
    comando(mesa, "convert-comparisons")
    comando(mesa, "compare")
    comando(mesa, "mark-comparisons")
    with zipfile.ZipFile(mesa.root / "3_analise/comparacoes/_marcacao/marcas_01.qdpx") as arquivo:
        raiz = ET.fromstring(arquivo.read("project.qde"))
    assert [f.get("name") for f in raiz.iter(ESPACO + "TextSource")] == [NOME, OUTRA]


def test_marcas_de_uma_clausula_renumerada_seguem_as_classes(mesa):
    """Os subcódigos vêm das classes, e não da frase que se mostra às pessoas."""
    regras = ["1- O trabalhador passa a ter direito ao registo diário.", "2- O registo é conservado na sede da empresa."]
    preparar_par(mesa, [*CORPO, "Cláusula 2.ª", "Registo", *regras],
                 [*CORPO, "Cláusula 2.ª", "Teletrabalho", "1- O regime depende sempre de acordo escrito entre as partes.",
                  "Cláusula 3.ª", "Registo", "1- O arquivo fica a cargo do serviço competente.",
                  regras[0].replace("1-", "2-"), regras[1].replace("2-", "3-")])
    comparar(mesa)
    comando(mesa, "mark-comparisons")
    marcas, comentarios = ler_marcas(mesa.root / "3_analise/comparacoes/_marcacao/marcas_01.qdpx")
    assert [m.split(" \n")[0] for m in marcas["Renumeração interna"]] == ["Cláusula 3.ª - Registo"]
    assert not marcas["Outra parte por validar"]
    assert comentarios["Cláusula 3.ª (Registo)"] == (
        "Renumerada de Cláusula 2.ª para Cláusula 3.ª. Novo: n.º 1. Renumerações internas: 2.")


def test_nao_marca_se_a_versao_anterior_mudou(mesa, capsys):
    preparar_par(mesa)
    comparar(mesa)
    mesa.pdf(mesa.pasta() / "ACAP_SINDEL_2023.pdf", Convencao(CORPO))
    comando(mesa, "convert-comparisons")
    capsys.readouterr()
    assert comando(mesa, "mark-comparisons") == 1
    assert "refaça a comparação" in capsys.readouterr().out


def test_nunca_escreve_nas_pastas_da_equipa(mesa):
    preparar_par(mesa)
    antiga = mesa.root / "3_analise/comparacoes" / EQUIPA
    antiga.mkdir()
    (antiga / (EQUIPA + ".pdf")).write_bytes((mesa.pasta() / (NOME + ".pdf")).read_bytes())
    mesa.pdf(antiga / "ACAP_2023.pdf", Convencao(ANTERIOR, pagina=501))
    comparar(mesa)
    comando(mesa, "compare", "--substituir")
    assert sorted(p.name for p in antiga.iterdir()) == [EQUIPA + ".pdf", "ACAP_2023.pdf"]


def test_um_ficheiro_da_equipa_com_o_mesmo_nome_nao_e_substituido(mesa, capsys):
    preparar_par(mesa)
    (mesa.pasta() / "leitura.docx").write_text("notas da equipa", encoding="utf-8")
    comparar(mesa)
    assert "Já existe na pasta" in capsys.readouterr().out
    assert (mesa.pasta() / "leitura.docx").read_text(encoding="utf-8") == "notas da equipa"


def test_um_resultado_aberto_noutro_programa_nao_deixa_mistura(mesa, monkeypatch):
    preparar_par(mesa)
    comparar(mesa)
    original = comparacoes.replace_file

    def preso(origem, destino):
        if destino.name == "leitura.docx":
            raise PermissionError("ficheiro em uso")
        original(origem, destino)
    monkeypatch.setattr(comparacoes, "replace_file", preso)
    assert comando(mesa, "compare", "--substituir") == 1
    assert pendentes(mesa)[NOME]["estado"] == "pronta"
    monkeypatch.undo()


def test_escolher_um_pdf_de_outra_pasta_copia_o(mesa, tmp_path):
    preparar_par(mesa)
    fora = mesa.pdf(tmp_path / "ACAP_2020.pdf", Convencao(CORPO))
    assert comando(mesa, "compare", "--pasta", NOME, "--anterior", fora) == 0
    assert (mesa.pasta() / fora.name).read_bytes() == fora.read_bytes()
    assert json.loads((mesa.pasta() / "escolha.json").read_text(encoding="utf-8"))["anterior"] == fora.name


def test_as_notas_ficam_mesmo_gravadas_pelo_excel_e_antes_da_nomeacao(mesa):
    mesa.atual(Convencao(NOVA))
    entrada = next(iter(mesa.entradas.values()))
    nomeacao = entrada.pop("nomeacao")
    guardar = Registo(mesa.root / "0_gestao/catalogo/registo_bte.jsonl", mesa.entradas).guardar
    guardar()
    comando(mesa, "prepare-comparisons", "--aplicar")
    caminho = mesa.root / "3_analise/comparacoes/pendentes.csv"
    linhas = list(pendentes(mesa).values())
    linhas[0]["observacoes"] = "Pedido à associação"
    with caminho.open("w", encoding="cp1252", newline="") as f:
        escritor = csv.DictWriter(f, list(linhas[0]), delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)
    assert comando(mesa, "prepare-comparisons", "--aplicar") == 0
    entrada["nomeacao"] = nomeacao
    guardar()
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert pendentes(mesa)[NOME]["observacoes"] == "Pedido à associação"


def test_o_titulo_decide_que_convencoes_se_comparam(mesa, capsys):
    """A prática da coordenação: revisões globais e «/ texto consolidado» sim, «e texto consolidado» não."""
    nomes = [f"2026_02_P_C_{n:03d}_01900{n % 10}_ANIVEC-FESETE" for n in range(60, 66)]
    mesa.atual(Convencao(NOVA))
    for n, (nome, sufixo) in enumerate(zip(nomes, (
            " - Alteração salarial e outras/texto consolidado.", " - Alteração salarial / texto consolidado.",
            " - Alteração salarial e outras e texto consolidado.", " - Alteração salarial e outras.",
            " - Revisão global e texto consolidado.", " - Texto consolidado."))):
        mesa.atual(Convencao(NOVA, pagina=301 + n), nome, 60 + n, sufixo=sufixo)
    assert comando(mesa, "prepare-comparisons", "--aplicar") == 0
    saida = capsys.readouterr().out
    assert "4 convenções a comparar: 2 revisões globais e 2 «/ texto consolidado»." in saida
    assert "Fora da comparação: 1 «e texto consolidado»." in saida
    assert "65/2026: o título fala em texto consolidado" in saida
    linhas = pendentes(mesa)
    assert {nome: (li["criterio"], li["anotar"]) for nome, li in linhas.items()} == {
        NOME: ("Revisão global", "o que mudou e o sentido da mudança"),
        nomes[0]: ("/ texto consolidado", "o que mudou"), nomes[1]: ("/ texto consolidado", "o que mudou"),
        nomes[4]: ("Revisão global", "o que mudou e o sentido da mudança")}
    assert not mesa.pasta(nomes[2]).exists() and mesa.pasta(nomes[0]).is_dir()


def test_a_versao_anterior_com_alteracoes_e_consolidado_usa_so_o_texto_integral(mesa):
    """«e texto consolidado» não se compara, mas serve de versão completa anterior."""
    alteracoes = [CORPO[0], "Artigo 1.º", "A cláusula 2.ª passa a ter a seguinte redação.", "Texto consolidado"]
    preparar_par(mesa, [*alteracoes, *ANTERIOR[1:]], NOVA)
    comparar(mesa)
    excluidos = resultado(mesa)["resultado"]["excluidos"]["anterior"]
    assert any("passa a ter a seguinte" in x["texto"] for x in excluidos)
    assert por_titulo(mesa)["Subsídio de refeição"]["Estado"] == "Alterada"


# Revisão do PR 84 ------------------------------------------------------------------

def test_a_confirmacao_mostrada_vale_so_para_aqueles_dois_ficheiros(mesa):
    preparar_par(mesa)
    comparar(mesa)
    assert pendentes(mesa)[NOME]["textos_integrais"] == "sim"
    anterior = mesa.pasta() / "ACAP_SINDEL_2023.pdf"
    mesa.pdf(anterior, Convencao(CORPO))
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert pendentes(mesa)[NOME]["textos_integrais"] == "por confirmar"
    anterior.unlink()
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert (pendentes(mesa)[NOME]["textos_integrais"], pendentes(mesa)[NOME]["estado"]) == ("por confirmar", "sem_anterior")


def duas_convencoes(mesa):
    mesa.atual(Convencao(NOVA))
    mesa.atual(Convencao(NOVA, pagina=301), OUTRA, 52, "Contrato coletivo entre a ANIVEC e a FESETE")
    antiga = mesa.root / "3_analise/comparacoes" / EQUIPA
    mesa.pdf(antiga / "ACAP_2020.pdf", Convencao(CORPO))
    mesa.pdf(antiga / "ACAP_2023.pdf", Convencao(ANTERIOR, pagina=501))
    return antiga


def test_um_pdf_da_equipa_sem_acesso_nao_para_as_outras(mesa, monkeypatch):
    duas_convencoes(mesa)
    original = comparacoes.sha256_ficheiro

    def sem_acesso(caminho):
        if Path(caminho).name == "ACAP_2023.pdf":
            raise PermissionError("acesso negado")
        return original(caminho)
    monkeypatch.setattr(comparacoes, "sha256_ficheiro", sem_acesso)
    assert comando(mesa, "prepare-comparisons", "--aplicar") == 0
    assert {li["estado"] for li in pendentes(mesa).values()} == {"sem_anterior"} and len(pendentes(mesa)) == 2
    assert [p.name for p in mesa.pasta().iterdir()] == [NOME + ".pdf"]
    texto = (mesa.root / "3_analise/comparacoes/pastas_por_decidir.csv").read_text(encoding="utf-8")
    assert EQUIPA in texto and "acesso negado" in texto


@pytest.mark.parametrize("falha,estados", [
    (NOME + ".pdf", {NOME: "falhou", OUTRA: "sem_anterior"}),
    ("ACAP_2023.pdf", {NOME: "sem_anterior", OUTRA: "sem_anterior"})])
def test_uma_copia_que_falha_nao_para_as_outras_nem_fica_a_meio(mesa, monkeypatch, capsys, falha, estados):
    antiga = duas_convencoes(mesa)
    original = naming._copy_verified

    def copiar(origem, destino, digest):
        if Path(destino).name == falha:
            raise PermissionError("acesso negado")
        return original(origem, destino, digest)
    monkeypatch.setattr(naming, "_copy_verified", copiar)
    assert comando(mesa, "prepare-comparisons", "--aplicar") == 0
    assert "acesso negado" in capsys.readouterr().out
    assert {nome: li["estado"] for nome, li in pendentes(mesa).items()} == estados
    assert not list(mesa.pasta().glob("ACAP_20*.pdf")) and len(list(antiga.iterdir())) == 2
    monkeypatch.undo()
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert pendentes(mesa)[NOME]["estado"] == "varias_anteriores"


def test_uma_convencao_retificada_para_e_texto_consolidado_sai_do_lote(mesa, capsys):
    preparar_par(mesa)
    comparar(mesa)
    mesa.atual(Convencao(NOVA, pagina=301), OUTRA, 52, "Contrato coletivo entre a ANIVEC e a FESETE")
    comando(mesa, "prepare-comparisons", "--aplicar")
    mesa.pdf(mesa.pasta(OUTRA) / "ANIVEC_2022.pdf", Convencao(ANTERIOR, pagina=601))
    entrada = next(e for e in mesa.entradas.values() if e["nomeacao"]["nome"] == NOME)
    entrada["titulo"] = "Contrato coletivo - Alteração salarial e outras e texto consolidado."
    Registo(mesa.root / "0_gestao/catalogo/registo_bte.jsonl", mesa.entradas).guardar()
    antes = (mesa.pasta() / "resultado.json").read_bytes()
    comando(mesa, "convert-comparisons")
    capsys.readouterr()
    assert comando(mesa, "compare", "--substituir") == 0
    assert NOME not in capsys.readouterr().out.split("Pastas da equipa")[0]
    assert (mesa.pasta() / "resultado.json").read_bytes() == antes
    assert (mesa.pasta(OUTRA) / "resultado.json").is_file()
    comando(mesa, "mark-comparisons")
    with zipfile.ZipFile(mesa.root / "3_analise/comparacoes/_marcacao/marcas_01.qdpx") as arquivo:
        raiz = ET.fromstring(arquivo.read("project.qde"))
    assert [f.get("name") for f in raiz.iter(ESPACO + "TextSource")] == [OUTRA]
    # Pedida pelo nome, continua a poder ser comparada.
    assert comando(mesa, "compare", "--pasta", NOME, "--substituir") == 0
    texto = (mesa.root / "3_analise/comparacoes/pastas_por_decidir.csv").read_text(encoding="utf-8")
    assert NOME in texto and "já não cumpre o critério" in texto


def test_renumerada_so_quando_o_conteudo_e_o_mesmo(mesa, capsys):
    """10.ª que passa a 25.ª com o mesmo texto é «Renumerada»; se um número mudar, é «Alterada»."""
    def clausula(n, titulo, *regras):
        return [f"Cláusula {n}.ª", titulo, *regras]
    fixa = "1- O registo dos tempos é diário e fica na sede da empresa."
    preparar_par(mesa, [*CORPO, *clausula(2, "Registo", fixa), *clausula(3, "Férias", "1- O período de férias é de 22 dias úteis.")],
                 [*CORPO, *clausula(2, "Teletrabalho", "1- O regime depende sempre de acordo escrito entre as partes."),
                  *clausula(3, "Registo", fixa), *clausula(4, "Férias", "1- O período de férias é de 25 dias úteis.")])
    comparar(mesa)
    linhas = por_titulo(mesa)
    assert (linhas["Registo"]["Estado"], linhas["Registo"]["O que mudou"]) == (
        "Renumerada", "Renumerada de Cláusula 2.ª para Cláusula 3.ª.")
    assert linhas["Férias"]["Estado"] == "Alterada" and linhas["Férias"]["O que mudou"].startswith("Renumerada de")
    comando(mesa, "mark-comparisons")
    marcas, _ = ler_marcas(mesa.root / "3_analise/comparacoes/_marcacao/marcas_01.qdpx")
    assert [m.split(" \n")[0] for m in marcas["Cláusula renumerada"]] == ["Cláusula 3.ª - Registo"]
    assert [m.split(" \n")[0] for m in marcas["Cláusula alterada"]] == ["Cláusula 4.ª - Férias"]


def test_um_resultado_de_regras_antigas_fica_desatualizado(mesa):
    preparar_par(mesa)
    comparar(mesa)
    caminho = mesa.pasta() / "resultado.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["resultado"]["motor"] = "1.0.0"
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    comando(mesa, "prepare-comparisons", "--aplicar")
    assert pendentes(mesa)[NOME]["estado"] == "desatualizada"
    assert comando(mesa, "mark-comparisons") == 1

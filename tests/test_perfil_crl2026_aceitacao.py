"""Aceitação pela conversão real (`convert_pdf`): perfil documental dos nomes crl2026.

Teste da rc7 na estação (issue #67): sem registo no catálogo, o perfil vinha só do
nome, e o reconhecimento pelo nome conhecia apenas o esquema antigo. Com nomes
crl2026 o perfil ficava «desconhecido», e por isso as portarias e as cessações pediam
a nota de depósito e as deliberações apareciam como estrutura não reconhecida.

O PDF é verdadeiro e passa pela auditoria; só o Docling é substituído.
"""
import json
from types import SimpleNamespace

import pytest

from crl_markdown.pipeline import Options, convert_pdf
from tests.pdf_sintetico import escrever_pdf, pagina_bte

PORTARIA = ("2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB", [
    "Portaria de extensão do contrato coletivo entre a AAROEDSL e o SETAAB",
    "Artigo 1.º",
    "As condições de trabalho constantes do contrato coletivo são estendidas no território.",
    "Artigo 2.º",
    "A presente portaria entra em vigor no quinto dia após a sua publicação.",
])
CESSACAO = ("2026_03_P_X_040_012345_CES", [
    "Aviso de cessação de vigência do contrato coletivo entre a ABC e o XYZ",
    "Para os efeitos previstos no Código do Trabalho, torna-se público que cessou a vigência.",
    "A cessação produz efeitos a partir da data da publicação do presente aviso.",
])
DELIBERACAO = ("2026_03_P_C_036_047048_537-2024_TAP-SITAVA", [
    "Acordo de empresa entre a TAP e o SITAVA - Deliberação da comissão paritária",
    "A comissão paritária reuniu e deliberou por unanimidade a interpretação seguinte.",
    "O tempo de deslocação conta como tempo de trabalho para todos os efeitos legais.",
])
AVISO_ACEP = ("2026_03_A_C_034_EP001-2026_JFVILANOVADEMILFONTES-STAL", [
    "Aviso n.º 3/2026 - Alteração ao acordo coletivo de empregador público n.º 1/2026",
    "Artigo 1.º - São alteradas as seguintes cláusulas:",
    "Cláusula 15.ª",
    "O período normal de trabalho é de sete horas por dia.",
])
CONVENCAO = ("2026_01_P_C_041_027204_ACAP-SINDEL", [
    "Contrato coletivo entre a ACAP e o SINDEL - Revisão global",
    "Cláusula 1.ª",
    "O presente contrato aplica-se em todo o território nacional.",
])


def _conversor(linhas):
    from docling_core.types.doc import DocItemLabel, DoclingDocument

    doc = DoclingDocument(name="documento")
    doc.add_text(label=DocItemLabel.TITLE, text=linhas[0])
    for linha in linhas[1:]:
        doc.add_text(label=DocItemLabel.TEXT, text=linha)
    return SimpleNamespace(
        convert=lambda _: SimpleNamespace(status=SimpleNamespace(value="success"), document=doc))


def _converter(pasta, caso, monkeypatch):
    monkeypatch.setattr("crl_markdown.pipeline.version", lambda _: "test")
    nome, linhas = caso
    pdf = escrever_pdf(pasta / f"{nome}.pdf", [pagina_bte(1, linhas)])
    return convert_pdf(pdf, pasta / "out" / f"{nome}.md", _conversor(linhas), Options())


def _mensagens(relatorio):
    return [f["message"] for f in relatorio["findings"]]


@pytest.mark.parametrize("caso", [PORTARIA, CESSACAO], ids=["portaria", "cessacao"])
def test_portaria_e_cessacao_crl2026_nao_pedem_nota_de_deposito(tmp_path, monkeypatch, caso):
    relatorio = _converter(tmp_path, caso, monkeypatch)
    assert not [m for m in _mensagens(relatorio) if "nota de depósito" in m]
    assert relatorio["profile_origin"] == "nome_canonico"


def test_perfis_das_portarias_e_cessacoes_crl2026(tmp_path, monkeypatch):
    assert _converter(tmp_path, PORTARIA, monkeypatch)["document_profile"] == "portaria"
    assert _converter(tmp_path, CESSACAO, monkeypatch)["document_profile"] == "cessacao_vigencia"


def test_deliberacao_crl2026_e_documento_declarativo(tmp_path, monkeypatch):
    relatorio = _converter(tmp_path, DELIBERACAO, monkeypatch)
    assert relatorio["document_profile"] == "deliberacao_comissao_paritaria"
    mensagens = _mensagens(relatorio)
    assert any(m.startswith("documento declarativo sem articulado") for m in mensagens)
    assert not any(m.startswith("nenhuma cláusula ou artigo reconhecido") for m in mensagens)
    assert not [m for m in mensagens if "nota de depósito" in m]


def test_aviso_de_alteracao_de_acep_crl2026_e_alteracao_publica(tmp_path, monkeypatch):
    relatorio = _converter(tmp_path, AVISO_ACEP, monkeypatch)
    assert relatorio["document_profile"] == "alteracao_publica"
    assert not [m for m in _mensagens(relatorio) if "nota de depósito" in m]


def test_convencao_privada_crl2026_continua_a_pedir_nota_de_deposito(tmp_path, monkeypatch):
    relatorio = _converter(tmp_path, CONVENCAO, monkeypatch)
    assert relatorio["document_profile"] == "convencao_privada"
    assert any("sem nota de depósito" in m for m in _mensagens(relatorio))


def test_catalogo_continua_a_ter_precedencia_sobre_o_nome_crl2026(tmp_path, monkeypatch):
    nome = PORTARIA[0]
    registo = tmp_path / "0_gestao/catalogo/registo_bte.jsonl"
    registo.parent.mkdir(parents=True)
    registo.write_text(json.dumps({"nomeacao": {"nome": nome + ".pdf"}, "familia": "convencao",
                                   "tipo": "CCT"}) + "\n", encoding="utf-8")
    pasta = tmp_path / "1_pdf"
    pasta.mkdir()
    relatorio = _converter(pasta, PORTARIA, monkeypatch)
    assert relatorio["profile_origin"] == "catalogo_rnc"
    assert relatorio["document_profile"] == "convencao_privada"


# Issue #68: avisos de alteração de acordos da Administração Pública anunciam no rótulo
# do artigo as cláusulas que se seguem.
ANUNCIOS = ("2026_03_A_C_035_EP002-2026_MUNICIPIOX-STAL", [
    "Aviso n.º 4/2026 - Alteração ao acordo coletivo de empregador público n.º 2/2026",
    "Artigo 1.º - São alteradas as seguintes cláusulas:",
    "Cláusula 15.ª",
    "O período normal de trabalho é de sete horas por dia.",
    "Artigo 2.º - São aditadas as seguintes cláusulas:",
    "Cláusula 30.ª",
    "O trabalhador tem direito a um dia de descanso no dia de aniversário.",
    "Artigo 3.º - São republicadas as seguintes cláusulas:",
    "Cláusula 31.ª",
    "A presente cláusula aplica-se a todos os trabalhadores.",
])
ANUNCIO_SEM_CLAUSULA = ("2026_03_A_C_036_EP003-2026_MUNICIPIOY-STAL", [
    "Aviso n.º 5/2026 - Alteração ao acordo coletivo de empregador público n.º 3/2026",
    "Artigo 1.º - São alteradas as seguintes cláusulas:",
    "Artigo 2.º",
    "O presente acordo entra em vigor no dia seguinte ao da publicação.",
])


def _sem_corpo(relatorio):
    return [m for m in _mensagens(relatorio) if "sem corpo válido" in m]


def test_artigo_que_anuncia_clausulas_alteradas_aditadas_ou_republicadas_e_aceite(
        tmp_path, monkeypatch):
    assert _sem_corpo(_converter(tmp_path, ANUNCIOS, monkeypatch)) == []


def test_anuncio_sem_clausula_a_seguir_continua_assinalado(tmp_path, monkeypatch):
    avisos = _sem_corpo(_converter(tmp_path, ANUNCIO_SEM_CLAUSULA, monkeypatch))
    assert len(avisos) == 1 and "Artigo 1.º" in avisos[0]


def test_anuncio_seguido_de_titulo_solto_e_de_clausula_e_aceite(tmp_path, monkeypatch):
    caso = ("2026_28_P_C_338_026667_APROSE-STAS", [
        "Contrato coletivo entre a APROSE e o STAS - Alteração salarial e outras",
        "Artigo 1.º - Revisão",
        "As cláusulas 1.ª e 2.ª do contrato são alteradas nos termos seguintes:",
        "CCT para a atividade de distribuição de seguros",
        "Cláusula 1.ª",
        "O presente contrato aplica-se em todo o território nacional.",
    ])
    assert _sem_corpo(_converter(tmp_path, caso, monkeypatch)) == []

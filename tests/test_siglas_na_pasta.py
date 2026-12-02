"""Aprovar siglas pendentes na pasta de trabalho, sem a pasta scripts (02/12/2026)."""

import csv
from pathlib import Path

import pytest

from crl_markdown import nomeacao, siglas_decisoes, siglas_lista

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src/crl_markdown/vocabularios"


def test_ha_uma_so_lista_no_repositorio_e_e_a_semente_da_aplicacao():
    assert (PACOTE / "lista_siglas_global.csv").is_file()
    assert siglas_decisoes.SEMENTE == PACOTE / "lista_siglas_global.csv"
    assert not (RAIZ / "vocabularios/lista_siglas_global.csv").exists()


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


LINHAS_SEMENTE = (
    "AP;Associação Pendente;Organização (DGERT);X;Activa;5.1;VERDADEIRO;DGERT-5.1;empregadores;;;;"
    "sigla fora do padrão;2026-11-25;;;;",
    "SX;Sindicato X;Organização (DGERT);X;Activa;1.1;VERDADEIRO;DGERT-1.1;trabalhadores;;;;"
    "nome por confirmar;2026-11-25;;;;",
)


def _lista(workspace, *extra, nome="semente.csv"):
    """Uma semente pequena, fora da pasta de trabalho, como a que vem na aplicação."""
    semente = Path(workspace) / nome
    semente.parent.mkdir(parents=True, exist_ok=True)
    semente.write_text("\n".join((";".join(nomeacao.COLUNAS_LISTA_GLOBAL), *LINHAS_SEMENTE, *extra)) + "\n",
                       encoding="utf-8")
    return semente


def test_aprovar_na_pasta_desbloqueia_e_guarda_o_historico(tmp_path):
    semente = _lista(tmp_path)
    antes_semente = semente.read_bytes()
    pasta = siglas_decisoes.vocabularios(tmp_path)
    siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente)
    antes = (pasta / "siglas.csv").read_bytes()
    _pendente(tmp_path, "Associação Pendente", "AssociacaoPendente", "D1 D2")
    _pendente(tmp_path, "Sindicato X", "SX", "D3")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    assert [linha["nome"] for linha in linhas] == ["Associação Pendente", "Sindicato X"]
    linhas[0].update(sigla="AP-NOVA", decisao="aprovar")

    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, responsavel="Equipa", hoje="2026-12-02",
                                           semente=semente)

    assert rel["aplicadas"] == ["Associação Pendente"]
    tabela = nomeacao.carregar_siglas(pasta / "siglas.csv")
    assert nomeacao.sigla("Associação Pendente", tabela) == ("APNOVA", None)
    assert nomeacao.origem_sigla("Sindicato X", tabela)[1] == "por_confirmar"
    # A semente não muda; a lista da pasta é derivada e tem outro nome.
    assert semente.read_bytes() == antes_semente
    assert not (pasta / "lista_siglas_global.csv").exists()
    assert (pasta / "lista_siglas_efectiva.csv").is_file()
    manifesto = __import__("json").loads((pasta / "siglas.manifest.json").read_text("utf-8"))
    assert manifesto["diario"]["decisoes"] == 1 and manifesto["semente"]["sha256"]
    anteriores = Path(rel["pasta_anteriores"])
    assert (anteriores / "siglas.csv").read_bytes() == antes
    registo = list(csv.DictReader((pasta / "decisoes_siglas.csv").open(encoding="utf-8-sig"), delimiter=";"))
    assert [(r["nome"], r["sigla"], r["id_entidade"], r["resultado"], r["responsavel"], r["id_indicado"])
            for r in registo] == [("Associação Pendente", "AP-NOVA", "DGERT-5.1", "aprovada", "Equipa", "")]
    # Só fica pendente o que não foi aprovado.
    assert [linha["nome"] for linha in siglas_decisoes.ler_pendentes(tmp_path)] == ["Sindicato X"]


def test_aprovar_tudo_apaga_o_ficheiro_de_pendentes_e_acrescenta_ao_registo(tmp_path):
    semente = _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AP-NOVA")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-02", semente=semente)
    assert not siglas_decisoes.ficheiro_pendentes(tmp_path).exists()
    _pendente(tmp_path, "Sindicato X", "SX-NOVO")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-03", semente=semente)
    registo = (siglas_decisoes.vocabularios(tmp_path) / "decisoes_siglas.csv").read_text("utf-8-sig")
    assert registo.count("data;responsavel") == 1 and "AP-NOVA" in registo and "SX-NOVO" in registo


def test_sem_aprovadas_nada_muda(tmp_path):
    semente = _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AP-NOVA")
    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, siglas_decisoes.ler_pendentes(tmp_path), semente=semente)
    assert rel["aplicadas"] == [] and rel["pasta_anteriores"] is None
    assert not (siglas_decisoes.vocabularios(tmp_path) / "siglas.csv").exists()
    assert len(siglas_decisoes.ler_pendentes(tmp_path)) == 1


def test_primeira_aprovacao_usa_a_semente_da_aplicacao(tmp_path):
    _pendente(tmp_path, "Nome que não existe em lado nenhum, Lda", "NQNE")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-02")
    pasta = siglas_decisoes.vocabularios(tmp_path)
    assert rel["aplicadas"] == ["Nome que não existe em lado nenhum, Lda"]
    assert (pasta / "lista_siglas_efectiva.csv").stat().st_size > 1_000_000
    assert not (pasta / "lista_siglas_global.csv").exists()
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
    semente = _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "AÇO")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    with pytest.raises(ValueError, match="Associação Pendente"):
        siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, semente=semente)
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


def _aprovar(workspace, nome, sigla, hoje, semente, id_entidade=""):
    _pendente(workspace, nome, sigla, id_entidade=id_entidade)
    linhas = siglas_decisoes.ler_pendentes(workspace)
    for linha in linhas:
        if linha["nome"] == nome:
            linha["decisao"] = "aprovar"
    return siglas_decisoes.aplicar_na_pasta(workspace, linhas, hoje=hoje, semente=semente)


def test_semente_nova_volta_a_aplicar_o_diario(tmp_path):
    semente = _lista(tmp_path)
    _aprovar(tmp_path, "Associação Pendente", "AP-NOVA", "2026-12-02", semente)
    assert siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente) is None
    nova = _lista(tmp_path, "NE;Nova Entidade;Organização (DGERT);X;Activa;5.9;VERDADEIRO;DGERT-5.9;"
                  "empregadores;;;;;2026-12-05;;;;", nome="semente2.csv")

    rel = siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)

    assert rel["motivo"] == "semente nova" and rel["pasta_anteriores"]
    tabela = nomeacao.carregar_siglas(siglas_decisoes.vocabularios(tmp_path) / "siglas.csv")
    assert nomeacao.sigla("Associação Pendente", tabela) == ("APNOVA", None)
    assert nomeacao.sigla("Nova Entidade", tabela) == ("NE", None)


def test_regerar_do_diario_da_o_mesmo_que_aplicar_na_hora(tmp_path):
    semente = _lista(tmp_path)
    _aprovar(tmp_path, "Associação Pendente", "AP-NOVA", "2026-12-02", semente)
    _aprovar(tmp_path, "Sindicato X", "SX-NOVO", "2026-12-03", semente)
    _aprovar(tmp_path, "Outro Nome, Lda", "SX-NOVO", "2026-12-03", semente)
    pasta = siglas_decisoes.vocabularios(tmp_path)
    na_hora = {n: (pasta / n).read_bytes() for n in ("siglas.csv", "lista_siglas_efectiva.csv")}
    for nome in siglas_decisoes.DERIVADOS:
        (pasta / nome).unlink()

    assert siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente)["motivo"] == "derivados em falta"
    assert {n: (pasta / n).read_bytes() for n in na_hora} == na_hora


def test_siglas_csv_editado_a_mao_ou_de_versao_anterior_e_regerado(tmp_path):
    semente = _lista(tmp_path)
    pasta = siglas_decisoes.vocabularios(tmp_path)
    pasta.mkdir(parents=True)
    (pasta / "siglas.csv").write_text("Associação Pendente;MAO\n", encoding="utf-8")
    rel = siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente)
    assert rel["motivo"] == "derivados em falta"
    assert (Path(rel["pasta_anteriores"]) / "siglas.csv").read_text("utf-8") == "Associação Pendente;MAO\n"
    with (pasta / "siglas.csv").open("a", encoding="utf-8") as f:
        f.write("Associação Pendente;MAO;;;documentada;;;;\n")
    assert siglas_decisoes.desactualizada(tmp_path, semente=semente) == "siglas.csv alterado à mão"
    assert siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente)
    assert "MAO" not in (pasta / "siglas.csv").read_text("utf-8")


def test_inicializar_gera_as_siglas_da_pasta_sem_copiar_a_lista(tmp_path):
    from crl_markdown.workspace import initialize
    frases = []
    initialize(tmp_path, relatar=frases.append)
    pasta = siglas_decisoes.vocabularios(tmp_path)
    assert not (pasta / "lista_siglas_global.csv").exists()
    assert all((pasta / nome).is_file() for nome in siglas_decisoes.DERIVADOS)
    assert frases and "derivados em falta" in frases[0]
    initialize(tmp_path, relatar=frases.append)
    assert len(frases) == 1  # em dia: não regera


def test_diario_integrado_na_semente_pelo_script(tmp_path):
    semente = _lista(tmp_path)
    _aprovar(tmp_path, "Associação Pendente", "AP-NOVA", "2026-12-02", semente)
    modulo = _script()
    diario = siglas_decisoes.vocabularios(tmp_path) / "decisoes_siglas.csv"
    assert modulo.main(["--lista", str(semente), "--diario", str(diario)]) == 0
    assert "AP-NOVA;Associação Pendente" in semente.read_text("utf-8")
    # Com o diário já na semente, voltar a aplicá-lo não muda a lista.
    assert siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente)["motivo"] == "semente nova"
    assert (siglas_decisoes.vocabularios(tmp_path) / "lista_siglas_efectiva.csv").read_bytes() == \
        semente.read_bytes()


def _script():
    import importlib.util
    spec = importlib.util.spec_from_file_location("acrescentar", RAIZ / "scripts/acrescentar_siglas.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


ROTULO_PARTILHADO = (
    "AA;Entidade A;Organização (DGERT);X;Activa;7.1;VERDADEIRO;DGERT-7.1;empregadores;;Rotulo R;;;2026-11-25;;;;",
    "BB;Entidade B;Organização (DGERT);X;Activa;7.2;VERDADEIRO;DGERT-7.2;empregadores;;;;;2026-11-25;;;;",
    "CC;Entidade C;Organização (DGERT);X;Activa;7.3;VERDADEIRO;DGERT-7.3;empregadores;;;;;2026-11-25;;;;",
)


def test_duas_decisoes_no_mesmo_dia_sobre_o_mesmo_rotulo_dao_o_mesmo_resultado(tmp_path):
    """Revisão da PR 36: R passa de A para B e depois para C, no mesmo dia, em duas aprovações."""
    semente = _lista(tmp_path, *ROTULO_PARTILHADO)
    _aprovar(tmp_path, "Rotulo R", "BB", "2026-12-02", semente)
    _aprovar(tmp_path, "Rotulo R", "CC", "2026-12-02", semente)
    pasta = siglas_decisoes.vocabularios(tmp_path)
    na_hora = (pasta / "lista_siglas_efectiva.csv").read_bytes()
    tabela = nomeacao.carregar_siglas(pasta / "siglas.csv")
    assert nomeacao.sigla("Rotulo R", tabela) == ("CC", None)

    (pasta / "siglas.csv").unlink()
    siglas_decisoes.sincronizar_pasta(tmp_path, semente=semente)
    assert (pasta / "lista_siglas_efectiva.csv").read_bytes() == na_hora
    assert nomeacao.sigla("Rotulo R", nomeacao.carregar_siglas(pasta / "siglas.csv")) == ("CC", None)

    # Integrar o mesmo diário duas vezes na semente: a segunda não muda nada.
    modulo = _script()
    assert modulo.main(["--lista", str(semente), "--diario", str(pasta / "decisoes_siglas.csv")]) == 0
    primeira = semente.read_bytes()
    assert modulo.main(["--lista", str(semente), "--diario", str(pasta / "decisoes_siglas.csv")]) == 0
    assert semente.read_bytes() == primeira
    assert semente.read_bytes() == na_hora


def test_decisao_que_a_semente_nova_ja_nao_deixa_aplicar_e_avisada(tmp_path, capsys):
    """Revisão da PR 36: NOVA aprovada; a semente nova dá NOVA a duas entidades."""
    semente = _lista(tmp_path)
    _aprovar(tmp_path, "Associação Pendente", "NOVA", "2026-12-02", semente)
    nova = _lista(tmp_path,
                  "NOVA;Outra Um;Organização (DGERT);X;Activa;8.1;VERDADEIRO;DGERT-8.1;empregadores;;;;;2026-12-05;;;;",
                  "NOVA;Outra Dois;Organização (DGERT);X;Activa;8.2;VERDADEIRO;DGERT-8.2;empregadores;;;;;2026-12-05;;;;",
                  nome="semente2.csv")

    rel = siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)

    assert [(p["data"], p["nome"], p["sigla"]) for p in rel["nao_reaplicadas"]] == [
        ("2026-12-02", "Associação Pendente", "NOVA")]
    por_resolver = siglas_decisoes.decisoes_por_resolver(tmp_path)
    assert [p["nome"] for p in por_resolver] == ["Associação Pendente"]
    aviso = siglas_decisoes.texto_por_resolver(por_resolver)
    assert "Associação Pendente = NOVA" in aviso and "Aprovar siglas pendentes" in aviso
    # Fica em dia, mas o aviso mantém-se no manifesto até nova decisão.
    assert siglas_decisoes.desactualizada(tmp_path, semente=nova) == ""
    tabela = nomeacao.carregar_siglas(siglas_decisoes.vocabularios(tmp_path) / "siglas.csv")
    assert nomeacao.origem_sigla("Associação Pendente", tabela)[1] == "por_confirmar"

    # O script de integração distingue o caso e não diz que correu tudo bem.
    diario = siglas_decisoes.vocabularios(tmp_path) / "decisoes_siglas.csv"
    capsys.readouterr()
    assert _script().main(["--lista", str(nova), "--diario", str(diario)]) == 2
    saida = capsys.readouterr().out
    assert "POR RESOLVER: NOVA para «Associação Pendente»" in saida
    assert "sem decisões por resolver" not in saida


def test_inicializar_repete_o_aviso_das_decisoes_por_resolver(tmp_path, monkeypatch):
    from crl_markdown.workspace import initialize
    semente = _lista(tmp_path)
    monkeypatch.setattr(siglas_decisoes, "SEMENTE", semente)
    _aprovar(tmp_path, "Associação Pendente", "NOVA", "2026-12-02", semente)
    nova = _lista(tmp_path,
                  "NOVA;Outra Um;Organização (DGERT);X;Activa;8.1;VERDADEIRO;DGERT-8.1;empregadores;;;;;2026-12-05;;;;",
                  "NOVA;Outra Dois;Organização (DGERT);X;Activa;8.2;VERDADEIRO;DGERT-8.2;empregadores;;;;;2026-12-05;;;;",
                  nome="semente2.csv")
    monkeypatch.setattr(siglas_decisoes, "SEMENTE", nova)
    frases = []
    initialize(tmp_path, relatar=frases.append)
    assert "semente nova" in frases[0] and "Associação Pendente = NOVA" in frases[1]
    frases.clear()
    initialize(tmp_path, relatar=frases.append)
    assert len(frases) == 1 and "Associação Pendente = NOVA" in frases[0]


SEMENTE_EM_CONFLITO = (
    "NOVA;Outra Um;Organização (DGERT);X;Activa;8.1;VERDADEIRO;DGERT-8.1;empregadores;;;;;2026-12-05;;;;",
    "NOVA;Outra Dois;Organização (DGERT);X;Activa;8.2;VERDADEIRO;DGERT-8.2;empregadores;;;;;2026-12-05;;;;",
)


def _conflito_depois_de_aprovar_tudo(tmp_path):
    """Aprova a única pendência (o CSV desaparece) e depois chega uma semente em conflito."""
    semente = _lista(tmp_path)
    _pendente(tmp_path, "Associação Pendente", "NOVA", "D1 D2", id_entidade="DGERT-5.1")
    linhas = siglas_decisoes.ler_pendentes(tmp_path)
    linhas[0]["decisao"] = "aprovar"
    siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-02", semente=semente)
    assert not siglas_decisoes.ficheiro_pendentes(tmp_path).exists()
    nova = _lista(tmp_path, *SEMENTE_EM_CONFLITO, nome="semente2.csv")
    siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)
    return nova


def test_janela_recebe_as_decisoes_por_resolver_sem_nova_recolha(tmp_path, monkeypatch):
    """Revisão da PR 36: todas as pendências aprovadas antes de a semente mudar."""
    _conflito_depois_de_aprovar_tudo(tmp_path)
    linhas = siglas_decisoes.linhas_para_decidir(tmp_path)
    assert [(x["nome"], x["sigla"], x["id_entidade"], x["documentos"], x["decisao"]) for x in linhas] == [
        ("Associação Pendente", "NOVA", "DGERT-5.1", "D1 D2", "")]
    assert "deixou de se aplicar" in linhas[0]["atencao"]

    siglas_app = pytest.importorskip("crl_markdown.siglas_app")
    abertas = []
    monkeypatch.setattr(siglas_app, "SiglasWindow", lambda *a: abertas.append(a) or "janela")
    assert siglas_app.open_siglas_window(None, tmp_path) == "janela" and abertas


def test_correcao_tira_a_decisao_antiga_das_pendencias(tmp_path):
    """Revisão da PR 36: NOVA deixa de se aplicar; a equipa aprova RESOLVIDA."""
    nova = _conflito_depois_de_aprovar_tudo(tmp_path)
    linhas = siglas_decisoes.linhas_para_decidir(tmp_path)
    linhas[0].update(sigla="RESOLVIDA", decisao="aprovar")

    rel = siglas_decisoes.aplicar_na_pasta(tmp_path, linhas, hoje="2026-12-06", semente=nova)

    pasta = siglas_decisoes.vocabularios(tmp_path)
    assert rel["aplicadas"] == ["Associação Pendente"] and rel["nao_reaplicadas"] == []
    assert siglas_decisoes.decisoes_por_resolver(tmp_path) == []
    assert siglas_decisoes.linhas_para_decidir(tmp_path) == []
    assert nomeacao.sigla("Associação Pendente", nomeacao.carregar_siglas(pasta / "siglas.csv")) == ("RESOLVIDA", None)
    na_hora = (pasta / "lista_siglas_efectiva.csv").read_bytes()

    # Regerar a partir do diário dá o mesmo, sem a pendência antiga.
    (pasta / "siglas.csv").unlink()
    rel = siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)
    assert rel["nao_reaplicadas"] == [] and siglas_decisoes.decisoes_por_resolver(tmp_path) == []
    assert (pasta / "lista_siglas_efectiva.csv").read_bytes() == na_hora

    # Integrar o diário corrigido na semente termina bem.
    assert _script().main(["--lista", str(nova), "--diario", str(pasta / "decisoes_siglas.csv")]) == 0


def test_rotulo_e_nome_canonico_da_mesma_entidade_fecham_a_mesma_pendencia(tmp_path):
    """Revisão da PR 36: NOVA aprovada pelo rótulo APEND; correcção pelo nome canónico e ID."""
    com_rotulo = ("AP;Associação Pendente;Organização (DGERT);X;Activa;5.1;VERDADEIRO;DGERT-5.1;empregadores;;"
                  "APEND;;sigla fora do padrão;2026-11-25;;;;")
    semente = tmp_path / "semente.csv"
    semente.write_text("\n".join((";".join(nomeacao.COLUNAS_LISTA_GLOBAL), com_rotulo)) + "\n", encoding="utf-8")
    _aprovar(tmp_path, "APEND", "NOVA", "2026-12-02", semente)
    nova = tmp_path / "semente2.csv"
    nova.write_text("\n".join((";".join(nomeacao.COLUNAS_LISTA_GLOBAL), com_rotulo, *SEMENTE_EM_CONFLITO)) + "\n",
                    encoding="utf-8")
    siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)
    [aberta] = siglas_decisoes.decisoes_por_resolver(tmp_path)
    assert (aberta["nome"], aberta["id_entidade"]) == ("APEND", "DGERT-5.1")

    _aprovar(tmp_path, "Associação Pendente", "RESOLVIDA", "2026-12-06", nova, id_entidade="DGERT-5.1")

    pasta = siglas_decisoes.vocabularios(tmp_path)
    tabela = nomeacao.carregar_siglas(pasta / "siglas.csv")
    assert nomeacao.sigla("APEND", tabela) == nomeacao.sigla("Associação Pendente", tabela) == ("RESOLVIDA", None)
    assert siglas_decisoes.decisoes_por_resolver(tmp_path) == []
    (pasta / "siglas.csv").unlink()
    assert siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)["nao_reaplicadas"] == []
    assert _script().main(["--lista", str(nova), "--diario", str(pasta / "decisoes_siglas.csv")]) == 0


def test_homonimas_com_ids_diferentes_tem_pendencias_separadas(tmp_path):
    """Revisão da PR 36: corrigir DGERT-9.2 não fecha a pendência de DGERT-9.1."""
    gemeas = ("G1;Associação Gémea;Organização (DGERT);X;Activa;9.1;VERDADEIRO;DGERT-9.1;empregadores;;;;"
              "por rever;2026-11-25;;;;",
              "G2;Associação Gémea;Organização (DGERT);X;Activa;9.2;VERDADEIRO;DGERT-9.2;empregadores;;;;"
              "por rever;2026-11-25;;;;")
    semente = _lista(tmp_path, *gemeas)
    _aprovar(tmp_path, "Associação Gémea", "NOVA", "2026-12-02", semente, id_entidade="DGERT-9.1")
    nova = _lista(tmp_path, *gemeas, *SEMENTE_EM_CONFLITO, nome="semente2.csv")
    siglas_decisoes.sincronizar_pasta(tmp_path, semente=nova)
    assert [a["id_entidade"] for a in siglas_decisoes.decisoes_por_resolver(tmp_path)] == ["DGERT-9.1"]

    _aprovar(tmp_path, "Associação Gémea", "OUTRA", "2026-12-06", nova, id_entidade="DGERT-9.2")

    assert [a["id_entidade"] for a in siglas_decisoes.decisoes_por_resolver(tmp_path)] == ["DGERT-9.1"]
    efectiva = {linha["id_entidade"]: linha for linha in siglas_lista.ler_lista(
        siglas_decisoes.vocabularios(tmp_path) / "lista_siglas_efectiva.csv")}
    assert efectiva["DGERT-9.1"]["sigla"] == "G1" and efectiva["DGERT-9.1"]["revisao"] == "por rever"
    assert efectiva["DGERT-9.2"]["sigla"] == "OUTRA"


@pytest.mark.skipif(__import__("os").environ.get("CRL_TEST_TK") != "1",
                    reason="Ensaio Tk explícito numa sessão gráfica")
def test_janela_aprova_corrige_e_aplica(tmp_path, monkeypatch):
    from tkinter import messagebox

    from crl_markdown import settings, siglas_app
    from tests.conftest import tk_root

    monkeypatch.setattr(siglas_decisoes, "SEMENTE", _lista(tmp_path))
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

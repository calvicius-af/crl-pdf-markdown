"""Fim da organização: documentos por siglas pendentes remetem para a ação certa (#79)."""
from crl_markdown.naming import resumo_pendentes


def test_documentos_por_siglas_pendentes_remetem_para_aprovar_siglas():
    resultados = [
        {"chave": "1", "estado": "nomeado", "motivo": ""},
        {"chave": "2", "estado": "por_confirmar",
         "motivo": "sigla de «Associação X» pendente ou ambígua no vocabulário — confirmar"},
        {"chave": "3", "estado": "por_confirmar",
         "motivo": "Dois PDFs diferentes têm o mesmo nome no lote; reveja o índice."},
    ]
    linhas = resumo_pendentes(resultados)
    assert any("1 documento(s) por siglas pendentes" in linha
               and "«Aprovar siglas pendentes…»" in linha for linha in linhas)
    assert any(linha.startswith("Por confirmar 3:") for linha in linhas)


def test_sem_pendentes_nao_ha_mensagem():
    assert resumo_pendentes([{"chave": "1", "estado": "nomeado", "motivo": ""}]) == []

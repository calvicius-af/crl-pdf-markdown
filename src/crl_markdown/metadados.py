"""Ficheiro de metadados para a biblioteca SharePoint.

Escreve `0_gestao/catalogo/metadados_sharepoint.xlsx`, com uma tabela Excel
`IRCT` e uma linha por documento nomeado. Um fluxo Power Automate lê a tabela
e atualiza as colunas de cada ficheiro, ligando-os pela chave do ficheiro (os
cinco primeiros campos do nome no esquema crl2026). Ver
docs/README_Organizacao_pastas_sharepoint.md, secções 2.2 e 2.3.
"""

import tempfile
from pathlib import Path

from . import nomeacao
from .caminhos import like, longpath, replace_file

FICHEIRO = Path("0_gestao/catalogo/metadados_sharepoint.xlsx")
TABELA = "IRCT"
AMBITO_POR_EXTENSO = {"PRI": "Privado", "SPE": "SPE", "APU": "Administração Pública"}
FAMILIA_POR_EXTENSO = {"convencao": "convenção", "extensao": "extensão", "adesao": "adesão",
                       "cessacao": "cessação", "acordao": "acórdão", "aviso": "aviso"}
COLUNAS = (
    "Chave do ficheiro", "Nome", "Obra", "Versão", "Versão abrangida", "Âmbito", "Família",
    "Tipo de documento", "Texto completo ou parcial", "Ano", "N.º BTE", "Data BTE", "SEQ",
    "Código IRCT", "Título", "Outorgantes", "Setores", "CAE", "Altera ou abrange",
    "Ligação ao PDF original",
)


def chave_ficheiro(nome: str) -> str:
    """Os cinco primeiros campos de um nome crl2026; vazio nos outros esquemas."""
    if nomeacao.esquema_do_nome(nome) != "crl2026":
        return ""
    return "_".join(nome.split("_")[:5])


def linha(entrada: dict, nome: str, ambito: str, versao: str = "") -> dict:
    """Uma linha da tabela IRCT. `versao` é a chave da versão (secção 4.7),
    calculada sobre o lote para desambiguar versões do mesmo dia."""
    partes = nome.split("_")
    crl = nomeacao.esquema_do_nome(nome) == "crl2026"
    abrangida = partes[6] if crl and len(partes) == 8 else ""
    data = entrada.get("data_bte") or ""
    if hasattr(data, "date"):
        data = data.date()
    return {
        "Chave do ficheiro": chave_ficheiro(nome),
        "Nome": nome,
        "Obra": partes[5] if crl else "",
        "Versão": versao,
        "Versão abrangida": abrangida,
        "Âmbito": AMBITO_POR_EXTENSO.get(ambito, ambito or ""),
        "Família": FAMILIA_POR_EXTENSO.get(nomeacao._familia(entrada), ""),
        "Tipo de documento": entrada.get("tipo_documental") or entrada.get("tipo") or "",
        "Texto completo ou parcial": nomeacao.completa_ou_parcial(entrada),
        "Ano": entrada.get("ano") or "",
        "N.º BTE": entrada.get("num_bte") or "",
        "Data BTE": str(data)[:10],
        "SEQ": nomeacao.sequencial_bte(entrada) or "",
        "Código IRCT": entrada.get("cod_irct") or "",
        "Título": entrada.get("titulo") or "",
        "Outorgantes": entrada.get("outorgantes") or "",
        "Setores": entrada.get("sectores") or "",
        "CAE": entrada.get("cae") or "",
        "Altera ou abrange": entrada.get("altera") or "",
        "Ligação ao PDF original": entrada.get("url") or "",
    }


def escrever(caminho: Path, linhas: list[dict]) -> Path:
    """Escreve o XLSX de forma atómica, com as linhas numa tabela Excel."""
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    pedido = Path(caminho)
    caminho = longpath(pedido)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    livro = Workbook()
    folha = livro.active
    folha.title = TABELA
    folha.append(list(COLUNAS))
    for valores in sorted(linhas, key=lambda r: r["Nome"]):
        folha.append([valores.get(coluna, "") for coluna in COLUNAS])
    for linha_folha in folha.iter_rows(min_row=2):
        for celula in linha_folha:
            if isinstance(celula.value, str) and celula.value.startswith("="):
                celula.data_type = "s"  # texto do índice, nunca fórmula
    if linhas:
        ref = f"A1:{get_column_letter(len(COLUNAS))}{len(linhas) + 1}"
        tabela = Table(displayName=TABELA, ref=ref)
        tabela.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        folha.add_table(tabela)
    folha.freeze_panes = "A2"
    with tempfile.NamedTemporaryFile(suffix=".xlsx", dir=caminho.parent, delete=False) as handle:
        temporario = Path(handle.name)
    try:
        livro.save(temporario)
        replace_file(temporario, caminho)
    finally:
        temporario.unlink(missing_ok=True)
    return like(caminho, pedido)


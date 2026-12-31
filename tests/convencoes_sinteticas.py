"""Uma pasta RNC pequena, com PDF e extrações reais da aplicação, sem modelos.

O conversor substitui só a leitura do Docling: devolve, para cada PDF, as linhas com que
ele foi escrito. A preparação, a auditoria, os relatórios e as páginas são os da aplicação.
"""

from types import SimpleNamespace

from docling_core.types.doc import DocItemLabel, DoclingDocument, Size, TableCell, TableData

from crl_markdown.pipeline import Options, run
from crl_markdown.recolha import Registo, sha256_ficheiro
from crl_markdown.workspace import initialize
from tests.pdf_sintetico import escrever_pdf, pagina_bte

NOME = "2026_01_P_C_041_027204_ACAP-SINDEL"
OUTRA = "2026_02_P_C_052_019001_ANIVEC-FESETE"
EQUIPA = "041_BTE_01_2026_ACAP_SINDEL"
LINHAS_POR_PAGINA = 30


class Convencao:
    """Linhas de texto e tabelas (listas de listas), com a primeira página no BTE."""

    def __init__(self, partes, pagina=101, fundidas=False, **mobiliario):
        self.partes, self.pagina, self.fundidas, self.mobiliario = partes, pagina, fundidas, mobiliario

    def escrever(self, caminho):
        linhas = []
        for parte in self.partes:
            linhas += [parte] if isinstance(parte, str) else [" ".join(linha) for linha in parte]
        folhas = [linhas[i:i + LINHAS_POR_PAGINA] for i in range(0, len(linhas), LINHAS_POR_PAGINA)]
        caminho.parent.mkdir(parents=True, exist_ok=True)
        escrever_pdf(caminho, [pagina_bte(self.pagina + n, folha, **self.mobiliario) for n, folha in enumerate(folhas)])
        return caminho

    def docling(self):
        documento = DoclingDocument(name="sintetico")
        documento.add_page(page_no=1, size=Size(width=595, height=842))
        for parte in self.partes:
            if isinstance(parte, str):
                documento.add_text(label=DocItemLabel.TEXT, text=parte)
                continue
            celulas = [TableCell(text=texto, start_row_offset_idx=i, end_row_offset_idx=i + 1, start_col_offset_idx=j,
                                 end_col_offset_idx=j + 1, col_span=2 if self.fundidas and i == j == 0 else 1)
                       for i, linha in enumerate(parte) for j, texto in enumerate(linha)]
            documento.add_table(TableData(table_cells=celulas, num_rows=len(parte), num_cols=len(parte[0])))
        return documento


class Mesa:
    """A pasta de trabalho e o conversor que conhece os PDF que lá se escreveram."""

    def __init__(self, pasta):
        self.root = initialize(pasta / "RNC_Dados_2026")
        self.conhecidos, self.convertidos, self.entradas = {}, [], {}
        self.conversor = SimpleNamespace(docling_version="ensaio", convert=self._converter)

    def _converter(self, pdf):
        self.convertidos.append(pdf.name)
        return SimpleNamespace(status="success", document=self.conhecidos[sha256_ficheiro(pdf)].docling())

    def pdf(self, caminho, convencao):
        convencao.escrever(caminho)
        self.conhecidos[sha256_ficheiro(caminho)] = convencao
        return caminho

    def atual(self, convencao, nome=NOME, numero=41, titulo="Contrato coletivo entre a ACAP e o SINDEL",
              sufixo=" - Revisão global."):
        pdf = self.pdf(self.root / "1_fontes/irct/convencoes" / (nome + ".pdf"), convencao)
        bte = int(nome[5:7])
        self.entradas[f"2026/{bte}/{numero}"] = {
            "chave": f"2026/{bte}/{numero}", "ano": 2026, "num_bte": bte, "id_dgert": f"{numero}/2026", "tipo": "CCT",
            "familia": "convencao", "cod_irct": "27204", "titulo": titulo + sufixo,
            "altera": "CCT.20231229.511/2023",
            "nomeacao": {"estado": "nomeado", "nome": nome, "caminho": str(pdf), "sha256": sha256_ficheiro(pdf)}}
        Registo(self.root / "0_gestao/catalogo/registo_bte.jsonl", self.entradas).guardar()
        return pdf

    def converter_ano(self):
        return run(self.root / "1_fontes/irct/convencoes", self.root / "2_processamento/texto", Options(),
                   converter=self.conversor, progress=lambda _: None)

    def pasta(self, nome=NOME):
        return self.root / "3_analise/comparacoes" / nome

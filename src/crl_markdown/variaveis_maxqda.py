"""Variáveis de documento para o MAXQDA (spec #47, ADR-0024).

Gera, a partir das entradas do índice já preparadas e do nome `crl2026`
atribuído na nomeação, um XLSX por tipologia, pronto a importar no MAXQDA 27
em Variáveis, Importar variáveis de documento. Cada XLSX tem três folhas:

1. `Variaveis`: grupo e nome do documento, seguidos das variáveis;
2. `Revisao`: o que as regras não resolvem, com o motivo, em vez de adivinhar;
3. `Proveniencia`: a origem de cada valor escrito.

Nesta versão só existe a tipologia A (convenções, incluindo retificações e
deliberações), com as variáveis de identificação (issue #48). As restantes
variáveis e tipologias chegam nos tickets #49 a #53.
"""

import re
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from . import nomeacao, tipologias
from .caminhos import like, longpath
from .recolha import sem_acentos

PASTA = Path("2_processamento/maxqda")
FICHEIROS = {"A": "variaveis_maxqda_A_convencoes.xlsx"}
GRUPOS = {"A": "Convencoes"}  # o grupo leva o ano: Convencoes_2026
COLUNAS = {
    "A": ("Grupo do documento", "Nome do documento", "Num_BTE", "Data_pub", "Ano_pub",
          "IDDocumento", "TipoSubTipoDoc", "Tipo_conv", "CodigoGEPDGERT", "Doc_base"),
}
COLUNAS_REVISAO = ("Tipologia", "Grupo do documento", "Nome do documento", "IDDocumento",
                   "Variável", "Motivo")
COLUNAS_PROVENIENCIA = ("Tipologia", "Grupo do documento", "Nome do documento", "IDDocumento",
                        "Variável", "Valor", "Origem")

# Tipo publicado no índice (primeiro segmento) → Tipo_conv da folha `Listas`.
TIPO_CONV_CONVENCOES = {"CCT": "CC", "AE": "AE", "ACT": "AC", "ACEP": "ACEP", "ACCE": "ACC",
                        "ACC": "ACC"}
RE_ID_DOCUMENTO = re.compile(r"\s*(\d+)\s*/\s*(\d{4})\s*")
ANOS_VALIDOS = range(1900, 2101)
# Acordos da Administração Pública: publicados no Diário da República, sem ID do BTE.
RE_REF_DR = re.compile(r"Di[áa]rio da Rep[úu]blica|Acordo Colec?tivo de Trabalho n\.?\s*º", re.IGNORECASE)


@dataclass
class Resultado:
    """Linhas por tipologia, linhas de revisão e proveniência de cada valor."""
    linhas: dict[str, list[dict]] = field(default_factory=dict)
    revisao: list[dict] = field(default_factory=list)
    proveniencia: list[dict] = field(default_factory=list)


def tipologia(entrada: dict) -> str:
    """A tipologia MAXQDA segue o tipo publicado no índice; vazio fora das tratadas.

    Um aviso de alteração de um ACEP é convenção na nomeação, mas foi publicado
    como `AVISO` e pertence à tipologia D (ADR-0024, decisão 8)."""
    tipo = nomeacao.tipo_normalizado(entrada.get("tipo"))
    if tipo.split("-")[0] in TIPO_CONV_CONVENCOES:
        return "A"
    return ""


def _grupo(tip: str, entrada: dict) -> str:
    return f"{GRUPOS[tip]}_{_ano(entrada)[0] or ''}".rstrip("_")


def _data(entrada: dict) -> tuple[date | None, str]:
    """`(data, motivo de revisão)`; uma data inválida não interrompe o lote."""
    valor = entrada.get("data_bte")
    if isinstance(valor, datetime):
        return valor.date(), ""
    if isinstance(valor, date):
        return valor, ""
    texto = str(valor or "").strip()
    if not texto:
        return None, "índice sem data do BTE"
    partes = None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", texto)
    if m:
        partes = (int(m[1]), int(m[2]), int(m[3]))
    m = m or re.match(r"(\d{2})/(\d{2})/(\d{4})", texto)
    if m and partes is None:
        partes = (int(m[3]), int(m[2]), int(m[1]))
    try:
        if partes and partes[0] in ANOS_VALIDOS:
            return date(*partes), ""
    except ValueError:
        pass
    return None, f"data do BTE inválida no índice ({texto})"


def _ano(entrada: dict) -> tuple[int | None, str]:
    """`(ano, origem)`: o ano da data do BTE ou, sem data válida, o ano do índice."""
    publicada = _data(entrada)[0]
    if publicada:
        return publicada.year, "índice (ano da data do BTE)"
    ano = _positivo(entrada.get("ano"))
    if ano not in ANOS_VALIDOS:
        return None, ""
    return ano, "índice (ano do registo, sem data do BTE)"


def _positivo(valor) -> int | None:
    """Inteiro maior do que zero, ou `None`."""
    if isinstance(valor, bool):
        return None
    try:
        numero = int(str(valor).strip()) if not isinstance(valor, int) else valor
    except (TypeError, ValueError):
        return None
    return numero if numero > 0 else None


def _id_documento(valor) -> str | None:
    """`49/2026`: SEQ maior do que zero e ano plausível, como na nomeação."""
    m = RE_ID_DOCUMENTO.fullmatch(str(valor or ""))
    if not m or int(m[1]) == 0 or int(m[2]) not in ANOS_VALIDOS:
        return None
    return f"{int(m[1])}/{m[2]}"


def _texto(valor) -> str | None:
    texto = str(valor or "").strip()
    return texto or None


def _regra_acep(entrada: dict) -> str:
    """A regra que reconheceu o ACEP; vazio se não for ACEP.

    Vale a regra que a tipologia documental aplicou; sem ela, a mesma expressão
    do título que a tipologia usa (`tipologias.RE_ACEP_TITULO`)."""
    if entrada.get("tipo_acordo_base") == "ACEP":
        regra = entrada.get("regra_tipologia") or "tipo_acordo_base"
        return f"regra: tipologia documental ({regra})"
    if tipologias.RE_ACEP_TITULO.search(sem_acentos(entrada.get("titulo") or "").lower()):
        return "regra: acordo coletivo de empregador público no título"
    return ""


def _e_acep(entrada: dict) -> bool:
    return bool(_regra_acep(entrada))


def _tipo_conv(entrada: dict) -> tuple[str | None, str]:
    """Tabela 3.1 de `tipologia-e-exemplos.md`: prefixo do tipo, ACEP pelo título."""
    prefixo = nomeacao.tipo_normalizado(entrada.get("tipo")).split("-")[0]
    regra_acep = _regra_acep(entrada)
    if prefixo in {"ACT", "ACEP"} and regra_acep:
        return "ACEP", regra_acep
    if entrada.get("tipo_acordo_base") == "ACCE":
        return "ACC", "regra: acordo coletivo de carreira"
    valor = TIPO_CONV_CONVENCOES.get(prefixo)
    return valor, f"regra: prefixo {prefixo} do tipo publicado"


def _codigo(entrada: dict) -> tuple[str | None, str, str]:
    """`(valor, origem, motivo de revisão)` do código DGERT da convenção de base."""
    if entrada.get("cod_irct_base"):
        bruto, origem = entrada["cod_irct_base"], "índice (convenção de base, " + (
            entrada.get("cod_irct_base_origem") or "CodigoGEPDGERT") + ")"
    else:
        bruto, origem = entrada.get("cod_irct"), "índice (CodigoGEPDGERT)"
    codigos = [c for c in re.split(r"[;,\s]+", str(bruto or "").strip()) if c]
    if len(codigos) == 1 and re.fullmatch(r"\d+", codigos[0]) and int(codigos[0]):
        return codigos[0], origem, ""
    if not codigos:
        if _e_acep(entrada):
            return None, "", ""  # ACEP sem código DGERT: vazio (ADR-0024, decisão 9)
        return None, "", "índice sem CodigoGEPDGERT numa convenção que não é ACEP"
    return None, "", f"código DGERT ambíguo ou inválido no índice ({bruto})"


def _doc_base(entrada: dict) -> tuple[str | None, str, str]:
    """`(valor, origem, motivo de revisão)` do ID da publicação alterada ou retificada."""
    altera = str(entrada.get("altera") or "").strip()
    if not altera:
        return None, "", ""
    refs = nomeacao.referencias_dgcp(altera)  # a mesma leitura da nomeação
    if refs:
        seq, ano = refs[0]
        origem = "índice (DocAlteradosPorEste)"
        if len(refs) > 1:
            origem += f", a mais recente de {len(refs)} referências"
        return f"{seq}/{ano}", origem, ""
    if RE_REF_DR.search(altera):
        return None, "", ""  # documento alterado publicado no Diário da República, sem ID do BTE
    return None, "", f"DocAlteradosPorEste sem referência do BTE ({altera})"


def _linha_a(entrada: dict, nome: str, grupo: str):
    tipo_conv, origem_tipo = _tipo_conv(entrada)
    codigo, origem_codigo, motivo_codigo = _codigo(entrada)
    doc_base, origem_doc, motivo_doc = _doc_base(entrada)
    data_pub, motivo_data = _data(entrada)
    ano_pub, origem_ano = _ano(entrada)
    num_bte = _positivo(entrada.get("num_bte"))
    ident = _id_documento(entrada.get("id_dgert"))
    valores = {
        "Grupo do documento": (grupo, "regra: tipologia A e ano de publicação"),
        "Nome do documento": (nome, "nomeação (nome crl2026 atribuído)"),
        "Num_BTE": (num_bte, "índice (número do BTE)"),
        "Data_pub": (data_pub, "índice (data do BTE)"),
        "Ano_pub": (ano_pub, origem_ano),
        "IDDocumento": (ident, "índice (IDDocumento)"),
        "TipoSubTipoDoc": (_texto(entrada.get("tipo")), "índice (TipoSubTipoDoc)"),
        "Tipo_conv": (tipo_conv, origem_tipo),
        "CodigoGEPDGERT": (codigo, origem_codigo),
        "Doc_base": (doc_base, origem_doc),
    }
    revisao = [(variavel, motivo) for variavel, motivo in (
        ("Num_BTE", "" if num_bte else f"número do BTE vazio ou inválido no índice ({entrada.get('num_bte')})"),
        ("Data_pub", motivo_data),
        ("Ano_pub", "" if ano_pub else f"sem data do BTE válida nem ano válido no índice ({entrada.get('ano')})"),
        ("IDDocumento", "" if ident else f"IDDocumento vazio ou inválido no índice ({entrada.get('id_dgert')})"),
        ("Tipo_conv", "" if tipo_conv else "tipo publicado sem correspondência na tabela 3.1"),
        ("CodigoGEPDGERT", motivo_codigo), ("Doc_base", motivo_doc)) if motivo]
    return valores, revisao


def gerar(documentos) -> Resultado:
    """Linhas por tipologia a partir de `(entrada preparada, nome atribuído)`, com um
    terceiro elemento opcional: o motivo para mandar o documento para `Revisao`.

    Um documento sem nome `crl2026` fica fora do XLSX e vai para `Revisao`: o
    MAXQDA só associa as variáveis quando o nome coincide com o do ficheiro."""
    resultado = Resultado(linhas={tip: [] for tip in COLUNAS})
    for entrada, nome, *motivo_nome in documentos:
        tip = tipologia(entrada)
        if not tip:
            continue
        grupo = _grupo(tip, entrada)
        ident = _texto(entrada.get("id_dgert"))
        base = {"Tipologia": tip, "Grupo do documento": grupo, "Nome do documento": nome or None,
                "IDDocumento": ident}
        motivo = next((m for m in motivo_nome if m), "")
        if not nome:
            motivo = motivo or "sem nome atribuído na nomeação"
        elif nomeacao.esquema_do_nome(nome) != "crl2026":
            motivo = "nome atribuído noutro esquema; renomeie para crl2026 (crl-md migrate-names)"
        if motivo:
            resultado.revisao.append({**base, "Variável": "Nome do documento", "Motivo": motivo})
            continue
        valores, revisao = _linha_a(entrada, nome, grupo)
        resultado.linhas[tip].append({coluna: valores[coluna][0] for coluna in COLUNAS[tip]})
        resultado.revisao.extend({**base, "Variável": variavel, "Motivo": motivo}
                                 for variavel, motivo in revisao)
        resultado.proveniencia.extend(
            {**base, "Variável": coluna, "Valor": valor, "Origem": origem}
            for coluna, (valor, origem) in valores.items() if valor is not None)
    for linhas in resultado.linhas.values():
        linhas.sort(key=lambda r: r["Nome do documento"])
    return resultado


def _folha(livro, titulo: str, colunas, linhas, *, primeira=False):
    from openpyxl.utils import get_column_letter

    folha = livro.active if primeira else livro.create_sheet()
    folha.title = titulo
    folha.append(list(colunas))
    for valores in linhas:
        folha.append([None if valores.get(c) in ("", None) else valores.get(c) for c in colunas])
    for linha in folha.iter_rows(min_row=2):
        for celula in linha:
            if isinstance(celula.value, str) and celula.value.startswith("="):
                celula.data_type = "s"  # texto do índice, nunca fórmula
            elif isinstance(celula.value, date):
                celula.number_format = "DD/MM/YYYY"
    for indice, coluna in enumerate(colunas, start=1):
        folha.column_dimensions[get_column_letter(indice)].width = max(12, min(60, len(coluna) + 4))
    folha.freeze_panes = "A2"
    return folha


def escrever(pasta: Path, resultado: Resultado) -> list[Path]:
    """Escreve um XLSX por tipologia, de forma atómica; devolve os caminhos."""
    from openpyxl import Workbook

    caminhos = []
    for tip, colunas in COLUNAS.items():
        pedido = Path(pasta) / FICHEIROS[tip]
        caminho = longpath(pedido)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        livro = Workbook()
        _folha(livro, "Variaveis", colunas, resultado.linhas.get(tip, []), primeira=True)
        _folha(livro, "Revisao", COLUNAS_REVISAO,
               [r for r in resultado.revisao if r["Tipologia"] == tip])
        _folha(livro, "Proveniencia", COLUNAS_PROVENIENCIA,
               [r for r in resultado.proveniencia if r["Tipologia"] == tip])
        with tempfile.NamedTemporaryFile(suffix=".xlsx", dir=caminho.parent, delete=False) as handle:
            temporario = Path(handle.name)
        try:
            livro.save(temporario)
            temporario.replace(caminho)
        finally:
            temporario.unlink(missing_ok=True)
        caminhos.append(like(caminho, pedido))
    return caminhos


def nome_atribuido(entrada: dict) -> str:
    """O nome que o ficheiro já tem; vazio se a nomeação ainda não o atribuiu."""
    atribuido = entrada.get("nomeacao") or {}
    if atribuido.get("estado") not in nomeacao.ESTADOS_COM_NOME:
        return ""
    return atribuido.get("nome") or atribuido.get("doc_id") or ""


def _pdfs_na_pasta(raiz: Path) -> set[str]:
    """Nomes (sem extensão) dos PDF em `1_fontes/irct`, para conferir o registo."""
    pasta = longpath(Path(raiz) / "1_fontes/irct")
    if not pasta.is_dir():
        return set()
    return {p.stem for p in pasta.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file()}


def _motivo_ficheiro(entrada: dict, nome: str, pdfs: set[str]) -> str:
    """Vazio quando o PDF com este nome existe; senão, o motivo para `Revisao`.

    Procura-se primeiro o caminho guardado e depois o nome em `1_fontes/irct`,
    porque a pasta sincronizada pode ter outro caminho noutra estação."""
    if not nome or nome in pdfs:
        return ""
    caminho = Path((entrada.get("nomeacao") or {}).get("caminho") or "")
    if caminho.stem == nome and caminho.suffix.lower() == ".pdf" and longpath(caminho).is_file():
        return ""
    return "PDF com este nome não encontrado; confirme o ficheiro antes de importar"


def gerar_na_pasta(raiz: Path, preparadas: dict[str, dict], registo: dict[str, dict]) -> tuple[list[Path], Resultado]:
    """Gera e escreve os XLSX em `2_processamento/maxqda/` da pasta de trabalho.

    `preparadas` são as entradas com as convenções de base resolvidas, por chave;
    `registo` são as entradas do registo, com o nome atribuído."""
    pdfs = _pdfs_na_pasta(raiz)
    documentos = []
    for chave, entrada in registo.items():
        if chave not in preparadas:
            continue
        nome = nome_atribuido(entrada)
        documentos.append((preparadas[chave], nome, _motivo_ficheiro(entrada, nome, pdfs)))
    resultado = gerar(documentos)
    return escrever(Path(raiz) / PASTA, resultado), resultado


def regenerar(raiz: Path, registo_path: Path | None = None) -> tuple[list[Path], Resultado]:
    """Volta a gerar os XLSX a partir do registo, sem renomear nem copiar ficheiros."""
    import copy

    from . import tipologias
    from .recolha import Registo

    raiz = Path(raiz)
    registo = Registo.carregar(longpath(Path(registo_path or raiz / "0_gestao/catalogo/registo_bte.jsonl")))
    if not registo.entradas:
        raise ValueError("Registo vazio ou inexistente. Faça primeiro a recolha e a nomeação.")
    entradas = copy.deepcopy(list(registo.entradas.values()))
    regras_path = longpath(raiz / "0_gestao/vocabularios/tipologias_documentais.json")
    regras = tipologias.carregar(regras_path) if regras_path.is_file() else None
    nomeacao.resolver_convencoes_base(entradas, regras)
    return gerar_na_pasta(raiz, {e["chave"]: e for e in entradas}, registo.entradas)


def texto_resumo(caminhos: list[Path], resultado: Resultado) -> str:
    partes = [f"{len(resultado.linhas.get(tip, []))} documentos em {caminho}"
              for tip, caminho in zip(COLUNAS, caminhos)]
    return "Variáveis MAXQDA: " + "; ".join(partes) + f". Linhas em Revisao: {len(resultado.revisao)}."

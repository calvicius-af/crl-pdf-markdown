"""Variáveis de documento para o MAXQDA (spec #47, ADR-0024).

Gera, a partir das entradas do índice já preparadas e do nome `crl2026`
atribuído na nomeação, um XLSX por tipologia, pronto a importar no MAXQDA 27
em Variáveis, Importar variáveis de documento. Cada XLSX tem três folhas:

1. `Variaveis`: grupo e nome do documento, seguidos das variáveis;
2. `Revisao`: o que as regras não resolvem, com o motivo, em vez de adivinhar;
3. `Proveniencia`: a origem de cada valor escrito.

Tipologias (tipo publicado no índice): A. Convenções (incluindo retificações e
deliberações), B. Adesões, C. Portarias, D. Avisos, E. Decisões judiciais.

As tabelas que a equipa mantém ficam em CSV em `0_gestao/vocabularios/` da
pasta de trabalho, copiadas do pacote só se não existirem e relidas em cada
geração: `maxqda_subtipos.csv` (sufixos do título), `maxqda_marcacoes_ipt.csv`
(marcação manual de IPT) e `maxqda_cae_setores.csv` (SetoresAtividade para a
CAE Rev. 4, só as linhas validadas contam).
"""

import csv
import re
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from . import nomeacao, tipologias
from .caminhos import like, longpath, replace_file
from .recolha import sem_acentos

PASTA = Path("2_processamento/maxqda")
VOCABULARIOS = Path("0_gestao/vocabularios")
PACOTE = Path(__file__).resolve().parent / "vocabularios"
TABELA_SUBTIPOS = "maxqda_subtipos.csv"
TABELA_IPT = "maxqda_marcacoes_ipt.csv"
TABELA_CAE = "maxqda_cae_setores.csv"
# A lista de siglas efectiva da pasta (semente e diário) e, sem ela, a do pacote.
LISTAS_SIGLAS = ("lista_siglas_efectiva.csv", "lista_siglas_global.csv")

FICHEIROS = {
    "A": "variaveis_maxqda_A_convencoes.xlsx",
    "B": "variaveis_maxqda_B_adesoes.xlsx",
    "C": "variaveis_maxqda_C_portarias.xlsx",
    "D": "variaveis_maxqda_D_avisos.xlsx",
    "E": "variaveis_maxqda_E_decisoes_judiciais.xlsx",
}
# O grupo leva o ano: Convencoes_2026.
GRUPOS = {"A": "Convencoes", "B": "Adesoes", "C": "Portarias", "D": "Avisos",
          "E": "DecisoesJudiciais"}

_IDENTIFICACAO = ("Grupo do documento", "Nome do documento", "Num_BTE", "Data_pub", "Ano_pub",
                  "IDDocumento", "TipoSubTipoDoc")
_TIPO = ("Tipo_conv", "SubTipo_conv", "SubTipo_conv_Reg")
_SETOR = ("Natureza", "SetorPublicoEmpresarial")
_ENTIDADES = ("Entidade_patronal_1", "Entidade_sindical_1")
_CAE = ("CAE_sec", "CAE_div", "EtiquetaCAE_rev4")
_BASE = ("CodigoGEPDGERT", "Doc_base")
# Tabela 3.2 de `tipologia-e-exemplos.md`; as colunas que não se aplicam saem.
COLUNAS = {
    "A": _IDENTIFICACAO + _TIPO + _SETOR + _ENTIDADES + _CAE + _BASE,
    "B": _IDENTIFICACAO + _TIPO + _SETOR + _ENTIDADES + _CAE + _BASE,
    "C": _IDENTIFICACAO + _TIPO + _SETOR + _ENTIDADES + _CAE + _BASE + ("Portaria",),
    "D": _IDENTIFICACAO + _TIPO + _SETOR + _ENTIDADES + _CAE + _BASE,
    "E": _IDENTIFICACAO + _TIPO + _BASE,
}
COLUNAS_REVISAO = ("Tipologia", "Grupo do documento", "Nome do documento", "IDDocumento",
                   "Variável", "Motivo")
COLUNAS_PROVENIENCIA = ("Tipologia", "Grupo do documento", "Nome do documento", "IDDocumento",
                        "Variável", "Valor", "Origem")

# Tipo publicado no índice (primeiro segmento) → Tipo_conv da folha `Listas`.
TIPO_CONV_CONVENCOES = {"CCT": "CC", "AE": "AE", "ACT": "AC", "ACEP": "ACEP", "ACCE": "ACC",
                        "ACCG": "ACC", "ACC": "ACC"}
TIPO_CONV_OUTROS = {"ADESAO": ("B", "ADESÃO"), "PE": ("C", "PE"), "PCT": ("C", "PCT"),
                    "AVISO": ("D", "AVISO"), "AV": ("D", "AV"), "ACORDAO": ("E", "ACÓRDÃO")}
# Acordos coletivos do setor público: sem código DGERT (depositados na DGAEP).
ACORDOS_PUBLICOS = frozenset({"ACEP", "ACCE", "ACCG"})
# Âmbito do nome crl2026 → Natureza (como em 2025: o SPE com contrato de trabalho
# privado é `Privada`; `SetorPublicoEmpresarial` diz o subsetor).
# `1ª Convenção A_rever` só nos ACT, CCT e AE (ADR-0024, decisão 6; 09/12/2026).
TIPOS_A_REVER = frozenset({"AC", "CC", "AE"})
NATUREZA = {"P": "Privada", "S": "Privada", "A": "Pública"}
SUBSETOR = {"SEE": "Central", "SEL": "Local", "SER": "SPE"}
LIMITE_TEXTO = 63  # tipologia-e-exemplos.md, secção 6
SEM_LIMITE = frozenset({"Grupo do documento", "Nome do documento", "TipoSubTipoDoc"})

# A data inteira, com hora opcional: `2026-01-290` não é `2026-01-29`.
_HORA = r"(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?"
RE_DATA_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})" + _HORA)
RE_DATA_PT = re.compile(r"(\d{2})/(\d{2})/(\d{4})" + _HORA)
# História 7: «empregador público» em qualquer ponto do título (com a gralha
# «cmpregador» do 130/2026). Mais larga do que a regra da tipologia documental.
RE_EMPREGADOR_PUBLICO = re.compile(r"[ec]mpregador publico")
REGRA_ACEP_LARGA = "regra: «empregador público» no título"
RE_IPT = re.compile(r"instrumento parcelar e transitorio")
RE_SEGMENTO = re.compile(r"\s[-–—]\s")
RE_AVISO_INICIO = re.compile(r"^\s*aviso\s+n\.?\s*[º°o]?\s*\d+\s*/\s*\d{4}\s*[-–—]\s*", re.I)
# Um último segmento que fala de alteração sem estar na tabela não é «sem sufixo».
RE_SUFIXO_PROVAVEL = re.compile(r"altera|revis|consolidad|retifica|rectifica|delibera")
RE_CAE = re.compile(r"^\s*(?:(?P<sec>[A-Z])\b)?[\s.:-]*(?P<div>\d{2})?")
NUMEROS_BTE = range(1, 100)  # os mesmos limites da nomeação
RE_ID_DOCUMENTO = re.compile(r"\s*(\d+)\s*/\s*(\d{4})\s*")
ANOS_VALIDOS = range(1900, 2101)


@dataclass
class Resultado:
    """Linhas por tipologia, linhas de revisão e proveniência de cada valor."""
    linhas: dict[str, list[dict]] = field(default_factory=dict)
    revisao: list[dict] = field(default_factory=list)
    proveniencia: list[dict] = field(default_factory=list)


@dataclass
class Tabelas:
    """As tabelas da equipa, já lidas. `origem` diz de que ficheiro veio cada uma."""
    subtipos: list[tuple[str, str, str, str, str]] = field(default_factory=list)
    ipt: dict[str, tuple[str, str]] = field(default_factory=dict)
    ipt_invalidas: list[tuple[str, str]] = field(default_factory=list)
    cae: dict[str, dict] = field(default_factory=dict)
    subsetores: dict[str, tuple[str, str]] = field(default_factory=dict)
    subsetores_por_sigla: dict[str, set[tuple[str, str]]] = field(default_factory=dict)
    avisos: list[tuple[str, str]] = field(default_factory=list)  # (tabela, motivo)
    origem: dict[str, str] = field(default_factory=dict)


# ------------------------------------------------------------------ tabelas


def _normalizar(texto) -> str:
    """Comparação de expressões: sem acentos nem maiúsculas, barra com espaços."""
    texto = sem_acentos(str(texto or "")).casefold()
    texto = re.sub(r"\s*/\s*", " / ", texto)
    return re.sub(r"\s+", " ", texto).strip(" .;")


def _ler_csv(caminho: Path, avisos: list | None = None, obrigatoria: str = "") -> list[dict]:
    """Linhas de um CSV `;` em UTF-8 ou cp1252 (o que o Excel grava em Windows).

    Um CSV gravado com `,` não tem a coluna `obrigatoria`: é ignorado e fica um
    aviso, em vez de dar uma tabela vazia sem explicação."""
    texto = nomeacao.ler_texto_csv(longpath(Path(caminho)))
    leitor = csv.DictReader(texto.splitlines(), delimiter=";")
    campos = [(c or "").strip() for c in (leitor.fieldnames or [])]
    if obrigatoria and campos and obrigatoria not in campos:
        if avisos is not None:
            separador = " com separador «,»" if "," in (leitor.fieldnames or [""])[0] else ""
            avisos.append((Path(caminho).name, (
                f"{Path(caminho).name}{separador} sem a coluna {obrigatoria}: tabela ignorada. "
                "Guarde no Excel como «CSV (separado por ponto e vírgula)»")))
        return []
    return [{(k or "").strip(): (v or "").strip() for k, v in linha.items()} for linha in leitor]


def _escolher(pasta: Path | None, nome: str) -> Path | None:
    if pasta is not None and longpath(Path(pasta) / nome).is_file():
        return Path(pasta) / nome
    return PACOTE / nome if (PACOTE / nome).is_file() else None


def carregar_tabelas(pasta: Path | None = None) -> Tabelas:
    """Lê as tabelas da equipa de `pasta` (`0_gestao/vocabularios`), ou do pacote.

    Relidas em cada geração: uma edição da equipa conta na geração seguinte."""
    tabelas = Tabelas()
    caminho = _escolher(pasta, TABELA_SUBTIPOS)
    if caminho:
        tabelas.origem["subtipos"] = caminho.name
        for numero, linha in enumerate(_ler_csv(caminho, tabelas.avisos, "expressao"), start=2):
            tip = linha.get("tipologia", "").upper()
            if tip and linha.get("expressao") and linha.get("SubTipo_conv"):
                tabelas.subtipos.append((tip, _normalizar(linha["expressao"]), linha["SubTipo_conv"],
                                         linha.get("SubTipo_conv_Reg", ""), f"linha {numero}"))
        # A expressão mais longa primeiro: «Alteração e texto consolidado» antes de «Alteração».
        tabelas.subtipos.sort(key=lambda t: -len(t[1]))
    caminho = _escolher(pasta, TABELA_IPT)
    if caminho:
        tabelas.origem["ipt"] = caminho.name
        for numero, linha in enumerate(_ler_csv(caminho, tabelas.avisos, "IDDocumento"), start=2):
            bruto = linha.get("IDDocumento", "")
            if not bruto:
                continue
            ident = _id_documento(bruto, None)
            if ident is None:
                tabelas.ipt_invalidas.append((bruto, f"IDDocumento inválido na {TABELA_IPT}, linha {numero}"))
                continue
            tabelas.ipt[ident] = (linha.get("SubTipo_conv", ""), f"linha {numero}")
    caminho = _escolher(pasta, TABELA_CAE)
    if caminho:
        tabelas.origem["cae"] = caminho.name
        for numero, linha in enumerate(_ler_csv(caminho, tabelas.avisos, "descritor"), start=2):
            if linha.get("descritor"):
                tabelas.cae[_normalizar(linha["descritor"])] = {**linha, "linha": numero}
    for nome in LISTAS_SIGLAS:
        caminho = _escolher(pasta, nome)  # a efectiva só existe na pasta de trabalho
        if caminho:
            tabelas.origem["subsetores"] = caminho.name
            for linha in _ler_csv(caminho):
                subsetor = linha.get("ambito_subsetor", "").upper()
                if subsetor and linha.get("nome"):
                    tabelas.subsetores.setdefault(nomeacao.chave_entidade(linha["nome"]),
                                                  (subsetor, linha["nome"]))
                    if linha.get("sigla"):
                        tabelas.subsetores_por_sigla.setdefault(
                            nomeacao.normalizar_sigla(linha["sigla"]), set()).add((subsetor, linha["nome"]))
            break
    return tabelas


# ------------------------------------------------------------- identificação


def tipologia(entrada: dict) -> str:
    """A tipologia MAXQDA segue o tipo publicado no índice; vazio fora das tratadas.

    Um aviso de alteração de um ACEP é convenção na nomeação, mas foi publicado
    como `AVISO` e pertence à tipologia D (ADR-0024, decisão 8)."""
    prefixo = nomeacao.tipo_normalizado(entrada.get("tipo")).split("-")[0]
    if prefixo in TIPO_CONV_CONVENCOES:
        return "A"
    return TIPO_CONV_OUTROS.get(prefixo, ("", ""))[0]


def _grupo(tip: str, entrada: dict) -> str:
    return f"{GRUPOS[tip]}_{_ano(entrada)[0] or ''}".rstrip("_")


def _data(entrada: dict) -> tuple[date | None, str]:
    """`(data, motivo de revisão)`; uma data inválida não interrompe o lote."""
    valor = entrada.get("data_bte")
    if isinstance(valor, date):  # datetime também é date
        publicada = valor.date() if isinstance(valor, datetime) else valor
    else:
        texto = str(valor or "").strip()
        if not texto:
            return None, "índice sem data do BTE"
        publicada = None
        m = RE_DATA_ISO.fullmatch(texto)
        partes = (m[1], m[2], m[3]) if m else None
        m = RE_DATA_PT.fullmatch(texto)
        partes = partes or ((m[3], m[2], m[1]) if m else None)
        try:
            publicada = date(*map(int, partes)) if partes else None
        except ValueError:
            publicada = None
    if publicada is None or publicada.year not in ANOS_VALIDOS:
        return None, f"data do BTE inválida no índice ({valor})"
    return publicada, ""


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


def _id_documento(valor, ano) -> str | None:
    """`49/2026`: SEQ maior do que zero e o ano do registo, como na nomeação."""
    m = RE_ID_DOCUMENTO.fullmatch(str(valor or ""))
    if not m or int(m[1]) == 0 or int(m[2]) not in ANOS_VALIDOS or (ano and int(m[2]) != ano):
        return None
    return f"{int(m[1])}/{m[2]}"


def _texto(valor) -> str | None:
    texto = str(valor or "").strip()
    return texto or None


MOTIVO_ACEP_TITULO = ("ACEP só pelo título; a tipologia documental não o reconheceu. "
                      "Confirme o tipo e o âmbito do nome crl2026")


def _acep(entrada: dict) -> tuple[bool, str, str]:
    """`(é ACEP, origem, motivo de revisão)`.

    Sem revisão só quando a tipologia documental o reconheceu (é a mesma
    classificação que deu o âmbito do nome). Pelo título, por qualquer das duas
    expressões, é ACEP mas vai sempre para `Revisao`: o âmbito do nome pode não
    ser `A`, por exemplo com uma regra de tipologia da equipa."""
    if entrada.get("tipo_acordo_base") == "ACEP":
        regra = entrada.get("regra_tipologia") or "tipo_acordo_base"
        return True, f"regra: tipologia documental ({regra})", ""
    titulo = sem_acentos(entrada.get("titulo") or "").lower()
    if tipologias.RE_ACEP_TITULO.search(titulo):
        return True, "regra: acordo coletivo de empregador público no título", MOTIVO_ACEP_TITULO
    if RE_EMPREGADOR_PUBLICO.search(titulo):
        return True, REGRA_ACEP_LARGA, MOTIVO_ACEP_TITULO
    return False, "", ""


def _acordo_publico(entrada: dict) -> bool:
    """O documento é sobre um acordo do setor público (ACEP, ACCE, ACCG)."""
    titulo = sem_acentos(entrada.get("titulo") or "").lower()
    return (entrada.get("tipo_acordo_base") in ACORDOS_PUBLICOS or _acep(entrada)[0]
            or "acordo coletivo de carreira" in titulo or "carreira especial" in titulo)


def _tipo_conv(entrada: dict, tip: str) -> tuple[str | None, str, str]:
    """`(valor, origem, motivo de revisão)` pela tabela 3.1 de `tipologia-e-exemplos.md`:
    prefixo do tipo publicado, ACEP pelo título."""
    prefixo = nomeacao.tipo_normalizado(entrada.get("tipo")).split("-")[0]
    if tip != "A":
        valor = TIPO_CONV_OUTROS[prefixo][1]
        return valor, f"regra: tipo publicado {prefixo}", ""
    # Antes do ACEP: o título de um acordo de carreira refere «empregadores públicos».
    if entrada.get("tipo_acordo_base") in {"ACCE", "ACCG"}:
        return "ACC", "regra: acordo coletivo de carreira", ""
    e_acep, origem, motivo = _acep(entrada)
    if prefixo in {"ACT", "ACEP"} and e_acep:
        return "ACEP", origem, motivo
    valor = TIPO_CONV_CONVENCOES.get(prefixo)
    if not valor:
        return None, "", "tipo publicado sem correspondência na tabela 3.1"
    return valor, f"regra: prefixo {prefixo} do tipo publicado", ""


def _sem_codigo_dgert(tip: str, tipo_conv: str | None, entrada: dict) -> bool:
    """Documentos em que a ausência de código DGERT é esperada (ADR-0024, decisão 9)."""
    if tip == "A":
        # ACEP e acordos de carreira (ACCE, ACCG) são depositados na DGAEP
        # (ADR-0024, decisão 9; acordos de carreira decididos a 09/12/2026, issue #45).
        return tipo_conv == "ACEP" or (tipo_conv == "ACC"
                                       and entrada.get("tipo_acordo_base") in {"ACCE", "ACCG"})
    return tip == "D" and _acordo_publico(entrada)


def _codigo(entrada: dict, tip: str, tipo_conv: str | None) -> tuple[str | None, str, str]:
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
        if _sem_codigo_dgert(tip, tipo_conv, entrada):
            return None, "", ""  # acordo público sem código DGERT: vazio (ADR-0024, decisão 9)
        if tip == "A":
            return None, "", "índice sem CodigoGEPDGERT numa convenção que não é ACEP nem ACC"
        return None, "", "índice sem CodigoGEPDGERT"
    return None, "", f"código DGERT ambíguo ou inválido no índice ({bruto})"


def _doc_base(entrada: dict, tip: str, tipo_conv: str | None) -> tuple[str | None, str, str]:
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
    # Só conta a referência completa ao acordo, lida como na tipologia documental.
    if _sem_codigo_dgert(tip, tipo_conv, entrada) and tipologias.RE_ACORDO.search(
            tipologias.normalizar(altera)):
        return None, "", ""  # acordo publicado no Diário da República, sem ID do BTE
    return None, "", f"DocAlteradosPorEste sem referência do BTE ({altera})"


# ------------------------------------------------------------------ subtipos


def _por_tabela(tabelas: Tabelas, tip: str, texto: str, *, inicio=False):
    """`(SubTipo_conv, SubTipo_conv_Reg, origem)` da tabela da equipa, ou `None`."""
    alvo = _normalizar(texto)
    for t, expressao, sub, reg, linha in tabelas.subtipos:
        if t != tip:
            continue
        if alvo == expressao or inicio and alvo.startswith(expressao + " "):
            return sub, reg or None, (f"tabela da equipa ({tabelas.origem.get('subtipos', TABELA_SUBTIPOS)}, "
                                      f"{linha}): «{texto.strip()}»")
    return None


def _subtipo(entrada: dict, tip: str, tipo_conv: str | None, tabelas: Tabelas,
             ident: str | None) -> tuple[str | None, str | None, str, str]:
    """`(SubTipo_conv, SubTipo_conv_Reg, origem, motivo de revisão)` (ADR-0024, decisões 4 a 8)."""
    if tip == "A" and ident and ident in tabelas.ipt:
        valor, linha = tabelas.ipt[ident]
        if valor.strip().upper() == "IPT":
            return "IPT", "IPT", (f"marcação manual ({tabelas.origem.get('ipt', TABELA_IPT)}, "
                                  f"{linha})"), ""
        # Uma marcação inválida não apaga o subtipo: decidem as regras seguintes.
        sub, reg, origem, motivo = _subtipo_por_regras(entrada, tip, tipo_conv, tabelas)
        aviso = (f"marcação manual com valor não reconhecido ({valor or 'vazio'}) ignorada; "
                 f"use IPT ({TABELA_IPT}, {linha})")
        return sub, reg, origem, "; ".join(m for m in (aviso, motivo) if m)
    return _subtipo_por_regras(entrada, tip, tipo_conv, tabelas)


def _subtipo_por_regras(entrada: dict, tip: str, tipo_conv: str | None, tabelas: Tabelas
                        ) -> tuple[str | None, str | None, str, str]:
    tipo = nomeacao.tipo_normalizado(entrada.get("tipo"))
    partes = tipo.split("-")
    titulo = str(entrada.get("titulo") or "").strip()
    if tip == "A":
        if RE_IPT.search(sem_acentos(titulo).lower()):
            return "IPT", "IPT", "regra: «instrumento parcelar e transitório» no título", ""
        if "RECT" in partes[1:]:
            return "Retificação", "Retificação", f"regra: tipo publicado {tipo}", ""
        if "DELI" in partes[1:]:
            return "Deliberação", "Deliberação", f"regra: tipo publicado {tipo}", ""
        sufixo = RE_SEGMENTO.split(titulo.rstrip(" ."))[-1] if titulo else ""
        encontrado = _por_tabela(tabelas, "A", sufixo) if sufixo else None
        if encontrado:
            return (*encontrado, "")
        if len(partes) > 1 or RE_SUFIXO_PROVAVEL.search(_normalizar(sufixo)):
            return None, None, "", (f"sufixo do título sem correspondência na tabela "
                                    f"{TABELA_SUBTIPOS} («{sufixo[:60]}»)")
        if tipo_conv == "ACEP":
            return ("1ª Convenção", "1ª Convenção",
                    "regra: ACEP sem sufixo é primeira convenção (registo formal no BTE)", "")
        if not str(entrada.get("altera") or "").strip():
            return "1ª Convenção", "1ª Convenção", "regra: sem sufixo e sem documento alterado", ""
        if tipo_conv in TIPOS_A_REVER:
            return ("1ª Convenção A_rever", "1ª Convenção A_rever",
                    "regra: sem sufixo, mas com documento alterado (DocAlteradosPorEste)", "")
        return None, None, "", (f"{tipo_conv or tipo} sem sufixo e com documento alterado; "
                                "A_rever só se aplica a ACT, CCT e AE")
    if tip == "C":
        if len(partes) > 1 and "ALT" in partes[1:]:
            return "Alteração", "Revisão Parcial", f"regra: tipo publicado {tipo}", ""
        return None, None, "", ""  # portaria sem marcador de subtipo: não se aplica
    if tip == "D":
        if partes[0] == "AV":
            return "AV-CES", "AV-CES", f"regra: aviso de cessação de vigência ({tipo})", ""
        resto = RE_AVISO_INICIO.sub("", titulo, count=1)
        encontrado = _por_tabela(tabelas, "D", resto, inicio=True) if resto != titulo else None
        if encontrado:
            sub, reg, origem = encontrado
            return sub, reg, origem.split(": «")[0] + ": início do título", ""
        return None, None, "", f"início do título do aviso sem correspondência na tabela {TABELA_SUBTIPOS}"
    return None, None, "", ""  # adesões e acórdãos: subtipo não se aplica


# --------------------------------------------------- natureza, setor e entidades


def _ambito_do_nome(nome: str) -> str:
    partes = str(nome or "").split("_")
    return partes[2] if len(partes) > 2 else ""


def _natureza(nome: str) -> tuple[str | None, str, str]:
    letra = _ambito_do_nome(nome)
    if letra in NATUREZA:
        return NATUREZA[letra], f"nome crl2026 (âmbito {letra})", ""
    return None, "", f"âmbito do nome crl2026 não reconhecido ({letra})"


def _setor(entrada: dict, nome: str, tabelas: Tabelas, sigla: str | None = None
           ) -> tuple[str | None, str, str]:
    """`SetorPublicoEmpresarial` só no âmbito `S` do nome; subsetor da entidade patronal.

    Procura pelo nome do outorgante e, sem ele, pela sigla patronal do nome, que
    vem da mesma lista (só quando a sigla tem um único subsetor)."""
    if _ambito_do_nome(nome) != "S":
        return None, "", ""
    patronais = nomeacao.separar_outorgantes(entrada.get("outorgantes") or "",
                                             entrada.get("titulo") or "")[0]
    for patronal in patronais:
        encontrado = tabelas.subsetores.get(nomeacao.chave_entidade(patronal))
        if encontrado and encontrado[0] in SUBSETOR:
            return SUBSETOR[encontrado[0]], (
                f"lista de siglas ({tabelas.origem.get('subsetores', 'lista')}, ambito_subsetor "
                f"{encontrado[0]} de «{encontrado[1][:60]}»)"), ""
    candidatos = tabelas.subsetores_por_sigla.get(nomeacao.normalizar_sigla(sigla or ""), set())
    if len({c[0] for c in candidatos}) == 1:
        subsetor, entidade = sorted(candidatos)[0]
        if subsetor in SUBSETOR:
            return SUBSETOR[subsetor], (
                f"lista de siglas ({tabelas.origem.get('subsetores', 'lista')}, ambito_subsetor "
                f"{subsetor} da sigla {sigla} «{entidade[:60]}»)"), ""
    quem = f" para «{patronais[0][:60]}»" if patronais else ""
    return None, "", f"âmbito S no nome sem subsetor SEE, SEL ou SER na lista de siglas{quem}"


def _entidades(entrada: dict, nome: str, tip: str) -> tuple[dict, list[tuple[str, str]]]:
    """As siglas do próprio nome, associadas ao lado de cada outorgante escolhido.

    `{coluna: (valor, origem)}` e `[(variável, motivo)]`. Lê as siglas do nome, e
    não da tabela de siglas, para que variável e nome nunca divirjam."""
    vazio = {coluna: (None, "") for coluna in _ENTIDADES}
    siglas = str(nome or "").rsplit("_", 1)[-1].split("-")
    escolhidos, _todos, _avisos = nomeacao._outorgantes_escolhidos(entrada)
    if not escolhidos:
        if tip in {"C", "D"}:
            return vazio, []  # marcador de tipo no lugar das siglas (PCT, AVISO)
        return vazio, [(c, "sem outorgantes no índice nem no título") for c in _ENTIDADES]
    if len(siglas) != len(escolhidos):
        motivo = (f"o nome tem {len(siglas)} sigla(s) e o índice {len(escolhidos)} outorgante(s) "
                  "escolhido(s); confirme as entidades")
        return vazio, [(c, motivo) for c in _ENTIDADES]
    valores, revisao = dict(vazio), []
    for coluna, sindical in (("Entidade_patronal_1", False), ("Entidade_sindical_1", True)):
        for sigla, outorgante in zip(siglas, escolhidos):
            if nomeacao.e_sindical(outorgante) == sindical:
                lado = "sindical" if sindical else "patronal"
                valores[coluna] = (sigla, f"nome crl2026 (sigla {lado} de «{outorgante[:60]}»)")
                break
        else:
            lado = "sindical" if sindical else "patronal"
            revisao.append((coluna, f"sem outorgante {lado} entre os escolhidos para o nome"))
    return valores, revisao


# ---------------------------------------------------------------------- CAE


def _cae(entrada: dict, tabelas: Tabelas) -> tuple[dict, list[tuple[str, str]]]:
    """`CAE_sec`, `CAE_div` e `EtiquetaCAE_rev4`: do índice ou da tabela validada."""
    vazio = {coluna: (None, "") for coluna in _CAE}
    validadas = [r for r in tabelas.cae.values() if _validada(r) and r.get("CAE_sec")]
    cae = str(entrada.get("cae") or "").strip()
    if cae:
        m = RE_CAE.match(cae.upper())
        sec, div = (m["sec"], m["div"]) if m else (None, None)
        if div and not sec:
            secs = {r["CAE_sec"].upper() for r in validadas if r.get("CAE_div") == div}
            sec = secs.pop() if len(secs) == 1 else None
        etiquetas = {r["EtiquetaCAE_rev4"] for r in validadas
                     if sec and r["CAE_sec"].upper() == sec and r.get("EtiquetaCAE_rev4")}
        if not sec or len(etiquetas) != 1:
            return vazio, [(c, f"CAE do índice ({cae}) sem secção e etiqueta únicas na tabela "
                               f"{TABELA_CAE}") for c in _CAE]
        origem = f"índice (CAE {cae})"
        return {"CAE_sec": (sec, origem), "CAE_div": (int(div) if div else None, origem),
                "EtiquetaCAE_rev4": (etiquetas.pop(), f"tabela da equipa ({TABELA_CAE}), secção {sec}")}, []
    descritores = list(dict.fromkeys(d.strip() for d in re.split(r"[;\n]", entrada.get("sectores") or "")
                                     if d.strip()))
    if not descritores:
        return vazio, [(c, "índice sem CAE nem SetoresAtividade") for c in _CAE]
    em_falta, usadas = [], []
    for descritor in descritores:
        linha = tabelas.cae.get(_normalizar(descritor))
        if not linha or not _validada(linha):
            em_falta.append(descritor)
        elif linha.get("CAE_sec"):
            usadas.append(linha)
    if em_falta:
        motivo = (f"SetoresAtividade sem correspondência validada em {TABELA_CAE}: "
                  + "; ".join(em_falta))
        return vazio, [(c, motivo) for c in _CAE]
    if not usadas:
        return vazio, [(c, "SetoresAtividade só com descritores não classificantes") for c in _CAE]
    secs = sorted({r["CAE_sec"].upper() for r in usadas})
    if len(secs) > 1:
        return vazio, [(c, f"SetoresAtividade ambíguo: secções {', '.join(secs)}") for c in _CAE]
    origem = (f"tabela da equipa ({tabelas.origem.get('cae', TABELA_CAE)}, linhas "
              + ", ".join(str(r["linha"]) for r in usadas) + ")")
    valores, revisao = dict(vazio), []
    valores["CAE_sec"] = (secs[0], origem)
    etiquetas = sorted({r["EtiquetaCAE_rev4"] for r in usadas if r.get("EtiquetaCAE_rev4")})
    if len(etiquetas) == 1:
        valores["EtiquetaCAE_rev4"] = (etiquetas[0], origem)
    else:
        revisao.append(("EtiquetaCAE_rev4", f"etiquetas diferentes ou em falta para a secção {secs[0]}"))
    divs = sorted({r["CAE_div"] for r in usadas if r.get("CAE_div")})
    if len(divs) == 1 and divs[0].isdigit():
        valores["CAE_div"] = (int(divs[0]), origem)
    elif len(divs) > 1:
        revisao.append(("CAE_div", f"SetoresAtividade com várias divisões ({', '.join(divs)})"))
    return valores, revisao


def _validada(linha: dict) -> bool:
    return _normalizar(linha.get("validado")) in {"sim", "s", "validado", "x", "1", "true", "verdadeiro"}


# ------------------------------------------------------------------- portaria


def _portaria(entrada: dict) -> tuple[str | None, str, str]:
    try:
        referencia = nomeacao.referencia_portaria(entrada)
    except nomeacao.NomeRNCInvalido as erro:
        return None, "", f"referência da portaria por confirmar ({erro})"
    if not referencia:
        return None, "", "sem número e ano da portaria em DocumentosEmVigor nem no título"
    numero, sufixo, ano = referencia
    return (f"{numero}{'-' + sufixo if sufixo else ''}/{ano}",
            "índice (DocumentosEmVigor: número e ano da portaria no DR)", "")


# -------------------------------------------------------------------- linhas


def _linha(entrada: dict, nome: str, grupo: str, tip: str, tabelas: Tabelas):
    tipo_conv, origem_tipo, motivo_tipo = _tipo_conv(entrada, tip)
    codigo, origem_codigo, motivo_codigo = _codigo(entrada, tip, tipo_conv)
    doc_base, origem_doc, motivo_doc = _doc_base(entrada, tip, tipo_conv)
    data_pub, motivo_data = _data(entrada)
    ano_pub, origem_ano = _ano(entrada)
    num_bte = _positivo(entrada.get("num_bte"))
    num_bte = num_bte if num_bte in NUMEROS_BTE else None
    ident = _id_documento(entrada.get("id_dgert"), _positivo(entrada.get("ano")) or ano_pub)
    sub, reg, origem_sub, motivo_sub = _subtipo(entrada, tip, tipo_conv, tabelas, ident)
    valores = {
        "Grupo do documento": (grupo, f"regra: tipologia {tip} e ano de publicação"),
        "Nome do documento": (nome, "nomeação (nome crl2026 atribuído)"),
        "Num_BTE": (num_bte, "índice (número do BTE)"),
        "Data_pub": (data_pub, "índice (data do BTE)"),
        "Ano_pub": (ano_pub, origem_ano),
        "IDDocumento": (ident, "índice (IDDocumento)"),
        "TipoSubTipoDoc": (_texto(entrada.get("tipo")), "índice (TipoSubTipoDoc)"),
        "Tipo_conv": (tipo_conv, origem_tipo),
        "SubTipo_conv": (sub, origem_sub),
        "SubTipo_conv_Reg": (reg, origem_sub),
        "CodigoGEPDGERT": (codigo, origem_codigo),
        "Doc_base": (doc_base, origem_doc),
    }
    revisao = [
        ("Num_BTE", "" if num_bte else f"número do BTE vazio ou fora de 1 a 99 no índice ({entrada.get('num_bte')})"),
        ("Data_pub", motivo_data),
        ("Ano_pub", "" if ano_pub else f"sem data do BTE válida nem ano válido no índice ({entrada.get('ano')})"),
        ("IDDocumento", "" if ident else
         f"IDDocumento vazio, inválido ou de outro ano no índice ({entrada.get('id_dgert')})"),
        ("Tipo_conv", motivo_tipo), ("SubTipo_conv", motivo_sub),
        ("CodigoGEPDGERT", motivo_codigo), ("Doc_base", motivo_doc)]
    colunas = COLUNAS[tip]
    entidades, motivos_entidades = _entidades(entrada, nome, tip)
    if "Natureza" in colunas:
        natureza, origem_nat, motivo_nat = _natureza(nome)
        setor, origem_setor, motivo_setor = _setor(entrada, nome, tabelas,
                                                   entidades["Entidade_patronal_1"][0])
        valores["Natureza"] = (natureza, origem_nat)
        valores["SetorPublicoEmpresarial"] = (setor, origem_setor)
        revisao += [("Natureza", motivo_nat), ("SetorPublicoEmpresarial", motivo_setor)]
    if "Entidade_patronal_1" in colunas:
        valores.update(entidades)
        revisao += motivos_entidades
    if "CAE_sec" in colunas:
        cae, motivos = _cae(entrada, tabelas)
        valores.update(cae)
        revisao += motivos
    if "Portaria" in colunas:
        portaria, origem_portaria, motivo_portaria = _portaria(entrada)
        valores["Portaria"] = (portaria, origem_portaria)
        revisao.append(("Portaria", motivo_portaria))
    for coluna, (valor, _origem) in valores.items():
        if coluna not in SEM_LIMITE and isinstance(valor, str) and len(valor) > LIMITE_TEXTO:
            revisao.append((coluna, f"valor com {len(valor)} caracteres, acima de {LIMITE_TEXTO}; "
                                    "não foi cortado"))
    return {c: valores[c] for c in colunas}, [(v, m) for v, m in revisao if m]


def gerar(documentos, tabelas: Tabelas | None = None) -> Resultado:
    """Linhas por tipologia a partir de `(entrada preparada, nome atribuído)`, com um
    terceiro elemento opcional: o motivo para mandar o documento para `Revisao`.

    Um documento sem nome `crl2026` fica fora do XLSX e vai para `Revisao`: o
    MAXQDA só associa as variáveis quando o nome coincide com o do ficheiro."""
    tabelas = tabelas if tabelas is not None else carregar_tabelas()
    resultado = Resultado(linhas={tip: [] for tip in COLUNAS})
    vistos: dict[str, str] = {}
    for entrada, nome, *motivo_nome in documentos:
        tip = tipologia(entrada)
        ident_registo = _id_documento(entrada.get("id_dgert"), None)
        if ident_registo:
            vistos.setdefault(ident_registo, tip)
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
        valores, revisao = _linha(entrada, nome, grupo, tip, tabelas)
        resultado.linhas[tip].append({coluna: valor for coluna, (valor, _o) in valores.items()})
        resultado.revisao.extend({**base, "Variável": variavel, "Motivo": motivo}
                                 for variavel, motivo in revisao)
        resultado.proveniencia.extend(
            {**base, "Variável": coluna, "Valor": valor, "Origem": origem}
            for coluna, (valor, origem) in valores.items() if valor is not None)
    _marcacoes_sem_documento(tabelas, vistos, resultado)
    for tabela, motivo in tabelas.avisos:
        resultado.revisao.append({"Tipologia": "A", "Grupo do documento": None, "Nome do documento": None,
                                  "IDDocumento": None, "Variável": tabela, "Motivo": motivo})
    for linhas in resultado.linhas.values():
        linhas.sort(key=lambda r: r["Nome do documento"])
    return resultado


def _marcacoes_sem_documento(tabelas: Tabelas, vistos: dict[str, str], resultado: Resultado):
    """Uma marcação manual de IPT tem de apontar para uma convenção do registo."""
    def linha(ident, motivo):
        resultado.revisao.append({"Tipologia": "A", "Grupo do documento": None, "Nome do documento": None,
                                  "IDDocumento": ident, "Variável": "SubTipo_conv", "Motivo": motivo})
    for bruto, motivo in tabelas.ipt_invalidas:
        linha(bruto, motivo)
    for ident, (_valor, numero) in sorted(tabelas.ipt.items()):
        if ident not in vistos:
            linha(ident, f"marcação manual de IPT ({TABELA_IPT}, {numero}) para um documento "
                         "que não está no registo")
        elif vistos[ident] != "A":
            linha(ident, f"marcação manual de IPT ({TABELA_IPT}, {numero}) num documento que não é "
                         f"convenção (tipologia {vistos[ident] or 'fora das tratadas'}); não aplicada")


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
            replace_file(temporario, caminho)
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


ESTADOS_EXPORTAVEIS = frozenset({"nomeado", "ja_existente"})


def _motivo_nomeacao(nome: str, verificacao: dict | None) -> str:
    """Motivo para `Revisao` a partir da verificação da nomeação; vazio se exportável.

    A decisão é da nomeação (nome proposto igual ao atribuído, PDF de origem e de
    destino com o SHA-256 registado, nomes únicos no lote). O gerador não a repete."""
    if verificacao is None:
        return "documento fora da verificação da nomeação"
    if nome and verificacao["estado"] in ESTADOS_EXPORTAVEIS:
        return ""
    if not nome:
        return "sem nome atribuído na nomeação" + (
            f": {verificacao['motivo']}" if verificacao.get("motivo") else "")
    return f"nomeação {verificacao['estado']}: {verificacao.get('motivo') or 'sem motivo indicado'}"


def gerar_na_pasta(raiz: Path, preparadas: dict[str, dict], registo: dict[str, dict],
                   verificacao: list[dict]) -> tuple[list[Path], Resultado]:
    """Gera e escreve os XLSX em `2_processamento/maxqda/` da pasta de trabalho.

    Chamado só por `naming.execute_records(export_only=True)`. `preparadas` são as
    entradas com as convenções de base resolvidas, por chave; `registo` as entradas
    do registo, com o nome atribuído; `verificacao` os resultados da verificação da
    nomeação sobre todo o registo."""
    por_chave = {r["chave"]: r for r in verificacao}
    documentos = []
    for chave, entrada in registo.items():
        if chave not in preparadas:
            continue
        nome = nome_atribuido(entrada)
        documentos.append((preparadas[chave], nome, _motivo_nomeacao(nome, por_chave.get(chave))))
    resultado = gerar(documentos, carregar_tabelas(Path(raiz) / VOCABULARIOS))
    return escrever(Path(raiz) / PASTA, resultado), resultado


def regenerar(raiz: Path, registo_path: Path | None = None, siglas: Path | None = None,
              ambitos: Path | None = None, esquema: str | None = None) -> tuple[list[Path], Resultado]:
    """Volta a gerar os XLSX sem renomear nem copiar, com a verificação da nomeação."""
    from .naming import export_maxqda

    raiz = Path(raiz)
    return export_maxqda(registo_path or raiz / "0_gestao/catalogo/registo_bte.jsonl", raiz,
                         siglas or raiz / "0_gestao/vocabularios/siglas.csv",
                         ambitos or raiz / "0_gestao/vocabularios/empregadores_ambito.csv",
                         scheme=esquema or nomeacao.ESQUEMA_POR_OMISSAO)


def texto_resumo(caminhos: list[Path], resultado: Resultado) -> str:
    """A pasta dos XLSX, os documentos de cada um e as linhas em `Revisao`."""
    pasta = caminhos[0].parent if caminhos else PASTA
    partes = [f"{tip} {len(resultado.linhas.get(tip, []))}" for tip in COLUNAS]
    texto = (f"Variáveis MAXQDA em {pasta}: documentos por tipologia " + ", ".join(partes)
             + f". Linhas em Revisao: {len(resultado.revisao)}.")
    tabelas_ignoradas = [r["Motivo"] for r in resultado.revisao if r.get("Variável", "").endswith(".csv")]
    if tabelas_ignoradas:
        texto += " ATENÇÃO: " + " ".join(tabelas_ignoradas)
    return texto


def gerar_e_resumir(raiz: Path, registo_path: Path | None = None, siglas: Path | None = None,
                    ambitos: Path | None = None, esquema: str | None = None
                    ) -> tuple[list[Path], Resultado, str]:
    """A função do comando `crl-md maxqda-variables` e da ação da janela."""
    caminhos, resultado = regenerar(raiz, registo_path, siglas, ambitos, esquema)
    return caminhos, resultado, texto_resumo(caminhos, resultado)

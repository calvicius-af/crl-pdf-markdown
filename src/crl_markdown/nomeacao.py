"""Nomeação dos documentos recolhidos no esquema de nomes do RNC.

Portado de crl-app-cct (cct/nomeacao.py, commit 5fd8ae8). Corre offline e pode
repetir-se: lê o registo da recolha, deriva as siglas dos outorgantes e copia
cada PDF para uma pasta plana da sua família. Esquema por omissão `crl2026`
(30/11/2026, docs/README_Organizacao_pastas_sharepoint.md, secção 4):

    bte_2026/convencoes/2026_31_P_C_377_027251_ACRAL-CESP.pdf
    bte_2026/portarias_extensao/2026_01_P_E_001_027157_193-2025_AAROEDSL-SETAAB.pdf
    bte_2026/acordos_adesao/2026_02_S_D_033_016517_121-2025_IGCP-SBSTMS.pdf

`{ANO}_{NN}_{ÂMBITO}_{FAMÍLIA}_{SEQ}_{OBRA}[_{VERSÃO}]_{SIGLA1}-{SIGLA2}`, até 63
caracteres (limite do MAXQDA). Os esquemas `adr0022` (subpastas PRI/SPE/APU,
`2026_BTE_31_PRI_377_CCT_27251_ACRAL-CESP+3`) e `v4` continuam disponíveis.
Um nome atribuído não muda, nem quando o esquema muda. Relações exatas e
rótulos documentais derivados não exigem confirmação; identidades ausentes,
contraditórias ou explicitamente recusadas continuam `por_confirmar`.
"""

import csv
import re
import unicodedata
from pathlib import Path

from . import ambito as mod_ambito
from . import tipologias
from .recolha import Registo, familia, sem_acentos

# O siglas.csv da equipa, na pasta de trabalho (não vem no repositório). Uma
# sigla confirmada uma vez não volta a ser perguntada.
SIGLAS_EQUIPA = Path("siglas.csv")
# As siglas do registo de organizações da DGERT, versionadas com o código.
SIGLAS_DGERT = Path(__file__).resolve().parent / "vocabularios" / "siglas_organizacoes.csv"
SIGLAS_CONSOLIDADAS = Path(__file__).resolve().parent / "vocabularios" / "siglas.csv"
ESQUEMAS = ("crl2026", "adr0022", "v4")
# Esquema por omissão desde 30/11/2026 (docs/README_Organizacao_pastas_sharepoint.md, 4.1).
ESQUEMA_POR_OMISSAO = "crl2026"

MAX_SIGLAS = 2  # a primeira patronal e a primeira sindical; o resto em "+N"

# Quarto campo do nome nas famílias que não são convenção: o tipo, num
# vocabulário fechado. Um tipo fora dele não é forçado num nome; fica por
# confirmar, para decisão registada (ADR-0022, «Revisitar quando»).
#
# Acórdãos: decisão da equipa de 2026-10-09. Família própria; `JUR`
# (jurisprudência), e não `AC`, para não se confundir com ACT nem com acordo.
QUARTO_CAMPO_TIPO = {
    "extensao": ("PE", "PCT", "PRT"),
    "adesao": ("AA",),
    "acordao": ("JUR",),
    "aviso": ("AVISO", "AV"),
    "cessacao": ("CES-VIG",),
}
# Tipos que o índice escreve por extenso → código do quarto campo.
TIPO_POR_EXTENSO = {"ADESAO": "AA", "ACORDAO": "JUR"}

# Cada família tem a sua pasta; o âmbito só subdivide as convenções, que são o
# que o pipeline temático lê. Portarias, adesões e acórdãos referem-se a uma
# convenção, mas não têm o articulado que a codificação pressupõe.
PASTA_FAMILIA = {
    "convencao": "convencoes",
    "extensao": "portarias_extensao",
    "adesao": "acordos_adesao",
    "acordao": "acordaos",
    "cessacao": "cessacoes_vigencia",
    "aviso": "avisos",
}
PASTA_FAMILIA_DESCONHECIDA = "por_classificar"
FAMILIAS_COM_AMBITO = frozenset({"convencao"})
# O rótulo editorial AVISO não elimina o documento nem o seu conteúdo.
FAMILIAS_SO_METADADO = frozenset()

# Estados da nomeação em que o PDF já tem nome atribuído; fonte única para a
# nomeação, as comparações e as variáveis MAXQDA.
ESTADOS_COM_NOME = frozenset({"nomeado", "ja_existente", "conflito"})
ESTADOS_COM_FICHEIRO = {"descarregado", "ja_existente", "inalterado"}

MAX_NOME = 63  # limite de nome de documento do MAXQDA
# Igual ao limite da lista_siglas_global para JF, UF e CM: a sigla de uma
# freguesia com o distrito (JF-AGUALONGA-VIANA-DO-CASTELO) chega aos 25.
MAX_SIGLA = 25
# Sigla inventada a partir do nome quando o vocabulário não tem nenhuma.
MAX_SIGLA_DERIVADA = 20


class NomeRNCInvalido(ValueError):
    """Os metadados não permitem um nome íntegro: falta um campo estrutural
    (código da convenção de base, referência da portaria, tipo conhecido) ou o
    nome não cabe no limite sem cortar a cabeça. O ficheiro não é escrito."""


# `CCT-ALT.20250708.321/2025` → tipo, data, sequencial/ano do documento referido.
RE_ALTERA = re.compile(
    r"^\s*(?P<tipo>[A-Z][A-Z-]*)\.\s*(?P<data>\d{8})\.(?P<seq>\d+)/(?P<ano>\d{4})\s*$"
)

# «Portaria n.º 452/2025», «Portaria n.º 50-A/2025», «Portaria nº 7/2026».
RE_PORTARIA = re.compile(
    r"\bPortaria\s+n\.?\s*[º°o]?\s*(?P<num>\d{1,4})"
    r"(?:\s*-\s*(?P<suf>[A-Za-z]))?\s*/\s*(?P<ano>\d{4})\b"
    r"(?:/(?P<serie>[12]))?(?![\d/])",
    re.IGNORECASE,
)

LIGACOES = {"de", "do", "da", "dos", "das", "e", "em", "a", "o", "as", "os",
            "no", "na", "nos", "nas", "para", "com", "ao", "aos", "à", "às"}  # fmt: skip
FORMA_JURIDICA = {"sa", "s", "lda", "ldª", "l", "da", "unipessoal", "crl",
                  "sarl", "sgps", "inc", "sucursal", "limitada",
                  "sociedade", "em", "ea", "eim", "ldas"}  # fmt: skip
# Palavras que quase todas as organizações têm e que não distinguem ninguém.
GENERICOS = {"sindicato", "sindicatos", "sindical", "sindicais", "associacao",
             "associacoes", "federacao", "confederacao", "uniao", "nacional",
             "nacionais", "trabalhadores", "trabalhadoras", "profissionais",
             "portugues", "portuguesa", "portugueses", "portugal"}  # fmt: skip

RE_PARENTESES = re.compile(r"\(([^)]{2,30})\)")
RE_FORMA_NO_FIM = re.compile(
    r"(?:(?:,\s*|\s+)(?:S\.?\s*A\.?|L\.?da\.?|Lda|CRL|E\.?\s*P\.?\s*E\.?|E\.?\s*M\.?"
    r"|E\.?\s*I\.?\s*M\.?|Unipessoal))+\s*$",
    re.IGNORECASE,
)
RE_FIM_APOS_TRACO = re.compile(r"[-–—]\s*([^-–—,;()]{2,30})\s*$")
RE_INICIO_ANTES_TRACO = re.compile(r"^\s*([^-–—,;()]{2,30}?)\s*[-–—]\s")
RE_ENTRE_TRACOS = re.compile(r"[-–—]\s*([^-–—,;()]{2,30}?)\s*(?=[-–—]|$)")
RE_PARTES_TITULO = re.compile(
    r"\bentre\s+(?:(?:as|os|a|o)\s+)?(?P<a>.+?)\s+e\s+(?:as|os|a|o)\s+(?P<b>.+?)\s*$",
    re.IGNORECASE | re.DOTALL,
)


# ------------------------------------------------------------------- siglas


def _e_sigla(token: str) -> bool:
    """'ACRAL' e 'AEVP' sim; 'Sindicato' e 'L.da' não."""
    limpo = re.sub(r"[^A-Za-z0-9]", "", sem_acentos(token))
    if len(limpo) < 2 or len(limpo) > MAX_SIGLA:
        return False
    letras = [c for c in limpo if c.isalpha()]
    return bool(letras) and all(c.isupper() for c in letras)


def _limpar_sigla(token: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", sem_acentos(token))


def normalizar_sigla(valor: str) -> str:
    """A sigla como entra no nome: só letras e algarismos, sem acentos."""
    return _limpar_sigla(valor)[:MAX_SIGLA]


def chave_entidade(nome: str) -> str:
    """A regra única de «a mesma entidade» na tabela de siglas."""
    return "".join(c.lower() for c in sem_acentos(nome or "") if c.isalnum())


def chave_grafia(nome: str) -> str:
    """Chave que conserva acentos e espaços entre palavras.

    Serve só para separar entidades que a `chave_entidade` junta: topónimos que
    diferem num acento ou num espaço (Lousa e Lousã, Agualonga e Água Longa)
    são freguesias diferentes. Os pontos desaparecem («E.P.E.» = «EPE»); a
    restante pontuação e os hífenes contam como espaço."""
    texto = unicodedata.normalize("NFC", nome or "").casefold().replace(".", "")
    return " ".join("".join(c if c.isalnum() else " " for c in texto).split())


RE_UNIAO_FREGUESIAS = re.compile(r"^uni[aã]o\s+das\s+freguesias\s+", re.IGNORECASE)
RE_PARENTESES_TODOS = re.compile(r"\([^)]*\)")


def chave_equivalente(nome: str) -> str:
    """Chave da regra de equivalência (decisão de 2026-11-27).

    Junta grafias do mesmo nome que a `chave_entidade` separa: sem a forma
    jurídica no fim («Águas do Norte, SA» = «Águas do Norte»), sem o texto
    entre parênteses, sem palavras de ligação («Freguesia da Barrosa» =
    «Freguesia de Barrosa») e com «União das freguesias de A e B» igual a
    «Freguesia de A e B». Só decide quando aponta para uma única sigla."""
    texto = RE_PARENTESES_TODOS.sub(" ", nome or "")
    texto = RE_UNIAO_FREGUESIAS.sub("freguesia de ", texto.strip())
    texto = RE_FORMA_NO_FIM.sub("", texto.strip(" .;,"))
    palavras = re.split(r"[^0-9a-z]+", sem_acentos(texto).lower())
    return " ".join(p for p in palavras if p and p not in LIGACOES)


class TabelaSiglas(dict):
    """Valores seguros e identidades recusadas, para não reabrir um fallback literal."""

    def __init__(self):
        super().__init__()
        self.nomes_pendentes = set()
        self.siglas_pendentes = set()
        self.rotulos = {}
        self.permitir_rotulos = False
        self.siglas_recusadas = set()
        # Nomes cuja chave_entidade colide mas cuja grafia exata distingue a
        # entidade: {chave_grafia: sigla}.
        self.por_grafia = {}
        # {chave_equivalente: {siglas}} das linhas utilizáveis; só serve
        # quando o conjunto tem uma sigla.
        self.equivalentes = {}
        # Chaves de equivalência de nomes pendentes ou ambíguos: a regra não
        # decide por elas (decisão de 2026-11-27, revisão do PR #24).
        self.equivalentes_pendentes = set()
        # {chave_grafia: {id_entidade}} lidos da coluna fonte do siglas.csv
        # gerado («lista_siglas_global.csv/linha N/ID»).
        self.ids_por_grafia = {}


def informacao(texto):
    return "INFORMAÇÃO: " + texto


def avisos_bloqueantes(avisos):
    """Uma observação de proveniência não é um pedido de decisão humana."""
    return [aviso for aviso in avisos if not aviso.startswith("INFORMAÇÃO: ")]


def _camel(nome: str, max_chars: int = MAX_SIGLA_DERIVADA) -> str:
    """Recurso quando não há sigla: 'Águas do Norte' → 'AguasNorte'."""
    uteis = []
    for bruto in re.split(r"[^\wÀ-ÿ]+|_+", sem_acentos(nome)):
        baixo = bruto.lower()
        if not bruto or len(bruto) < 2:
            continue
        if baixo in LIGACOES or baixo in FORMA_JURIDICA:
            continue
        uteis.append(bruto if bruto.isupper() else bruto.capitalize())
    distintivas = [p for p in uteis if p.lower() not in GENERICOS]
    saida = ""
    for p in (distintivas or uteis)[:4]:
        if len(saida) + len(p) > max_chars and saida:
            break
        saida += p
    return saida[:max_chars] or "SemNome"


def sigla(nome: str, tabela: dict[str, str] | None = None) -> tuple[str, str | None]:
    """Sigla de um outorgante. Devolve (sigla, aviso); há aviso quando é derivada."""
    nome = (nome or "").strip(" .;,")
    nome = re.sub(r"\s+e\s+outr[ao]s?\s*$", "", nome, flags=re.IGNORECASE)
    if not nome:
        return "", "outorgante vazio"
    if tabela is not None:
        chave = chave_entidade(nome)
        if chave in tabela:
            return tabela[chave], None
        grafia = chave_grafia(nome)
        if grafia in getattr(tabela, "por_grafia", {}):
            return tabela.por_grafia[grafia], None
        if chave in getattr(tabela, "rotulos", {}):
            return tabela.rotulos[chave], informacao(
                f"rótulo documental derivado de «{nome}»; não é uma sigla oficial confirmada")
        if chave in getattr(tabela, "nomes_pendentes", set()):
            return _camel(nome), f"sigla de «{nome[:60]}» pendente ou ambígua no vocabulário — confirmar"
        equivalente = chave_equivalente(nome)
        equivalentes = getattr(tabela, "equivalentes", {}).get(equivalente, set())
        if equivalente in getattr(tabela, "equivalentes_pendentes", set()) or len(equivalentes) > 1:
            # A equivalência não distingue a entidade: há outra pendente ou
            # ambígua com o mesmo nome (Mosteiro e Mosteirô), ou mais de uma.
            return _camel(nome), (f"sigla de «{nome[:60]}» ambígua por equivalência com nomes da lista "
                                  "— confirmar")
        if len(equivalentes) == 1:
            return next(iter(equivalentes)), informacao(
                f"sigla da lista por equivalência de nome com «{nome[:60]}»")
    # A forma jurídica no fim esconde a sigla que vem antes dela:
    # «Imprensa Nacional - Casa da Moeda, SA - INCM, SA» tem a sigla INCM.
    sem_forma = RE_FORMA_NO_FIM.sub("", nome)
    for texto in dict.fromkeys((nome, sem_forma)):
        for regex in (RE_PARENTESES, RE_FIM_APOS_TRACO, RE_INICIO_ANTES_TRACO, RE_ENTRE_TRACOS):
            for m in regex.finditer(texto):
                if _e_sigla(m.group(1)):
                    literal = _limpar_sigla(m.group(1))
                    if literal.casefold() in getattr(tabela, "siglas_recusadas", set()):
                        return literal, f"sigla literal {literal} pendente ou ambígua no vocabulário — confirmar"
                    return literal, None
    if getattr(tabela, "permitir_rotulos", False):
        return _camel(nome), informacao(
            f"rótulo documental derivado de «{nome}»; não é uma sigla oficial confirmada")
    return _camel(nome), f"sigla derivada de «{nome[:60]}» — confirmar"


def e_sindical(nome: str) -> bool:
    """Designações sindicais expressas; uma federação patronal não é sindicato."""
    nome = sem_acentos(nome).lower()
    return "sindic" in nome or any(designacao in nome for designacao in (
        "federacao dos engenheiros", "federacao nacional da educacao",
        "federacao nacional dos professores"))


def _partes_do_titulo(titulo: str) -> list[str]:
    """'Contrato coletivo entre a X e o Y' → ['X', 'Y'] (para as retificações)."""
    texto = re.sub(r"\s+", " ", titulo or "")
    texto = re.split(r"\s[-–—]\s(?:Retifica|Altera|Aviso|Texto consolidado)", texto,
                     maxsplit=1, flags=re.IGNORECASE)[0]
    m = RE_PARTES_TITULO.search(texto)
    if not m:
        return []
    partes = []
    for lado in (m.group("a"), m.group("b")):
        lado = re.sub(r"\s+e\s+outr[ao]s?\s*$", "", lado, flags=re.IGNORECASE)
        partes.append(lado.strip(" .,;"))
    return [p for p in partes if p]


def separar_outorgantes(outorgantes: str, titulo: str = "") -> tuple[list[str], list[str]]:
    """Divide os outorgantes em (patronais, sindicais)."""
    nomes = [n.strip() for n in re.split(r"[;\n]", outorgantes or "") if n.strip()]
    if not nomes:
        nomes = _partes_do_titulo(titulo)
    return [n for n in nomes if not e_sindical(n)], [n for n in nomes if e_sindical(n)]


def _outorgantes_escolhidos(entrada: dict, maximo: int = MAX_SIGLAS):
    """Os outorgantes que entram no nome, todos os outorgantes, e os avisos."""
    avisos: list[str] = []
    nomes = list(dict.fromkeys(n.strip() for n in re.split(r"[;\n]", entrada.get("outorgantes") or "") if n.strip()))
    if not nomes:
        nomes = _partes_do_titulo(entrada.get("titulo", ""))
        if nomes:
            avisos.append(informacao("outorgantes lidos dos dois lados explícitos do título"))
    if not nomes:
        return [], [], avisos + ["sem outorgantes no índice nem no título"]
    patronais = [n for n in nomes if not e_sindical(n)]
    sindicais = [n for n in nomes if e_sindical(n)]
    if patronais and sindicais:
        escolhidos = [patronais[0], sindicais[0]][:maximo]
    else:
        escolhidos = nomes[:maximo]
        lado = "patronal" if patronais else "sindical"
        avisos.append(informacao(
            f"só há partes do lado {lado} — o nome usa as {len(escolhidos)} "
            "primeira(s) pela ordem do índice"
        ))
    return escolhidos, nomes, avisos


def siglas_outorgantes(entrada: dict, tabela: dict[str, str] | None = None):
    """A primeira sigla patronal e a primeira sindical, e quantas partes sobram."""
    escolhidos, nomes, avisos = _outorgantes_escolhidos(entrada)
    if not nomes:
        return [], 0, avisos
    siglas: list[str] = []
    for nome in escolhidos:
        valor, aviso = sigla(nome, tabela)
        if aviso:
            avisos.append(aviso)
        if valor:
            siglas.append(valor)
    return siglas, max(0, len(nomes) - len(siglas)), avisos


COLUNAS_NOME = ("nome", "nome_completo", "denominacao", "denominacao_da_organizacao", "organizacao")
COLUNAS_SIGLA = ("sigla", "acronimo", "sigla_canonica")
COLUNA_ORIGEM = "origem_sigla"


def ler_texto_csv(caminho: Path) -> str:
    """Texto de um CSV da equipa: UTF-8 (com ou sem BOM) ou, se não for, cp1252.

    O Excel em Windows guarda «CSV (separado por ponto e vírgula)» em cp1252."""
    dados = Path(caminho).read_bytes()
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252")


def carregar_siglas(caminho: Path) -> dict[str, str]:
    """Tabela de siglas → {nome normalizado: sigla}.

    Aceita `nome;sigla` sem cabeçalho (o siglas.csv da equipa) ou um CSV com
    cabeçalho, com as colunas encontradas pelo nome (o
    `vocabularios/siglas_organizacoes.csv`). Separador `;`, UTF-8 com ou sem BOM.
    """
    tabela = TabelaSiglas()
    texto = ler_texto_csv(caminho)
    linhas = [
        linha
        for linha in csv.reader(texto.splitlines(), delimiter=";")
        if linha and linha[0].strip()
    ]
    if not linhas:
        return tabela
    i_nome, i_sigla = 0, 1
    cabecalho = [
        re.sub(r"[^a-z0-9]+", "_", sem_acentos(c).strip().lower()).strip("_") for c in linhas[0]
    ]
    tem_cabecalho = any(c in COLUNAS_NOME for c in cabecalho)
    if tem_cabecalho:
        i_nome = next(i for i, c in enumerate(cabecalho) if c in COLUNAS_NOME)
        candidatos = [i for i, c in enumerate(cabecalho) if c in COLUNAS_SIGLA]
        if not candidatos:
            return tabela
        i_sigla = candidatos[0]
        linhas = linhas[1:]
    i_estado = cabecalho.index("estado") if tem_cabecalho and "estado" in cabecalho else None
    claims = {}
    grafias = {}
    grafias_pendentes = {}
    i_origem = (
        cabecalho.index(COLUNA_ORIGEM) if tem_cabecalho and COLUNA_ORIGEM in cabecalho else None
    )
    i_responsavel = cabecalho.index("responsavel") if tem_cabecalho and "responsavel" in cabecalho else None
    i_fonte = cabecalho.index("fonte") if tem_cabecalho and "fonte" in cabecalho else None
    tabela.permitir_rotulos = i_origem is not None
    automaticas = {}
    recusados = set()
    for linha in linhas:
        if max(i_nome, i_sigla) >= len(linha):
            continue
        nome = chave_entidade(linha[i_nome])
        valor = normalizar_sigla(linha[i_sigla])
        if i_fonte is not None and i_fonte < len(linha) and linha[i_fonte].count("/") >= 2:
            tabela.ids_por_grafia.setdefault(chave_grafia(linha[i_nome]), set()).add(
                linha[i_fonte].rsplit("/", 1)[1].strip())
        origem = linha[i_origem].strip().lower().split("+")[0] if i_origem is not None and i_origem < len(linha) else ""
        automatica = i_responsavel is None or i_responsavel >= len(linha) or not linha[i_responsavel].strip()
        estado = linha[i_estado].strip().lower() if i_estado is not None and i_estado < len(linha) else ""
        # As propostas geradas pelo programa não são recusas humanas. Podem
        # servir como rótulos legíveis, sem as promover a siglas oficiais.
        if origem in {"indice", "lista_equipa", "recurso"} and automatica and estado != "confirmada":
            automaticas[nome] = _camel(linha[i_nome])
            continue
        # Uma sigla literal pertence à denominação completa, mesmo que outra
        # entidade use a mesma sigla. O IDDocumento distingue os ficheiros.
        if (origem in {"indice_literal", "registo", "derivada", "correspondencia_exata", "nome_completo_exato"}
                and estado in {"documentada", "ambigua"} and valor and automatica):
            claims.setdefault(nome, set()).add(valor)
            grafias.setdefault(nome, {}).setdefault(chave_grafia(linha[i_nome]), set()).add(valor)
            continue
        if i_estado is not None and (i_estado >= len(linha) or linha[i_estado].strip().lower() not in {"confirmada", "documentada"}):
            tabela.nomes_pendentes.add(nome)
            recusados.add(nome)
            grafias_pendentes.setdefault(nome, set()).add(chave_grafia(linha[i_nome]))
            tabela.equivalentes_pendentes.add(chave_equivalente(linha[i_nome]))
            if valor:
                tabela.siglas_pendentes.add(valor.casefold())
                if not origem or not automatica:
                    tabela.siglas_recusadas.add(valor.casefold())
            continue
        if nome and valor:
            claims.setdefault(nome, set()).add(valor)
            grafias.setdefault(nome, {}).setdefault(chave_grafia(linha[i_nome]), set()).add(valor)
            tabela.equivalentes.setdefault(chave_equivalente(linha[i_nome]), set()).add(valor)
    for nome, valores in claims.items():
        if len(valores) != 1:
            tabela.nomes_pendentes.add(nome)
            por_grafia = grafias.get(nome, {})
            # Grafias diferentes, cada uma com uma só sigla: entidades distintas
            # (freguesias homónimas a menos de um acento). A grafia exata decide;
            # outra grafia do mesmo nome continua pendente.
            if len(por_grafia) == len(valores) and all(len(v) == 1 for v in por_grafia.values()):
                tabela.por_grafia.update({g: next(iter(v)) for g, v in por_grafia.items()})
                continue
            tabela.siglas_pendentes.update(valor.casefold() for valor in valores)
        elif nome not in tabela.nomes_pendentes:
            tabela[nome] = next(iter(valores))
        elif grafias.get(nome) and not set(grafias[nome]) & grafias_pendentes.get(nome, set()):
            # Uma grafia pendente (Mosteiro, sem concelho) não bloqueia outra
            # grafia documentada do mesmo nome (Mosteirô).
            tabela.por_grafia.update({g: next(iter(v)) for g, v in grafias[nome].items()})
    for nome, valor in automaticas.items():
        if nome not in claims and nome not in recusados:
            tabela.nomes_pendentes.discard(nome)
            tabela.rotulos[nome] = valor
    return tabela


def tabela_de_siglas(caminhos=(), *, equipa: Path = SIGLAS_EQUIPA, dgert: bool = True):
    """O siglas.csv da equipa primeiro (ganha), depois os indicados e o da DGERT."""
    ordem = [Path(equipa)] if Path(equipa).is_file() else []
    ordem += [Path(c) for c in caminhos]
    packaged = SIGLAS_CONSOLIDADAS if SIGLAS_CONSOLIDADAS.is_file() else SIGLAS_DGERT
    if dgert and packaged.is_file():
        ordem.append(packaged)
    tabela = TabelaSiglas()
    for caminho in ordem:
        carregada = carregar_siglas(caminho)
        tabela.nomes_pendentes.update(nome for nome in carregada.nomes_pendentes if nome not in tabela)
        tabela.siglas_pendentes.update(carregada.siglas_pendentes)
        tabela.siglas_recusadas.update(carregada.siglas_recusadas)
        tabela.permitir_rotulos |= carregada.permitir_rotulos
        for grafia, valor in carregada.por_grafia.items():
            tabela.por_grafia.setdefault(grafia, valor)
        for chave, valores in carregada.equivalentes.items():
            tabela.equivalentes.setdefault(chave, set()).update(valores)
        tabela.equivalentes_pendentes |= carregada.equivalentes_pendentes
        for grafia, ids in carregada.ids_por_grafia.items():
            tabela.ids_por_grafia.setdefault(grafia, set()).update(ids)
        tabela.rotulos.update({nome: valor for nome, valor in carregada.rotulos.items()
                              if nome not in tabela.nomes_pendentes and nome not in tabela})
        for nome, valor in carregada.items():
            if nome not in tabela.nomes_pendentes:
                tabela.setdefault(nome, valor)
    return tabela


# Origem da sigla de cada entidade. As quatro primeiras resolvem-se sem
# intervenção humana; «por_confirmar» e «derivada» bloqueiam o documento.
ORIGENS_AUTOMATICAS = ("lista", "equivalencia", "literal", "regra")


def origem_sigla(nome: str, tabela) -> tuple[str, str]:
    """(sigla, origem) de um outorgante, com a origem de ORIGENS_AUTOMATICAS,
    «por_confirmar» (pendente ou ambígua na lista) ou «derivada» (adivinhada
    sem regra aceite)."""
    valor, aviso = sigla(nome, tabela)
    if aviso is None:
        limpo = (nome or "").strip(" .;,")
        na_lista = tabela is not None and (
            chave_entidade(limpo) in tabela or chave_grafia(limpo) in getattr(tabela, "por_grafia", {}))
        return valor, "lista" if na_lista else "literal"
    if "ambígua por equivalência" in aviso:
        return valor, "por_confirmar"
    if "por equivalência" in aviso:
        return valor, "equivalencia"
    if "rótulo documental derivado" in aviso:
        return valor, "regra"
    if "pendente ou ambígua" in aviso:
        return valor, "por_confirmar"
    return valor, "derivada"


def _escolhidos(entrada: dict, scheme: str) -> list[str]:
    escolhidos, _nomes, _avisos = _outorgantes_escolhidos(entrada)
    if scheme == "v4":
        escolhidos = list(dict.fromkeys(n.strip() for n in re.split(r"[;\n]", entrada.get("outorgantes") or "") if n.strip()))[:3]
    return escolhidos


def origens_do_documento(entrada: dict, tabela, *, scheme="adr0022") -> list[tuple[str, str, str]]:
    """(outorgante, sigla, origem) dos outorgantes que entram no nome."""
    return [(nome.strip(" .;,"), *origem_sigla(nome, tabela)) for nome in _escolhidos(entrada, scheme)]


def siglas_derivadas(entrada: dict, tabela: dict[str, str] | None = None, *, scheme="adr0022"):
    """(outorgante, sigla sugerida) das siglas do nome que foram adivinhadas."""
    derivadas = []
    for nome in _escolhidos(entrada, scheme):
        valor, aviso = sigla(nome, tabela)
        if aviso and valor and avisos_bloqueantes([aviso]):
            derivadas.append((nome.strip(" .;,"), valor))
    return derivadas


def escrever_siglas_pendentes(pendentes: dict, caminho: Path) -> Path | None:
    """Escreve `nome;sigla;decisao;id_entidade;documentos;atencao` das siglas que bloqueiam documentos.

    O ficheiro é refeito a cada corrida e apagado quando não há pendentes. Para
    aprovar, corrigir a `sigla` se for preciso, escrever `aprovar` em `decisao`
    e correr `scripts/acrescentar_siglas.py --decisoes`, que atualiza a
    lista_siglas_global e regera o siglas.csv. Escreve-se com BOM, para o Excel
    abrir os acentos.
    """
    caminho = Path(caminho)
    if not pendentes:
        caminho.unlink(missing_ok=True)
        return None
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.writer(f, delimiter=";", lineterminator="\n")
        # A mesma sigla sugerida para entidades diferentes daria a dois
        # outorgantes distintos o mesmo nome; assinala-se para decidir.
        por_sigla: dict[str, list[str]] = {}
        for nome, dados in pendentes.items():
            por_sigla.setdefault(dados["sigla"], []).append(nome)
        escritor.writerow(["nome", "sigla", "decisao", "id_entidade", "documentos", "atencao"])
        for nome, dados in sorted(pendentes.items(), key=lambda i: (-len(i[1]["documentos"]), i[0])):
            outros = [n for n in por_sigla[dados["sigla"]] if n != nome]
            atencao = ("mesma sigla sugerida para: " + "; ".join(outros)) if outros else ""
            escritor.writerow([nome, dados["sigla"], "", " ".join(dados.get("ids", ())),
                               " ".join(dados["documentos"]), atencao])
    return caminho


# Colunas da vocabularios/lista_siglas_global.csv, para as entidades novas
# entrarem nela sem conversão.
COLUNAS_LISTA_GLOBAL = (
    "sigla", "nome", "fonte", "categoria", "estado", "codigo_origem", "sigla_unica",
    "id_entidade", "lado", "sigla_mae", "rotulos_crl", "confianca_crl", "revisao",
    "data_atualizacao", "ambito", "ambito_subsetor", "ambito_fundamento", "ambito_confianca")
FONTE_REGRA = "Rótulo por regra (nomeação)"


def escrever_siglas_novas(novas: dict, caminho: Path, *, data: str | None = None) -> Path | None:
    """Escreve as entidades fora da lista que receberam sigla por regra.

    Decisão de 2026-11-27: a sigla derivada do nome é aceite sem revisão,
    para ser estável. O ficheiro tem as colunas da lista_siglas_global e mais
    `documentos`; `scripts/acrescentar_siglas.py --novas` acrescenta-as à lista,
    e a partir daí a sigla é a da lista. Refeito a cada corrida."""
    caminho = Path(caminho)
    if not novas:
        caminho.unlink(missing_ok=True)
        return None
    from datetime import date

    data = data or date.today().isoformat()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=(*COLUNAS_LISTA_GLOBAL, "documentos"),
                                  delimiter=";", lineterminator="\n")
        escritor.writeheader()
        for nome, dados in sorted(novas.items(), key=lambda i: (-len(i[1]["documentos"]), i[0])):
            origem = "sigla escrita no nome" if dados.get("origem") == "literal" else "derivada do nome"
            escritor.writerow({
                "sigla": dados["sigla"], "nome": nome, "fonte": FONTE_REGRA,
                "categoria": f"Entidade nova ({origem})", "estado": "Em uso", "sigla_unica": "VERDADEIRO",
                "data_atualizacao": data, "documentos": " ".join(dados["documentos"])})
    return caminho


# ------------------------------------------------------------------- campos


def sequencial_bte(entrada: dict) -> int | None:
    """O «377» de `ID: 377/2026`: a posição do documento na série anual do BTE."""
    bruto = str(entrada.get("id_dgert") or "").strip()
    m = re.match(r"^\s*(\d+)\s*/\s*(\d{4})\s*$", bruto)
    if m:
        return int(m.group(1))
    return int(bruto) if re.match(r"^\d+$", bruto) else None


def tipo_normalizado(tipo: str | None) -> str:
    """`CCT-ALT-RECT` a partir do que vier no índice; `SEMTIPO` se vier vazio."""
    limpo = re.sub(r"[^A-Z0-9-]", "", sem_acentos(tipo or "").upper())
    limpo = re.sub(r"-{2,}", "-", limpo).strip("-")
    return limpo or "SEMTIPO"


def referencia_portaria(entrada: dict) -> tuple[int, str, int] | None:
    """`(número, sufixo, ano do DR)` da portaria, ou `None` se não for certo."""
    ano_bte = int(entrada.get("ano") or 0)
    for fonte in (entrada.get("portaria_dr"), entrada.get("em_vigor"), entrada.get("titulo")):
        texto = str(fonte or "").strip()
        if not texto:
            continue
        m = RE_PORTARIA.search(texto if "ortaria" in texto else f"Portaria n.º {texto}")
        if not m:
            continue
        if re.match(r"\s*/", texto[m.end():]):
            raise NomeRNCInvalido("Referência de portaria com segmento adicional; confirme a representação completa.")
        numero, ano_dr = int(m.group("num")), int(m.group("ano"))
        # A portaria sai no DR antes de ser publicitada no BTE.
        if numero == 0 or (ano_bte and ano_dr > ano_bte):
            return None
        return numero, (m.group("suf") or "").upper(), ano_dr
    return None


def serie_portaria(entrada):
    for fonte in (entrada.get("portaria_dr"), entrada.get("em_vigor"), entrada.get("titulo")):
        match = RE_PORTARIA.search(str(fonte or ""))
        if match:
            return match.group("serie") or ""
    return ""


def ambito_documento(entrada, vocabulario=None):
    """O regime explícito do documento prevalece sobre a forma do empregador."""
    if entrada.get("ambito_documental"):
        return entrada["ambito_documental"], "metadados:" + entrada["regra_tipologia"], None
    titulo = sem_acentos(entrada.get("titulo", "")).lower()
    if tipologias.RE_ACEP_TITULO.search(titulo):
        return "APU", "titulo_acep", None
    patronais = separar_outorgantes(entrada.get("outorgantes", ""), entrada.get("titulo", ""))[0]
    return mod_ambito.classificar_com_ine(patronais[0] if patronais else "",
                                        entrada.get("tipo", ""), vocabulario)


def _codigos(valor) -> list[str]:
    """`"27251; 26760"` → `["27251", "26760"]`, pela ordem, sem repetidos."""
    partes = [p for p in re.split(r"[;,\s]+", str(valor or "").strip()) if p]
    if any(not re.fullmatch(r"\d+", p) for p in partes):
        raise NomeRNCInvalido("Código IRCT inválido; confirme o índice.")
    return list(dict.fromkeys(partes))


def _familia(entrada: dict) -> str:
    return entrada.get("familia") or familia(entrada.get("tipo", "")) or "por_classificar"


def cod_irct_base(entrada: dict) -> str | None:
    """O código IRCT do nome: o próprio numa convenção, o da convenção de base
    nas outras famílias (resolvido por `resolver_convencoes_base`)."""
    campo = "cod_irct" if _familia(entrada) == "convencao" else "cod_irct_base"
    codigos = _codigos(entrada.get(campo))
    if codigos and any(int(codigo) == 0 for codigo in codigos):
        raise NomeRNCInvalido("Código IRCT inválido; não use zero como identidade.")
    if _familia(entrada) == "convencao" and len(codigos) > 1:
        raise NomeRNCInvalido("Múltiplos códigos IRCT na convenção; confirme a identidade documental.")
    return codigos[0] if codigos else None


def resolver_convencoes_base(entradas, regras=None) -> None:
    """Liga cada documento que não é convenção ao código da convenção de base.

    Usa o código associado no índice e cruza-o com referências por tipo e ID
    quando disponíveis. Códigos contraditórios ficam pendentes. Retificações
    herdam os outorgantes da publicação concreta referida, com proveniência.
    """
    entradas = list(entradas)
    tipologias.enriquecer(entradas, regras)
    convencoes: dict[tuple[str, str], list[dict]] = {}
    for e in entradas:
        if _familia(e) != "convencao":
            continue
        m = re.match(r"^\s*(\d+)\s*/\s*(\d{4})\s*$", str(e.get("id_dgert") or ""))
        if m:
            convencoes.setdefault((str(int(m.group(1))), m.group(2)), []).append(e)
    for e in entradas:
        if _familia(e) == "convencao":
            continue
        if e.get("cod_irct_base") and e.get("cod_irct_base_origem") != "cadeia_do_indice":
            e.setdefault("cod_irct_base_origem", "indice")
            continue
        codigos: list[str] = []
        por_resolver: list[str] = []
        for ref in re.split(r"[;\n]", e.get("altera") or ""):
            if not ref.strip():
                continue
            m = RE_ALTERA.match(ref)
            alvos = []
            if m:
                alvos = [
                    c
                    for c in convencoes.get((str(int(m.group("seq"))), m.group("ano")), [])
                    if tipo_normalizado(c.get("tipo")) == m.group("tipo")
                ]
            try:
                cods = _codigos(alvos[0].get("cod_irct")) if len(alvos) == 1 else []
            except NomeRNCInvalido:
                cods = []
            if len(cods) == 1 and int(cods[0]) > 0:
                codigos.append(cods[0])
            else:
                por_resolver.append(ref.strip())
        codigos = list(dict.fromkeys(codigos))
        # CodigoGEPDGERT é a identidade da convenção associada no índice,
        # também nas PE/AA/acórdãos. Não exigir que uma base de outro ano
        # esteja repetida no ficheiro anual para conservar esse dado explícito.
        try:
            diretos = _codigos(e.get("cod_irct"))
        except NomeRNCInvalido as error:
            e["relacao_conflito"] = str(error)
            continue
        if diretos and codigos and set(diretos) != set(codigos):
            e["relacao_conflito"] = "Código IRCT do índice difere do código da convenção referida."
            continue
        if diretos:
            codigos = diretos
            por_resolver = []
        e["cod_irct_base"] = "; ".join(codigos)
        e["cod_irct_base_origem"] = "CodigoGEPDGERT" if diretos else "cadeia_do_indice" if codigos else ""
        e["cod_irct_base_por_resolver"] = "; ".join(por_resolver)

    # As retificações referem a publicação concreta. Herdar desse documento,
    # nunca de outra convenção escolhida apenas pela semelhança do título.
    for _ in range(len(entradas)):
        mudou = False
        for e in entradas:
            if "RECT" not in tipo_normalizado(e.get("tipo")) or e.get("outorgantes"):
                continue
            refs = [RE_ALTERA.fullmatch(ref.strip()) for ref in (e.get("altera") or "").split(";") if ref.strip()]
            alvos = []
            for ref in refs:
                if ref:
                    alvos.extend(c for c in convencoes.get((str(int(ref["seq"])), ref["ano"]), [])
                                 if tipo_normalizado(c.get("tipo")) == ref["tipo"])
            if len(alvos) > 1:
                e["relacao_conflito"] = "Retificação com mais de uma convenção retificada candidata."
                continue
            if len(alvos) != 1 or alvos[0] is e or not alvos[0].get("outorgantes"):
                continue
            base = alvos[0]
            if e.get("cod_irct") and base.get("cod_irct") and e["cod_irct"] != base["cod_irct"]:
                e["relacao_conflito"] = "Retificação e convenção retificada têm códigos IRCT diferentes."
                continue
            e["outorgantes"] = base["outorgantes"]
            e["outorgantes_origem"] = "convencao_retificada:" + base["chave"]
            mudou = True
        if not mudou:
            break
    for e in entradas:
        if (e["familia"] == "cessacao" or e["regra_tipologia"].startswith("aviso_")) and not e.get("outorgantes"):
            nomes = _partes_do_titulo(e.get("titulo", ""))
            if nomes:
                e["outorgantes"] = "; ".join(nomes)
                e["outorgantes_origem"] = "titulo_partes_explicitas"
        if _familia(e) == "acordao" and not e.get("outorgantes"):
            # Papéis processuais expressos no título, sem inferir outorgantes
            # pela mera presença de uma sigla no texto do acórdão.
            match = re.search(r"\bAutor\s+(.+?)\s+e\s+a\s+R[ée]\s+(.+?),\s+no\s+dia\b",
                              e.get("titulo", ""), re.IGNORECASE)
            if match:
                e["outorgantes"] = match[2] + "; " + match[1]
                e["outorgantes_origem"] = "titulo_papeis_processuais"
        reference = referencia_portaria(e) if _familia(e) == "extensao" else None
        if reference:
            match = RE_PORTARIA.search(str(e.get("em_vigor") or ""))
            if match:
                e["portaria_dr"] = match[0]
                e["portaria_dr_origem"] = "DocumentosEmVigor"
                date = re.search(r"Diario da Republica.+?\bde\s+(\d{4}-\d{2}-\d{2})",
                                 sem_acentos(e.get("em_vigor", "")), re.IGNORECASE)
                if date:
                    e["data_publicacao_dr"] = date[1]


# ------------------------------------------------------------- crl2026

LETRA_AMBITO = {"PRI": "P", "SPE": "S", "APU": "A"}
LETRA_FAMILIA = {"convencao": "C", "extensao": "E", "adesao": "D",
                 "cessacao": "X", "acordao": "J", "aviso": "V"}
# Atos que se aplicam a uma versão concreta da convenção: a referência dessa
# versão (SEQ e ano da DGCP) entra no nome, para sobreviver à perda de metadados.
FAMILIAS_COM_VERSAO = frozenset({"extensao", "adesao"})
SUBTIPOS_COM_VERSAO = frozenset({"RECT", "DELI"})
RE_REF_DGCP = re.compile(r"\.(\d+)/(\d{4})\b|\((\d+)/(\d{4})\)")


def obra(codigo: str) -> str:
    """Identificador da convenção no esquema crl2026.

    `27251` → `027251`; `ACEP1-2026` → `EP001-2026`; `ACCE57-2025` → `CE057-2025`;
    `ACCG1-2009` → `CG001-2009` (issue #45).
    Outros identificadores ficam como estão."""
    codigo = str(codigo).strip()
    if re.fullmatch(r"\d+", codigo):
        return f"{int(codigo):06d}"
    m = re.fullmatch(r"AC(EP|CE|CG)(\d+)-(\d{4})", codigo)
    if m:
        return f"{m[1]}{int(m[2]):03d}-{m[3]}"
    return codigo


def referencias_dgcp(texto) -> list[tuple[int, int]]:
    """`(seq, ano)` das publicações do BTE referidas num texto do índice
    (`CCT-ALT.20250429.193/2025` ou `(193/2025)`), da mais recente para a mais
    antiga, sem repetidos. Partilhado pela nomeação e pelas variáveis MAXQDA."""
    refs = {(int(a or c), int(b or d)) for a, b, c, d in RE_REF_DGCP.findall(str(texto or ""))}
    return sorted(refs, key=lambda r: (r[1], r[0]), reverse=True)


def versoes_abrangidas(entrada: dict) -> list[tuple[int, int]]:
    """`(seq, ano)` das publicações referidas em DocAlteradosPorEste e em vigor,
    da mais recente para a mais antiga, sem repetidos."""
    for campo in ("altera", "em_vigor"):  # o em vigor só quando a cadeia não refere nada
        refs = referencias_dgcp(entrada.get(campo))
        if refs:
            return refs
    return []


RE_NOME_CRL2026 = re.compile(r"^\d{4}_\d{2}_[PSA]_[CEDXJV]_\d{3}_")


def esquema_do_nome(nome: str) -> str:
    """`crl2026` se o nome segue esse esquema; `anterior` nos restantes casos."""
    return "crl2026" if RE_NOME_CRL2026.match(str(nome or "")) else "anterior"


def leva_versao(familia_doc: str, tipo: str) -> bool:
    return familia_doc in FAMILIAS_COM_VERSAO or (
        familia_doc == "convencao" and bool(SUBTIPOS_COM_VERSAO & set(tipo.split("-")[1:])))


def completa_ou_parcial(entrada: dict) -> str:
    """C quando a publicação traz o texto integral; P nos restantes casos."""
    tipo = tipo_normalizado(entrada.get("tipo_documental") or entrada.get("tipo"))
    if _familia(entrada) != "convencao":
        return ""
    if "-" not in tipo or entrada.get("texto_consolidado"):
        return "C"
    return "P"


def data_publicacao(entrada: dict) -> str:
    """Data do BTE no formato AAAAMMDD; vazio se o índice não a trouxer."""
    valor = entrada.get("data_bte") or ""
    if hasattr(valor, "strftime"):
        return valor.strftime("%Y%m%d")
    texto = str(valor).strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", texto)
    if m:
        return m[1] + m[2] + m[3]
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", texto)
    if m:
        return m[3] + m[2] + m[1]
    return ""


def chave_versao(entrada: dict, codigo_obra: str) -> str:
    """Chave da versão: obra, data de publicação AAAAMMDD e C ou P.

    `027251-20260822C`. Só para convenções que são versões: retificações e
    deliberações não são versões e ficam com a chave vazia (README de
    organização, secção 4.7). Vazia também sem obra ou sem data no índice."""
    fam = _familia(entrada)
    tipo = tipo_normalizado(entrada.get("tipo_documental") or entrada.get("tipo"))
    data = data_publicacao(entrada)
    if fam != "convencao" or leva_versao(fam, tipo) or not codigo_obra or not data:
        return ""
    return f"{codigo_obra}-{data}{completa_ou_parcial(entrada)}"


def desambiguar_versoes(versoes: dict[str, tuple[str, int]]) -> dict[str, str]:
    """`{chave: (versão, seq)}` → `{chave: versão}` sem repetidos.

    Duas publicações-versão da mesma obra no mesmo dia (acordos paralelos com o
    mesmo código DGERT) levam ambas o SEQ antes da letra: `044980-20260108-018P`.
    O caso decide-se pela obra e pela data, sem a letra C ou P."""
    contagem: dict[str, int] = {}
    for versao, _seq in versoes.values():
        if versao:
            contagem[versao[:-1]] = contagem.get(versao[:-1], 0) + 1
    resultado = {}
    for chave, (versao, seq) in versoes.items():
        if versao and contagem[versao[:-1]] > 1:
            versao = f"{versao[:-1]}-{seq:03d}{versao[-1]}"
        resultado[chave] = versao
    return resultado


def _obra_conhecida(entrada: dict, nome: str, vocabulario_ambito=None) -> str:
    """Obra do nome crl2026 atribuído; sem ele, a que o índice permite calcular."""
    if esquema_do_nome(nome) == "crl2026":
        return nome.split("_")[5]
    try:
        fam = _familia(entrada)
        origem = ambito_documento(entrada, vocabulario_ambito)[1]
        return obra(_codigo_obra(entrada, fam, sequencial_bte(entrada) or 0,
                                 int(entrada.get("ano") or 0), origem, []))
    except (NomeRNCInvalido, ValueError, KeyError):
        return ""


def versoes_do_lote(entradas, nomes: dict[str, str], vocabulario_ambito=None) -> dict[str, str]:
    """Versão de cada entrada com nome crl2026, já sem repetidos.

    A deteção de versões do mesmo dia considera todas as publicações conhecidas
    no registo, nomeadas ou não, para que a chave de uma versão não mude quando
    outra publicação do mesmo dia for descarregada e nomeada mais tarde.
    `nomes` dá o nome atribuído por chave de registo."""
    versoes = {}
    for entrada in entradas:
        codigo = _obra_conhecida(entrada, nomes.get(entrada["chave"]) or "", vocabulario_ambito)
        versoes[entrada["chave"]] = (chave_versao(entrada, codigo), sequencial_bte(entrada) or 0)
    unicas = desambiguar_versoes(versoes)
    return {chave: versao for chave, versao in unicas.items()
            if esquema_do_nome(nomes.get(chave) or "") == "crl2026"}


# --------------------------------------------------------------------- nome


def nome_documento(
    entrada: dict, ordinal: int = 0, tabela: dict[str, str] | None = None, *, vocabulario_ambito=None, scheme="adr0022"
) -> tuple[str, list[str]]:
    """Nome (sem extensão) no esquema do ADR-0022 e os avisos a confirmar.

        convenção   {ANO}_BTE_{NN}_{AMBITO}_{SEQ}_{TIPO}_{CODIRCT}_{SIGLAS}
        portaria    {ANO}_BTE_{NN}_{TIPO}_{SEQ}_{NNNN}-{AAAA}_{CODIRCT}_{SIGLAS}
        adesão      {ANO}_BTE_{NN}_AA_{SEQ}_{CODIRCT}_{SIGLAS}
        acórdão     {ANO}_BTE_{NN}_JUR_{SEQ}_{CODIRCT}_{SIGLAS}

    `ordinal` é conservado apenas na assinatura de compatibilidade; nunca substitui IDDocumento.
    `scheme="v4"` conserva a disposição anterior e até três siglas, para compatibilidade.
    `NomeRNCInvalido` diz que falta um campo estrutural e que o ficheiro não
    pode ser escrito de todo. Sem `vocabulario_ambito`, usa o do pacote.
    """
    if scheme not in ESQUEMAS:
        raise NomeRNCInvalido("Esquema desconhecido; use crl2026, adr0022 ou v4.")
    if vocabulario_ambito is None:
        vocabulario_ambito = mod_ambito.vocabulario_por_omissao()
    avisos: list[str] = []
    if "tipo_documental" not in entrada:
        entrada = {**entrada, **tipologias.classificar(entrada)}
    if entrada.get("relacao_conflito"):
        raise NomeRNCInvalido(entrada["relacao_conflito"])
    ano = int(entrada.get("ano") or 0)
    num_bte = int(entrada.get("num_bte") or 0)
    tipo_bruto = sem_acentos(str(entrada.get("tipo_documental") or entrada.get("tipo") or "")).strip().upper()
    if not re.fullmatch(r"[A-Z]+(?:-[A-Z]+)*", tipo_bruto):
        raise NomeRNCInvalido("Tipo de documento inválido; confirme o índice.")
    tipo = tipo_normalizado(tipo_bruto)
    fam = _familia(entrada)

    identificador = re.fullmatch(r"(\d+)/(\d{4})", str(entrada.get("id_dgert") or "").strip())
    if not identificador or int(identificador[2]) != ano or int(identificador[1]) < 1:
        raise NomeRNCInvalido("IDDocumento ausente ou diferente do ano; confirme o índice.")
    if not 1 <= num_bte <= 99 or not 1900 <= ano <= 2200:
        raise NomeRNCInvalido("Ano ou número do BTE inválido; confirme o índice.")
    seq = int(identificador[1])
    if fam not in {*PASTA_FAMILIA, "aviso"}:
        raise NomeRNCInvalido("Família documental desconhecida; confirme o índice.")
    if fam == "convencao" and not re.fullmatch(r"(?:CCT|ACT|ACTV|AE|ACEP|ACCE|ACCG|DA)(?:-[A-Z]+)*", tipo):
        raise NomeRNCInvalido("Tipo de convenção inválido; confirme o índice.")

    amb, origem, aviso_amb = ambito_documento(entrada, vocabulario_ambito)
    if amb not in mod_ambito.VALORES:
        raise NomeRNCInvalido("Âmbito inválido no vocabulário; use PRI, SPE ou APU.")

    if scheme == "crl2026":
        if aviso_amb and fam in FAMILIAS_COM_AMBITO:
            avisos.append(aviso_amb)
        if tipo == "SEMTIPO":
            avisos.append("tipo de documento vazio no índice — confirmar")
        return _nome_crl2026(entrada, tabela, fam=fam, tipo=tipo, ano=ano, num_bte=num_bte,
                             seq=seq, amb=amb, origem=origem, avisos=avisos)

    if fam in QUARTO_CAMPO_TIPO:
        # O âmbito não entra no nome destas famílias; fica no catálogo.
        quarto = TIPO_POR_EXTENSO.get(tipo.split("-")[0], tipo)
        if fam == "extensao" and tipo.split("-")[0] in QUARTO_CAMPO_TIPO[fam]:
            quarto = tipo.split("-")[0]
        if quarto not in QUARTO_CAMPO_TIPO[fam]:
            raise NomeRNCInvalido(
                f"tipo {tipo} fora do vocabulário do quarto campo "
                f"({', '.join(QUARTO_CAMPO_TIPO[fam])}) — decisão registada necessária"
            )
        miolo = ""
        if fam == "extensao":
            ref = referencia_portaria(entrada)
            if ref is None:
                raise NomeRNCInvalido(
                    "sem número e ano da portaria no Diário da República "
                    "(título ou coluna do índice)"
                )
            numero, sufixo, ano_dr = ref
            miolo = f"_{numero:04d}{sufixo}-{ano_dr:04d}"
            serie = serie_portaria(entrada)
            if serie:
                miolo += "-" + serie

        cod = cod_irct_base(entrada)
        if cod is None:
            if fam in {"aviso", "cessacao"}:
                cod = (_codigos(entrada.get("cod_irct")) or [f"DOC{seq}-{ano}"])[0]
                avisos.append(informacao("publicação autónoma; a ausência de uma base no lote não elimina o PDF"))
            else:
                raise NomeRNCInvalido(
                    "sem código IRCT da convenção de base confirmado (SPEC-0004, passo 0)"
                )
        elif fam != "aviso":
            if entrada.get("cod_irct_base_origem") == "cadeia_do_indice":
                avisos.append(informacao("convenção de base identificada pela referência exata do índice"))
            todos = _codigos(entrada.get("cod_irct_base"))
            if len(todos) > 1:
                avisos.append(informacao(
                    f"refere {len(todos)} convenções ({', '.join(todos)}) — o nome "
                    "leva a primeira; as restantes estão no catálogo"
                ))
    else:
        if aviso_amb:
            avisos.append(aviso_amb)
        if tipo == "SEMTIPO":
            avisos.append("tipo de documento vazio no índice — confirmar")
        quarto, miolo = amb, f"_{tipo}"
        cod = cod_irct_base(entrada)
        if cod is None and entrada.get("referencia_acordo_base"):
            numero, ano_base = entrada["referencia_acordo_base"].split("/")
            cod = f"{entrada['tipo_acordo_base']}{numero}-{ano_base}"
        if cod is None and origem == "titulo_acep":
            ref_apu = re.search(r"acordo coletivo de trabalho n\.?\s*[º°o]?\s*(\d+)/(\d{4})",
                                sem_acentos(entrada.get("titulo", "")), re.IGNORECASE)
            if ref_apu:
                cod = f"ACEP{int(ref_apu[1])}-{ref_apu[2]}"
        if cod is None:
            raise NomeRNCInvalido("Código IRCT ausente; confirme o índice.")

    if scheme == "v4":
        nomes = list(dict.fromkeys(n.strip() for n in re.split(r"[;\n]", entrada.get("outorgantes") or "") if n.strip()))
        if not nomes:
            raise NomeRNCInvalido("Outorgantes ausentes; confirme o índice.")
        siglas, avisos_siglas = [], []
        for entidade in nomes[:3]:
            valor, aviso = sigla(entidade, tabela)
            siglas.append(valor)
            if aviso:
                avisos_siglas.append(aviso)
        restantes = max(0, len(nomes) - 3)
        token_tipo = tipo if fam == "convencao" else quarto
        prefixo = f"{ano:04d}_{amb}_{seq:03d}_{token_tipo}_{cod}_BTE_{num_bte:02d}_"
    else:
        siglas, restantes, avisos_siglas = siglas_outorgantes(entrada, tabela)
        if not siglas and (fam in {"aviso", "cessacao"} or fam == "extensao" and quarto in {"PCT", "PRT"}):
            siglas, restantes = [quarto], 0
            avisos_siglas = [informacao("instrumento governamental sem outorgantes convencionais; "
                                        f"marcador de tipo {quarto} na cauda do nome")]
        if not siglas:
            raise NomeRNCInvalido("Outorgantes ausentes; confirme o índice.")
        prefixo = f"{ano:04d}_BTE_{num_bte:02d}_{quarto}_{seq:03d}{miolo}_{cod}_"
    avisos.extend(avisos_siglas)
    cauda = f"+{restantes}" if restantes else ""
    nome = prefixo + "-".join(siglas) + cauda
    if len(nome) > MAX_NOME:  # encurta as siglas, nunca a cabeça nem o miolo
        folga = MAX_NOME - len(prefixo) - len(cauda) - (len(siglas) - 1)
        if folga < 3 * len(siglas):
            raise NomeRNCInvalido(
                f"campos estruturais do nome excedem o limite de {MAX_NOME} caracteres; "
                "confirmar tipo e código IRCT"
            )
        por_sigla = folga // len(siglas)
        nome = prefixo + "-".join(s[:por_sigla] for s in siglas) + cauda
        avisos.append(informacao(f"rótulos encurtados para caber em {MAX_NOME} caracteres"))
    return nome, avisos


def _codigo_obra(entrada: dict, fam: str, seq: int, ano: int, origem: str, avisos: list[str]) -> str:
    """Código da convenção de base, com as mesmas fontes do esquema adr0022."""
    cod = cod_irct_base(entrada)
    if fam == "convencao":
        if cod is None and entrada.get("referencia_acordo_base"):
            numero, ano_base = entrada["referencia_acordo_base"].split("/")
            cod = f"{entrada['tipo_acordo_base']}{numero}-{ano_base}"
        if cod is None and origem == "titulo_acep":
            ref_apu = re.search(r"acordo coletivo de trabalho n\.?\s*[º°o]?\s*(\d+)/(\d{4})",
                                sem_acentos(entrada.get("titulo", "")), re.IGNORECASE)
            if ref_apu:
                cod = f"ACEP{int(ref_apu[1])}-{ref_apu[2]}"
        if cod is None:
            raise NomeRNCInvalido("Código IRCT ausente; confirme o índice.")
        return cod
    if cod is None:
        if fam in {"aviso", "cessacao"}:
            avisos.append(informacao("publicação autónoma; a ausência de uma base no lote não elimina o PDF"))
            return (_codigos(entrada.get("cod_irct")) or [f"DOC{seq}-{ano}"])[0]
        raise NomeRNCInvalido("sem código IRCT da convenção de base confirmado (SPEC-0004, passo 0)")
    if fam != "aviso":
        if entrada.get("cod_irct_base_origem") == "cadeia_do_indice":
            avisos.append(informacao("convenção de base identificada pela referência exata do índice"))
        todos = _codigos(entrada.get("cod_irct_base"))
        if len(todos) > 1:
            avisos.append(informacao(
                f"refere {len(todos)} convenções ({', '.join(todos)}) — o nome "
                "leva a primeira; as restantes estão no catálogo"))
    return cod


def _nome_crl2026(entrada, tabela, *, fam, tipo, ano, num_bte, seq, amb, origem, avisos):
    """{ANO}_{NN}_{ÂMBITO}_{FAMÍLIA}_{SEQ}_{OBRA}[_{VERSÃO}]_{SIGLA1}-{SIGLA2}"""
    codigo = obra(_codigo_obra(entrada, fam, seq, ano, origem, avisos))
    versao = ""
    if leva_versao(fam, tipo):
        refs = versoes_abrangidas(entrada)
        if refs:
            versao = f"_{refs[0][0]:03d}-{refs[0][1]:04d}"
            if len(refs) > 1:
                avisos.append(informacao(
                    f"refere {len(refs)} publicações; o nome leva a mais recente "
                    f"({refs[0][0]}/{refs[0][1]}) e as restantes ficam no catálogo"))
        else:
            avisos.append(informacao("versão abrangida sem referência da DGCP no índice; "
                                     "o nome não leva esse campo"))
    siglas, _restantes, avisos_siglas = siglas_outorgantes(entrada, tabela)
    if not siglas:
        marcador = tipo.split("-")[0]
        if fam in {"aviso", "cessacao"} or fam == "extensao" and marcador in {"PCT", "PRT"}:
            siglas, avisos_siglas = [marcador], [informacao(
                "instrumento sem outorgantes convencionais; marcador de tipo "
                f"{marcador} no lugar das siglas")]
        else:
            raise NomeRNCInvalido("Outorgantes ausentes; confirme o índice.")
    avisos.extend(avisos_siglas)
    prefixo = (f"{ano:04d}_{num_bte:02d}_{LETRA_AMBITO[amb]}_{LETRA_FAMILIA[fam]}_"
               f"{seq:03d}_{codigo}{versao}_")
    nome = prefixo + "-".join(siglas)
    if len(nome) > MAX_NOME:  # encurta as siglas, nunca os campos numéricos
        folga = MAX_NOME - len(prefixo) - (len(siglas) - 1)
        if folga < 3 * len(siglas):
            raise NomeRNCInvalido(
                f"campos estruturais do nome excedem o limite de {MAX_NOME} caracteres; "
                "confirmar código IRCT")
        por_sigla = folga // len(siglas)
        nome = prefixo + "-".join(s[:por_sigla] for s in siglas)
        avisos.append(informacao(f"rótulos encurtados para caber em {MAX_NOME} caracteres"))
    return nome, avisos


# ------------------------------------------------------------------ nomear


def nomear(
    registo: Registo, destino: Path, *, aplicar=False, tabela=None,
    familias=("convencao", "extensao", "adesao", "acordao", "cessacao", "aviso"),
    aceitar_heuristicas=False, vocabulario_ambito=None, scheme=ESQUEMA_POR_OMISSAO, workspace=False,
    named_root=None,
    progress_event=None,
) -> dict:
    """Adaptador de compatibilidade; execução e verificações partilhadas com naming."""
    from .naming import execute_records

    if tabela is None:
        tabela = tabela_de_siglas()
    results = execute_records(registo, destino, tabela,
                              vocabulario_ambito, apply=aplicar, scheme=scheme,
                              families=familias, workspace=workspace,
                              accept_warnings=aceitar_heuristicas, named_root=named_root,
                              progress_event=progress_event)
    resumo = {"ordinais_novos": 0, "por_estado": {}, "avisos": [], "informacoes": [], "problemas": [],
              "nomes": [], "siglas_pendentes": {}, "siglas_origem": {}, "siglas_novas": {}}
    siglas_conhecidas = {valor.casefold() for valor in tabela.values()} | {
        valor.casefold() for valor in getattr(tabela, "por_grafia", {}).values()}
    for result in results:
        state = result["estado"]
        if state == "proposto":
            state = "por_nomear"
        resumo["por_estado"][state] = resumo["por_estado"].get(state, 0) + 1
        if result["nome"]:
            resumo["nomes"].append((result["chave"], result["nome"]))
        if result["motivo"] and result["motivo"] != "; ".join(result.get("avisos", [])):
            resumo["problemas"].append(f"{result['chave']}: {result['motivo']}")
        blocking = avisos_bloqueantes(result.get("avisos", []))
        resumo["avisos"].extend(blocking)
        resumo["informacoes"].extend(a for a in result.get("avisos", []) if a not in blocking)
        e = registo.entradas[result["chave"]]
        documento = result["nome"] or result["chave"]
        for entidade, valor, origem in origens_do_documento(e, tabela, scheme=scheme):
            resumo["siglas_origem"][entidade] = (valor, origem)
            # Uma sigla escrita no nome que já está na lista é outra grafia de
            # uma entidade conhecida, não uma entidade nova.
            if origem == "literal" and valor.casefold() in siglas_conhecidas:
                continue
            if origem in ("literal", "regra"):
                resumo["siglas_novas"].setdefault(entidade, {"sigla": valor, "origem": origem, "documentos": []})[
                    "documentos"].append(documento)
        if state == "por_confirmar":
            for entidade, valor in siglas_derivadas(e, tabela, scheme=scheme):
                ids = sorted(getattr(tabela, "ids_por_grafia", {}).get(chave_grafia(entidade), ()))
                resumo["siglas_pendentes"].setdefault(entidade, {"sigla": valor, "ids": ids, "documentos": []})[
                    "documentos"].append(result["nome"])
    return resumo


def texto_resumo(resumo: dict) -> str:
    linhas = ["== Nomeação (esquema do RNC, ADR-0022)"]
    for estado, n in sorted(resumo["por_estado"].items()):
        linhas.append(f"    {estado}: {n}")
    if not resumo["por_estado"]:
        linhas.append("    nenhum PDF recolhido para nomear")
    if resumo["por_estado"].get("por_confirmar"):
        linhas.append(
            "  (por confirmar: estes documentos não são copiados nem convertidos. Na aplicação, "
            "decidir as siglas em «Aprovar siglas pendentes…»; fora dela, no ficheiro indicado "
            "abaixo, aplicar com scripts/acrescentar_siglas.py e repetir, ou aceitar "
            "conscientemente o risco com --aceitar-heuristicas)"
        )
    origens = [origem for _valor, origem in resumo.get("siglas_origem", {}).values()]
    if origens:
        automaticas = sum(origem in ORIGENS_AUTOMATICAS for origem in origens)
        linhas.append(
            f"  siglas resolvidas por regra: {automaticas} de {len(origens)} entidades "
            f"({100 * automaticas / len(origens):.1f}%)")
        if resumo.get("ficheiro_siglas_novas"):
            linhas.append(
                f"  entidades novas, com sigla por regra, a acrescentar à lista global: "
                f"{len(resumo['siglas_novas'])} em {resumo['ficheiro_siglas_novas']}")
    if resumo.get("ficheiro_siglas_pendentes"):
        linhas.append(
            f"  siglas por confirmar (bloqueiam documentos): {len(resumo['siglas_pendentes'])} em "
            f"{resumo['ficheiro_siglas_pendentes']}"
        )
    if resumo.get("informacoes"):
        linhas.append(f"  observações automáticas: {len(resumo['informacoes'])} (proveniência conservada no catálogo)")
    if resumo["avisos"]:
        linhas.append(f"  a confirmar ({len(resumo['avisos'])}):")
        linhas.extend(f"    {a}" for a in resumo["avisos"])
    if resumo["problemas"]:
        linhas.append("  PROBLEMAS:")
        linhas.extend(f"    {p}" for p in resumo["problemas"])
    return "\n".join(linhas)

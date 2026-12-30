"""Comparação diacrónica: versão atual de uma convenção face à versão completa anterior.

Motor determinístico, por regras fixas e sem IA (ADR-0038). Junta dois antecedentes:

1. do AppCCT (`cct/diacronia.py`) e do ADR-0028, o que é diferença só de forma: o
   espaçamento dos marcadores, a translineação e a grafia anterior ao Acordo
   Ortográfico. Nos ensaios, eram 20 das 28 «alterações» do par ANIPC;
2. do comparador desenhado pelo António como skill (motor 0.3.0-beta), as regras de
   correspondência: pares recíprocos por fases, margem de ambiguidade, renumeração e
   deslocação como atributos independentes e controlo de cobertura.

Recebe documentos já divididos em grupos (cláusulas, anexos) e unidades (números,
alíneas, parágrafos, tabelas, fórmulas) por `unidades.documento`. O que as regras não
decidem fica «Por validar»; nunca se escolhe pela posição no documento.
"""

import difflib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

from .legacy.numeracao import chave_numero

MOTOR = "1.1.0"
IGUAL, TEXTO, FORMA = "Sem alteração", "Alteração textual", "Alteração de forma"
RENUMERADA, DESLOCADA = "Renumeração", "Deslocação"
NOVA, ELIMINADA = "Introdução", "Eliminação"
RISCO, VALIDAR = "Possível erro de extração", "Correspondência por validar"

# Um par com o mesmo identificador só é aceite se o conteúdo for minimamente parecido;
# senão trata-se de renumeração (outra cláusula ocupa aquele número).
MESMO_IDENTIFICADOR = 0.5
SEMELHANCA = 0.75
MARGEM = 0.035
TITULO = 0.8
LIMITES = {"mesmo_identificador": MESMO_IDENTIFICADOR, "semelhanca": SEMELHANCA,
           "margem_de_ambiguidade": MARGEM, "titulo": TITULO}
CRITERIOS = ("identificador igual, corroborado pelo conteúdo ou pelo título",
             "texto igual", "texto semelhante", "título, cabeçalho de tabela ou função iguais")
# Partes cujo identificador basta para as associar, mesmo com outro conteúdo.
PELO_IDENTIFICADOR = {"secção", "anexo", "preâmbulo", "assinaturas"}
CONFIRMADO = "Confirmado pelas regras"

# Grafias anteriores ao Acordo Ortográfico, já sem acentos e em minúsculas.
# Aplicam-se aos dois textos: juntar por engano duas palavras distintas só
# acontece se ambas existirem com o mesmo radical, o que não ocorre nesta lista.
GRAFIAS = (
    ("accao", "acao"), ("accoes", "acoes"), ("ccao", "cao"), ("ccoes", "coes"),
    ("pcao", "cao"), ("pcoes", "coes"),
    ("activ", "ativ"), ("actual", "atual"), ("actu", "atu"), ("efectiv", "efetiv"),
    ("colectiv", "coletiv"), ("objectiv", "objetiv"), ("respectiv", "respetiv"),
    ("selectiv", "seletiv"), ("direct", "diret"), ("nocturn", "noturn"),
    ("electr", "eletr"), ("project", "projet"), ("afect", "afet"), ("exact", "exat"),
    ("correct", "corret"), ("inspect", "inspet"), ("protect", "protet"),
    ("infract", "infrat"), ("sector", "setor"), ("adopt", "adot"), ("optim", "otim"),
    ("excepc", "excec"), ("except", "excet"), ("recepc", "recec"), ("concepc", "concec"),
    ("percepc", "percec"), ("baptism", "batism"), ("efectu", "efetu"), ("lectiv", "letiv"),
    ("ccion", "cion"), ("infecci", "infeci"), ("object", "objet"), ("subject", "subjet"), ("traject", "trajet"),
    ("inject", "injet"), ("factor", "fator"), ("factur", "fatur"), ("fractur", "fratur"), ("aspect", "aspet"),
    ("espect", "espet"), ("expect", "expet"), ("prospect", "prospet"), ("detect", "detet"), ("reflect", "reflet"),
    ("extract", "extrat"), ("abstract", "abstrat"), ("redact", "redat"), ("colect", "colet"), ("insect", "inset"),
    ("vector", "vetor"), ("tractor", "trator"), ("caracter", "carater"), ("didact", "didat"), ("dactil", "datil"),
    ("arquitect", "arquitet"), ("recept", "recet"), ("percept", "percet"), ("concept", "concet"),
    ("susceptiv", "suscetiv"), ("susceptib", "suscetib"), ("peremptor", "perentor"), ("assumpt", "assunt"),
    ("baptiz", "batiz"),
)
# Radicais que só se trocam no início da palavra («acto», mas não «contacto»).
GRAFIAS_INICIO = (("acto", "ato"), ("acta", "ata"), ("rect", "ret"), ("tecto", "teto"), ("tacto", "tato"))
# Hífenes que o Acordo retirou: «fim-de-semana», «há-de», «anti-social», «co-responsável».
_RE_DE = re.compile(r"\b(fi[mn]s?|ha|hao|hei|has|dia)-(de|a)-?(?=\s|[a-z])")
_RE_PREFIXO = re.compile(r"\b(anti|auto|co|contra|extra|infra|intra|micro|multi|semi|supra|ultra)-([rs])")
# Acentos que o Acordo retirou.
ACENTOS_RETIRADOS = ((re.compile(r"\bp[áà]ra\b"), "para"), (re.compile(r"ê(?=em\b)"), "e"), (re.compile(r"ó(?=i[ac])"), "o"),
                     (re.compile(r"ôo"), "oo"), (re.compile(r"\bp[óô]lo"), "polo"), (re.compile(r"\bp[éê]l([oa])"), r"pel\1"),
                     (re.compile(r"ü"), "u"), (re.compile(r"ò"), "o"))
_RE_GRAFIAS = re.compile("|".join(sorted((re.escape(a) for a, _ in GRAFIAS),
                                         key=len, reverse=True)))
_GRAFIAS = dict(GRAFIAS)
_RE_GRAFIAS_INICIO = re.compile(r"\b(" + "|".join(a for a, _ in GRAFIAS_INICIO) + ")")
_GRAFIAS_INICIO = dict(GRAFIAS_INICIO)


def sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def normalizar(texto: str) -> str:
    """Sem acentos, em minúsculas e com espaços simples (a semelhança do AppCCT)."""
    return re.sub(r"\s+", " ", sem_acentos(texto).lower()).strip()


def normalizar_formal(texto: str) -> str:
    """Como `normalizar`, sem as diferenças que não mudam o conteúdo."""
    t = normalizar(texto)
    t = re.sub(r"[«»“”„\"']", '"', t)
    t = re.sub(r"[‐‑‒–—―]", "-", t)
    t = t.replace("×", "x")
    t = re.sub(r"\.{3,}", " ", t)                        # pontos de preenchimento
    t = _RE_PREFIXO.sub(r"\1\2\2", _RE_DE.sub(lambda m: f"{m[1]} {m[2]} ", t))
    t = _RE_GRAFIAS.sub(lambda m: _GRAFIAS[m.group(0)], t)
    t = _RE_GRAFIAS_INICIO.sub(lambda m: _GRAFIAS_INICIO[m.group(1)], t)
    t = re.sub(r"\s*([,;:.!?)\]])", r"\1", t)          # sem espaço antes da pontuação
    t = re.sub(r"([(\[])\s*", r"\1", t)
    t = re.sub(r"(\d+(?:\.\d+)*)\s*-\s*", r"\1- ", t)    # «1 -», «1-» e «1- »
    t = re.sub(r"(?<![\w])([a-z]{1,2})\)\s*", r"\1) ", t)  # «a)» e «a) »
    t = re.sub(r"(\d)\s+(?=\d{3}\b)", r"\1", t)          # «1 200» e «1200»
    return re.sub(r"\s+", " ", t).strip()


@lru_cache(maxsize=65536)
def chave_formal(texto: str) -> str:
    """Forma usada para decidir se uma diferença é só de forma: sem pontuação (exceto entre
    algarismos), sem translineações («me- dica», «pre- -determinados», «recusar -se») e com a
    grafia atual. Não junta palavras: «a pagar» e «apagar» continuam diferentes."""
    t = normalizar_formal(texto)
    t = re.sub(r"\b([a-z])\.(?=[a-z]\b)", r"\1", t)          # «S.A.» e «SA»
    t = re.sub(r"(?:^|(?<=\s))-(?=\s|$)", "", t)          # travessões de enumeração
    t = re.sub(r"(?<!\d)[,;:.!?]|[,;:.!?](?!\d)", " ", t)
    t = re.sub(r"([a-z])\s*-\s*-?\s*(?=[a-z])", r"\1", t)
    t = re.sub(r"\s*([()\"/])\s*", r" \1 ", t)
    return re.sub(r"\s+", " ", t).strip()


def numeros(texto: str) -> list[str]:
    return re.findall(r"(?<!\w)[-−]?\d+(?:[.,]\d+)*",
                      re.sub(r"(\d)\s+(?=\d{3}\b)", r"\1", texto))


def _algarismos(texto: str) -> list[str]:
    return [n.lstrip("-−") for n in numeros(texto)]


def simples(texto: str) -> str:
    """Só os espaços e as quebras de linha normalizados."""
    return " ".join(unicodedata.normalize("NFC", texto).split())


def _vogais(texto: str) -> list[str]:
    """As vogais com os seus acentos, pela ordem; «*» nas palavras em maiúsculas, que muitas
    vezes os perdem na composição do BTE."""
    vogais = []
    for palavra in re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", texto)):
        maiusculas = len(palavra) > 1 and palavra.isupper()
        reduzida = palavra.lower()
        for regra, nova in ACENTOS_RETIRADOS:
            reduzida = regra.sub(nova, reduzida)
        vogais += ["*" if maiusculas else c for c in reduzida if sem_acentos(c) in set("aeiou")]
    return vogais


def _mesmos_acentos(a: str, b: str) -> bool:
    """«é» e «e», «país» e «pais» são palavras diferentes. As consoantes que o Acordo
    retirou não contam: comparam-se só as vogais, que são as mesmas nas duas grafias."""
    x, y = _vogais(a), _vogais(b)
    return len(x) == len(y) and all(c == d or "*" in (c, d) for c, d in zip(x, y))


def _virgulas(texto: str) -> list[int]:
    """Quantas letras e algarismos há antes de cada vírgula do meio do texto.

    A vírgula final («…;» ou «…,» no fim de uma alínea) é só pontuação de fecho."""
    posicoes, letras = [], 0
    for c in normalizar_formal(texto).rstrip(" ,;:.!?"):
        letras += c.isalnum()
        if c == ",":
            posicoes.append(letras)
    return posicoes


def so_forma(a: str, b: str) -> bool:
    """Diferença só de forma. Uma mudança de algarismo, de acento ou de vírgula é de conteúdo:
    qualquer delas pode mudar o sentido."""
    return (chave_formal(a) == chave_formal(b) and _algarismos(a) == _algarismos(b) and _mesmos_acentos(a, b)
            and _virgulas(a) == _virgulas(b))


@lru_cache(maxsize=65536)
def _palavras(chave: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\w+|[^\w\s]", chave))


@lru_cache(maxsize=65536)
def _teto(a: str, b: str) -> float:
    """Majorante exato de `_semelhanca`, barato: evita cálculos que não chegam a nenhum limiar."""
    x, y = Counter(_palavras(a)), Counter(_palavras(b))
    total = sum(x.values()) + sum(y.values())
    return 2 * sum((x & y).values()) / total if total else 0.0


@lru_cache(maxsize=65536)
def _semelhanca(a: str, b: str) -> float:
    if a == b:
        return 1.0 if a else 0.0
    if not a or not b:
        return 0.0
    x, y = _palavras(a), _palavras(b)
    # Média simétrica: a ordem dos lados não pode mudar o resultado.
    return round((difflib.SequenceMatcher(None, x, y, autojunk=False).ratio()
                  + difflib.SequenceMatcher(None, y, x, autojunk=False).ratio()) / 2, 6)


def semelhanca(a: str, b: str, minimo: float = 0.0) -> float:
    """Semelhança entre 0 e 1, por palavras e sem contar a forma; 0 se não chega a `minimo`."""
    x, y = chave_formal(a), chave_formal(b)
    if x != y and _teto(x, y) < minimo:
        return 0.0
    return _semelhanca(x, y)


def titulos_iguais(a: str, b: str) -> bool:
    x, y = normalizar_formal(a), normalizar_formal(b)
    return bool(x and y) and (x == y or difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= TITULO)


def diferencas(anterior: str, novo: str, contexto: int = 6) -> str:
    """Diferenças palavra a palavra: `[-retirado-]` e `{+acrescentado+}`, com contexto."""
    a, b = anterior.split(), novo.split()
    partes = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        antes = " ".join(a[max(0, i1 - contexto):i1])
        depois = " ".join(a[i2:i2 + contexto])
        mudanca = []
        if i2 > i1:
            mudanca.append("[-" + " ".join(a[i1:i2]) + "-]")
        if j2 > j1:
            mudanca.append("{+" + " ".join(b[j1:j2]) + "+}")
        partes.append(" ".join(p for p in ("…" + antes if antes else "", *mudanca,
                                              depois + "…" if depois else "") if p))
    return "\n".join(partes)


def chave(tipo: str, rotulo: str) -> str:
    """`cl12` para «Cláusula 12.ª» e «Cláusula décima segunda»; `anexoii-a` para «Anexo II-A»."""
    if tipo == "anexo":
        m = re.match(r"\s*anexo\s+([ivxlcdm]+|\d+|[a-z])(?:-([a-z])|\s*-\s*\(([a-z])\))?(?![\w-])",
                     normalizar(rotulo))
        if not m:
            return "anexo" if re.match(r"\s*anexo\b", normalizar(rotulo)) else ""
        parte = m.group(2) or m.group(3)
        return f"anexo{m.group(1)}" + (f"-{parte}" if parte else "")
    return chave_numero(rotulo) or ""


def _grelha(unidade: dict):
    """Cabeçalho e primeira coluna: o que identifica uma tabela cujos valores mudaram."""
    try:
        grelha = json.loads(unidade["corpo"])
        return (tuple(chave_formal(c) for c in grelha[0]), tuple(chave_formal(r[0]) for r in grelha[1:]))
    except (ValueError, TypeError, IndexError, KeyError):
        return None


def _candidato(a: dict, b: dict, grupo: bool):
    """`(fase, semelhança)` de um par possível, ou `None`. A fase é o índice em `CRITERIOS`."""
    mesmo_tipo = a["tipo"] == b["tipo"]
    if grupo:
        if not mesmo_tipo or a["ambito"] != b["ambito"]:
            return None
        identificador = bool(a["chave"] and a["chave"] == b["chave"])
        titulo = titulos_iguais(a["titulo"], b["titulo"])
        # Um capítulo ou uma cláusula sem corpo só têm o título para comparar.
        x, y = (a["corpo"], b["corpo"]) if a["corpo"].strip() or b["corpo"].strip() else (a["titulo"], b["titulo"])
        semelhante = semelhanca(x, y, MESMO_IDENTIFICADOR if identificador else SEMELHANCA)
        if identificador and (semelhante >= MESMO_IDENTIFICADOR or titulo or a["tipo"] in PELO_IDENTIFICADOR):
            return 0, semelhante
        if simples(x) and simples(x) == simples(y):
            return 1, 1.0
        if semelhante >= SEMELHANCA:
            return 2, semelhante
        if titulo and a["forma"] and a["forma"] == b["forma"]:
            return 3, semelhante
        return None
    if not mesmo_tipo:
        # Um marcador perdido na leitura: «1- O presente» e «1 O presente».
        if "parágrafo" not in (a["tipo"], b["tipo"]) or not (a["marcador"] or b["marcador"]) \
                or {a["tipo"], b["tipo"]} & {"tabela", "fórmula", "cabeçalho"}:
            return None
    if mesmo_tipo and a["tipo"] in {"cabeçalho", "corpo"}:
        return 3, semelhanca(a["corpo"], b["corpo"])
    identificador = bool(mesmo_tipo and a["marcador"] and a["tipo"] != "parágrafo"
                         and (a["marcador"], a["pai"]) == (b["marcador"], b["pai"]))
    semelhante = semelhanca(a["corpo"], b["corpo"], MESMO_IDENTIFICADOR if identificador else SEMELHANCA)
    if identificador and semelhante >= MESMO_IDENTIFICADOR:
        return 0, semelhante
    if a["corpo"].strip() and simples(a["corpo"]) == simples(b["corpo"]):
        return 1, 1.0
    if semelhante >= SEMELHANCA:
        return 2, semelhante
    if a["tipo"] == b["tipo"] == "tabela" and _grelha(a) and _grelha(a) == _grelha(b):
        return 3, semelhante
    if a["tipo"] == b["tipo"] == "fórmula" and a["pai"] == b["pai"]:
        return 3, semelhante
    return None


def _emparelhar(antigos: list[dict], novos: list[dict], grupo: bool):
    """Pares recíprocos por fase; candidatos quase empatados nunca se decidem pela posição.

    Devolve `(pares, ligações)`, em que cada um é `(i, j, fase, semelhança)`.
    """
    ligacoes, por_antigo, por_novo = [], defaultdict(list), defaultdict(list)
    for i, a in enumerate(antigos):
        for j, b in enumerate(novos):
            resultado = _candidato(a, b, grupo)
            if resultado:
                e = (i, j, *resultado)
                ligacoes.append(e)
                por_antigo[i].append(e)
                por_novo[j].append(e)

    def admissivel(e):
        # Um número reutilizado não vence o mesmo conteúdo noutra posição.
        i, j, fase, s = e
        return fase != 0 or s == 1.0 or not any(
            x != e and x[3] >= SEMELHANCA and x[3] > s + MARGEM for x in por_antigo[i] + por_novo[j])

    pares, usados_a, usados_n, parados_a, parados_n = [], set(), set(), set(), set()

    def juntar(e):
        pares.append(e)
        usados_a.add(e[0])
        usados_n.add(e[1])

    for fase in range(4):
        disponiveis = [e for e in ligacoes if e[2] == fase and admissivel(e)
                       and e[0] not in usados_a | parados_a and e[1] not in usados_n | parados_n]
        if fase == 1 and not grupo:
            # O mesmo texto repetido n vezes de cada lado (assinaturas, «Idem»): o conteúdo
            # é certo, só a instância é indistinguível. Associa-se pela ordem de ocorrência.
            classes = defaultdict(list)
            for e in disponiveis:
                classes[simples(antigos[e[0]]["corpo"])].append(e)
            for texto in sorted(classes):
                de_a = sorted({e[0] for e in classes[texto]})
                de_n = sorted({e[1] for e in classes[texto]})
                if len(de_a) == len(de_n) > 1:
                    por_par = {(e[0], e[1]): e for e in classes[texto]}
                    if len(por_par) == len(de_a) ** 2:
                        for i, j in zip(de_a, de_n):
                            juntar(por_par[i, j])
            disponiveis = [e for e in disponiveis if e[0] not in usados_a and e[1] not in usados_n]
        opcoes_a, opcoes_n = defaultdict(list), defaultdict(list)
        for e in sorted(disponiveis, key=lambda e: (-e[3], e[0], e[1])):
            opcoes_a[e[0]].append(e)
            opcoes_n[e[1]].append(e)
        for opcoes in [*opcoes_a.values(), *opcoes_n.values()]:
            if len(opcoes) > 1 and opcoes[0][3] - opcoes[1][3] <= MARGEM:
                for i, j, _, s in opcoes:
                    if opcoes[0][3] - s <= MARGEM:
                        parados_a.add(i)
                        parados_n.add(j)
        for e in disponiveis:
            i, j = e[:2]
            if i not in parados_a and j not in parados_n and opcoes_a[i][0] == e and opcoes_n[j][0] == e:
                juntar(e)
    return pares, ligacoes


def _deslocados(pares: list[tuple]) -> set[tuple[int, int]]:
    """Pares fora da ordem comum às duas versões.

    A ordem comum é a maior sequência crescente. Quando há mais do que uma (duas
    cláusulas trocadas entre si), não se atribui o movimento a uma só: ficam as duas.
    """
    sequencia = [(e[0], e[1]) for e in sorted(pares)]
    n = len(sequencia)
    ate, desde = [1] * n, [1] * n
    for k in range(n):
        ate[k] = 1 + max((ate[m] for m in range(k) if sequencia[m][1] < sequencia[k][1]), default=0)
    for k in reversed(range(n)):
        desde[k] = 1 + max((desde[m] for m in range(k + 1, n) if sequencia[m][1] > sequencia[k][1]), default=0)
    maior = max(ate, default=0)
    na_ordem = [k for k in range(n) if ate[k] + desde[k] - 1 == maior]
    por_posicao = Counter(ate[k] for k in na_ordem)
    fixos = {k for k in na_ordem if por_posicao[ate[k]] == 1}
    return {sequencia[k] for k in range(n) if k not in fixos}


def canonico(resultado: dict) -> bytes:
    return json.dumps(resultado, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


class _Comparacao:
    def __init__(self, anterior: dict, novo: dict, integrais: bool):
        self.anterior, self.novo, self.integrais = anterior, novo, integrais
        self.linhas, self.cobertas = [], {"anterior": {}, "novo": {}}
        self.externas_a, self.externas_n = {}, set()

    def _lado(self, x, grupo):
        if x is None:
            return None
        return {"id": x["id"], "clausula": grupo["rotulo"], "titulo": grupo["titulo"], "chave": grupo["chave"],
                "ambito": grupo["ambito"], "tipo": x["tipo"], "marcador": x.get("marcador", ""),
                "pai": x.get("pai", ""), "texto": x["texto"], "corpo_vazio": not x["corpo"].strip(),
                "paginas_pdf": x.get("paginas_pdf", []), "paginas_bte": x.get("paginas_bte", [])}

    def linha(self, a, b, ga, gb, classes, criterio, *, validar=False, semelhante=None, candidatos=()):
        rid = f"D{len(self.linhas) + 1:05d}"
        for lado, x in (("anterior", a), ("novo", b)):
            for identificador in (x.get("ids") or [x["id"]]) if x else ():
                if identificador in self.cobertas[lado]:
                    raise ValueError(f"Unidade em mais de um resultado: {identificador}")
                self.cobertas[lado][identificador] = rid
        self.linhas.append({
            "id": rid, "nivel": "grupo" if (ga is not None and a is ga) or (gb is not None and b is gb) else "unidade",
            "anterior": self._lado(a, ga), "novo": self._lado(b, gb), "classes": list(classes),
            "criterio": criterio, "validacao": "Validação obrigatória" if validar else CONFIRMADO,
            "semelhanca": semelhante, "candidatos": list(candidatos),
            "diferencas": diferencas(a["texto"], b["texto"]) if a and b and a is not ga
            and simples(a["texto"]) != simples(b["texto"]) else ""})

    def _tabelas_mudadas_de_parte(self):
        """A mesma tabela, única de cada lado, noutro anexo ou noutra cláusula."""
        def seguras(doc):
            return [(g, u) for g in doc["grupos"] for u in g["unidades"] if u["tipo"] == "tabela" and not u["risco"]]
        antigas, novas = seguras(self.anterior), seguras(self.novo)
        conta_a, conta_n = (Counter(u["corpo"] for _, u in lista) for lista in (antigas, novas))
        por_corpo = {u["corpo"]: (g, u) for g, u in novas}
        for ga, a in antigas:
            if conta_a[a["corpo"]] != 1 or conta_n[a["corpo"]] != 1:
                continue
            gb, b = por_corpo[a["corpo"]]
            if (ga["tipo"], ga["ambito"], ga["chave"]) == (gb["tipo"], gb["ambito"], gb["chave"]):
                continue
            # Não inventar um movimento quando foi a própria cláusula que mudou de número.
            seguintes = [g for g in self.novo["grupos"] if (g["tipo"], g["ambito"]) == (ga["tipo"], ga["ambito"])
                         and (g["chave"] == ga["chave"] or simples(g["corpo"]) == simples(ga["corpo"]))]
            if len(seguintes) == 1 and seguintes[0] is not gb:
                self.externas_a[a["id"]] = (ga, a, gb, b)
                self.externas_n.add(b["id"])

    def comparar(self):
        self._tabelas_mudadas_de_parte()
        self._nivel(self.anterior["grupos"], self.novo["grupos"], None, None)
        for ga, a, gb, b in self.externas_a.values():
            self.linha(a, b, ga, gb, [DESLOCADA], "tabela igual e única noutra parte do documento", semelhante=1.0)
        for lado, doc in (("anterior", self.anterior), ("novo", self.novo)):
            esperadas = {x["id"] for g in doc["grupos"] for x in (g, *g["unidades"])}
            if esperadas != set(self.cobertas[lado]):
                raise ValueError(f"Controlo de cobertura das unidades falhou ({lado}).")
        return self.linhas

    def _candidatos(self, antigos, novos, ligacoes):
        return [{"anterior": antigos[i]["id"], "novo": novos[j]["id"],
                 "clausula_anterior": antigos[i].get("rotulo") or antigos[i].get("marcador", ""),
                 "clausula_nova": novos[j].get("rotulo") or novos[j].get("marcador", ""),
                 "semelhanca": s, "criterio": CRITERIOS[fase]}
                for i, j, fase, s in sorted(ligacoes, key=lambda e: (e[2], -e[3], e[0], e[1]))]

    def _sem_par(self, x, lado, outros, usados, ligacoes, candidatos, ga, gb):
        grupo = ga is None and gb is None
        artigo = {"clausula", "artigo"}
        motivo = x["risco"]
        if not motivo and ligacoes:
            motivo = "há mais do que uma correspondência possível"
        if not motivo and grupo and not self.integrais:
            motivo = "por confirmar que as duas versões são textos integrais"
        if not motivo:
            for k, y in enumerate(outros):
                if k in usados or (grupo and (x["tipo"] in artigo) != (y["tipo"] in artigo)):
                    continue
                proximo = (y["risco"]
                           or (grupo and x["chave"] and x["chave"] == y["chave"])
                           or (grupo and titulos_iguais(x["titulo"], y["titulo"]))
                           or (not grupo and x["marcador"] and x["tipo"] != "parágrafo"
                               and (x["tipo"], x["marcador"], x["pai"]) == (y["tipo"], y["marcador"], y["pai"]))
                           or semelhanca(x["corpo"], y["corpo"], MESMO_IDENTIFICADOR) >= MESMO_IDENTIFICADOR)
                if proximo:
                    motivo = "há uma parte do outro texto, também sem par, que pode corresponder"
                    s = semelhanca(x["corpo"], y["corpo"])
                    par = (x, y) if lado == "anterior" else (y, x)
                    candidatos = [*candidatos, {
                        "anterior": par[0]["id"], "novo": par[1]["id"],
                        "clausula_anterior": par[0].get("rotulo") or par[0].get("marcador", ""),
                        "clausula_nova": par[1].get("rotulo") or par[1].get("marcador", ""),
                        "semelhanca": s, "criterio": "sem par nos dois textos"}]
        classes = [VALIDAR, *([RISCO] if x["risco"] else [])] if motivo else [ELIMINADA if lado == "anterior" else NOVA]

        def emitir(y, classes_, criterio, validar, candidatos_=()):
            g = x if grupo else (ga if lado == "anterior" else gb)
            lados = (y, None, g, None) if lado == "anterior" else (None, y, None, g)
            self.linha(*lados, classes_, criterio, validar=validar, candidatos=candidatos_)
        emitir(x, classes, motivo or "sem correspondência possível no outro texto", bool(motivo), candidatos)
        if grupo:
            for u in x["unidades"]:
                if u["id"] not in (self.externas_a if lado == "anterior" else self.externas_n):
                    emitir(u, [VALIDAR, RISCO] if u["risco"] else classes, u["risco"] or "segue a parte em que está",
                           bool(motivo or u["risco"]))

    def _nivel(self, antigos, novos, ga, gb):
        grupo = ga is None
        pares, ligacoes = _emparelhar(antigos, novos, grupo)
        deslocados = _deslocados(pares)
        por_novo = {e[1]: e for e in pares}
        com_par = {e[0]: e[3] for e in pares}, {e[1]: e[3] for e in pares}

        def livres(ligacoes_, lado):
            # Um candidato que já tem um par claramente melhor não é dúvida nenhuma.
            return [e for e in ligacoes_ if com_par[lado].get(e[lado], -1.0) <= e[3] + MARGEM]
        for j, b in enumerate(novos):
            if j not in por_novo:
                proprias = livres([e for e in ligacoes if e[1] == j], 0)
                self._sem_par(b, "novo", antigos, com_par[0], proprias,
                              self._candidatos(antigos, novos, proprias), ga, gb)
                continue
            i, _, fase, semelhante = por_novo[j]
            a = antigos[i]
            perdido = not grupo and a["tipo"] != b["tipo"]
            risco = a["risco"] or b["risco"] or ("possível perda de um marcador" if perdido else "")
            criterio = CRITERIOS[fase] + (f"; {risco}" if risco else "")
            if grupo:
                indice = len(self.linhas)
                self.linha(a, b, a, b, [], criterio, validar=bool(risco), semelhante=semelhante)
                unidades_a = [u for u in a["unidades"] if u["id"] not in self.externas_a]
                unidades_b = [u for u in b["unidades"] if u["id"] not in self.externas_n]
                self._nivel(*_mesma_divisao(unidades_a, unidades_b), a, b)
                internas = {c for r in self.linhas[indice + 1:] for c in r["classes"]}
                classes = []
                if risco or internas & {VALIDAR, RISCO}:
                    classes += [VALIDAR, RISCO] if risco or RISCO in internas else [VALIDAR]
                    self.linhas[indice]["validacao"] = "Validação obrigatória" if risco else "Validar partes internas"
                if internas & {TEXTO, NOVA, ELIMINADA}:
                    classes.append(TEXTO)
                if FORMA in internas:
                    classes.append(FORMA)
                renumerada = bool(a["chave"] and b["chave"] and a["chave"] != b["chave"]
                                  and normalizar(a["rotulo"]) != normalizar(b["rotulo"]))
            else:
                classes = [VALIDAR, RISCO] if risco else _diferenca(a, b)
                renumerada = bool(a["tipo"] == b["tipo"] != "parágrafo" and a["marcador"] and b["marcador"]
                                  and a["marcador"] != b["marcador"])
            if not risco:
                classes += [RENUMERADA] * renumerada + [DESLOCADA] * ((i, j) in deslocados)
            if grupo:
                self.linhas[indice]["classes"] = classes or [IGUAL]
            else:
                self.linha(a, b, ga, gb, classes or [IGUAL], criterio, validar=bool(risco), semelhante=semelhante)
        for i, a in enumerate(antigos):
            if i not in com_par[0]:
                proprias = livres([e for e in ligacoes if e[0] == i], 1)
                self._sem_par(a, "anterior", novos, com_par[1], proprias,
                              self._candidatos(antigos, novos, proprias), ga, gb)


def _diferenca(a: dict, b: dict) -> list[str]:
    if a["tipo"] == "tabela":
        x, y = json.loads(a["corpo"]), json.loads(b["corpo"])
        if x == y:
            return []
        iguais = [len(r) for r in x] == [len(r) for r in y] and all(
            so_forma(c, d) for r, s in zip(x, y) for c, d in zip(r, s))
        return [FORMA if iguais else TEXTO]
    if simples(a["corpo"]) == simples(b["corpo"]):
        # O marcador faz parte da forma («1-» e «1.»), exceto se for outro número.
        mesmo = simples(a["texto"]) == simples(b["texto"]) or a["marcador"] != b["marcador"] \
            or a["tipo"] == "cabeçalho"
        return [] if mesmo else [FORMA]
    return [FORMA if so_forma(a["corpo"], b["corpo"]) else TEXTO]


def _mesma_divisao(antigas: list[dict], novas: list[dict]):
    """Se o corpo só difere na forma mas ficou dividido de outra maneira (duas alíneas na
    mesma linha, um parágrafo partido pela página), compara-se inteiro."""
    def corpo(unidades):
        return [u for u in unidades if u["tipo"] != "cabeçalho"]
    a, b = corpo(antigas), corpo(novas)
    if ([(u["tipo"], u["marcador"]) for u in a] == [(u["tipo"], u["marcador"]) for u in b] or not a or not b
            or any(u["tipo"] in {"tabela", "fórmula"} or u["risco"] for u in a + b)):
        return antigas, novas
    texto_a, texto_b = ("\n".join(u["texto"] for u in lado) for lado in (a, b))
    if not so_forma(texto_a, texto_b):
        return antigas, novas

    def inteiro(unidades, partes, texto):
        paginas = {campo: sorted({p for u in partes for p in u.get(campo, [])}) for campo in ("paginas_pdf", "paginas_bte")}
        return [u for u in unidades if u["tipo"] == "cabeçalho"] + [{
            "id": partes[0]["id"], "ids": [u["id"] for u in partes], "tipo": "corpo", "marcador": "", "pai": "",
            "texto": texto, "corpo": texto, "risco": "", **paginas}]
    return inteiro(antigas, a, texto_a), inteiro(novas, b, texto_b)


def comparar(anterior: dict, novo: dict, *, integrais: bool = False) -> dict:
    """Compara dois documentos de `unidades.documento`; o resultado só depende deles.

    `integrais`: alguém confirmou que são dois textos integrais da mesma convenção. Sem
    isso, uma cláusula sem par fica por validar, e não nova ou eliminada.
    """
    linhas = _Comparacao(anterior, novo, integrais).comparar()
    return {
        "motor": MOTOR, "limites": LIMITES, "textos_integrais": integrais,
        "documentos": {lado: {k: v for k, v in doc.items() if k not in ("grupos", "excluidos")}
                       for lado, doc in (("anterior", anterior), ("novo", novo))},
        "linhas": linhas,
        "excluidos": {"anterior": anterior["excluidos"], "novo": novo["excluidos"]},
        "resumo": {nivel: dict(sorted(Counter(c for r in linhas if r["nivel"] == nivel
                                              for c in r["classes"]).items()))
                   for nivel in ("grupo", "unidade")},
    }

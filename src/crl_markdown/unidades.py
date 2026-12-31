"""Divide a estrutura extraída pela aplicação em partes e unidades comparáveis.

Uma parte é uma cláusula, um artigo, um anexo, um capítulo, o preâmbulo ou o bloco das
assinaturas. Cada parte divide-se em cabeçalho, números, alíneas, subalíneas,
parágrafos, tabelas e fórmulas. Todo o texto estruturado fica numa parte ou na lista do
que se excluiu, com o motivo: nada desaparece em silêncio (ADR-0038).
"""

import json
import re

from .diacronia import chave, normalizar

MARCADOR = re.compile(
    r"^\s*(?:(?:n\s*\.\s*[ºo]\s*)?(?P<numero>\d{1,3}(?:\.\d{1,3})*)(?!\d)\s*(?:[)–—-]|\.(?![\dºª]))"
    r"|(?P<letra>[a-z]{1,6})\)|(?P<ponto>[•§–—-])(?=\s|[^\W\d]))\s*")
# Dois itens na mesma linha: «… em vigor; b) Outro prazo».
INTERCALADO = re.compile(r"(?<=[;:.])(\s+)(?=(?:\d{1,2}\s*[-–]|[a-z]{1,4}\))\s*[A-ZÀ-Ú0-9])")
FORMULA = re.compile(r"[=∑√÷±≤≥]|\s[×+]\s")
ROMANO = re.compile(r"[ivxlcd]+")
ROMANOS = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv",
           "xv", "xvi", "xvii", "xviii", "xix", "xx")
OMITIDAS = set("kwy")          # letras que muitas convenções saltam nas alíneas
SEM_CORPO_LEGITIMO = re.compile(r"revogad|eliminad|suprimid|sem efeito|\(\s*\.{3}\s*\)|…")
TIPOS = {"clausula": "clausula", "artigo": "artigo", "anexo": "anexo", "capitulo": "secção",
         "seccao": "secção", "preambulo": "preâmbulo"}
RISCO_FORMULA = "fórmula: a leitura não garante frações nem expoentes"
RISCO_GRELHA = "tabela com linhas de tamanhos diferentes"
RISCO_FUNDIDAS = "tabela com células fundidas"


def _seguintes(letra: str) -> set[str]:
    seguintes, codigo = set(), ord(letra) + 1 if len(letra) == 1 else ord("z") + 1
    while codigo <= ord("z"):
        seguintes.add(chr(codigo))
        if chr(codigo) not in OMITIDAS:
            break
        codigo += 1
    return seguintes


def _celulas(linha: str) -> list[str]:
    return [" ".join(c.split()) for c in linha.split("|")]


class _Divisor:
    """Números, alíneas e subalíneas, com a posição de cada um na sequência."""

    def __init__(self):
        self.unidades, self.numero, self.letra, self.romano = [], "", "", ""

    def juntar(self, tipo, marcador, pai, texto, corpo, risco=""):
        self.unidades.append({"tipo": tipo, "marcador": marcador, "pai": pai, "texto": texto,
                              "corpo": corpo, "risco": risco})

    def tabela(self, linhas: list[str]):
        grelha = [_celulas(linha) for linha in linhas]
        risco = RISCO_GRELHA if len({len(r) for r in grelha}) > 1 else ""
        self.juntar("tabela", "", self.numero, "\n".join(linhas), json.dumps(grelha, ensure_ascii=False), risco)

    def linha(self, texto: str):
        inicio = 0
        for m in INTERCALADO.finditer(texto):
            self._parte(texto[inicio:m.start()])
            inicio = m.end()
        self._parte(texto[inicio:], continua=inicio == 0)

    def _parte(self, texto: str, continua: bool = True):
        m = MARCADOR.match(texto)
        tipo, marcador, corpo = "parágrafo", "", texto
        pai = "/".join(filter(None, (self.numero, self.letra)))
        if m:
            corpo = texto[m.end():]
            if m["numero"]:
                marcador = m["numero"]
                if "." in marcador:
                    tipo, pai = "subalínea", self.numero
                else:
                    tipo, pai, self.numero, self.letra, self.romano = "número", "", marcador, "", ""
            elif m["letra"]:
                marcador = m["letra"]
                sub = bool(ROMANO.fullmatch(marcador)) and (
                    len(marcador) > 1
                    or (self.romano in ROMANOS[:-1] and marcador == ROMANOS[ROMANOS.index(self.romano) + 1])
                    or (marcador == "i" and self.letra != "h")
                    or (bool(self.letra) and marcador not in _seguintes(self.letra)))
                if sub:
                    tipo, self.romano = "subalínea", marcador
                else:
                    tipo, pai, self.letra, self.romano = "alínea", self.numero, marcador, ""
            else:
                marcador = "•"
        if FORMULA.search(texto):
            self.juntar("fórmula", marcador, pai, texto, corpo, RISCO_FORMULA)
            return
        ultima = self.unidades[-1] if self.unidades else None
        if (not m and continua and ultima and ultima["tipo"] not in {"cabeçalho", "tabela", "fórmula"}
                and not ultima["texto"].rstrip().endswith((".", ":", ";", "!", "?"))
                and (texto[:1].islower() or len(ultima["texto"]) >= 80)):
            # A frase continua: foi a mudança de página ou de coluna que a partiu.
            ultima["texto"] += "\n" + texto
            ultima["corpo"] += "\n" + texto
            return
        self.juntar(tipo, marcador, pai, texto, corpo)


def _unidades(texto: str, rotulo: str, titulo: str) -> list[dict]:
    divisor = _Divisor()
    linhas = texto.split("\n")
    if rotulo and linhas and linhas[0].strip() == rotulo.strip():
        divisor.juntar("cabeçalho", "", "", linhas.pop(0), titulo)
    tabela: list[str] = []
    for linha in [*linhas, ""]:
        if " | " in f" {linha} ":
            tabela.append(linha)
            continue
        if tabela:
            divisor.tabela(tabela)
            tabela = []
        if linha.strip():
            divisor.linha(linha.strip())
    return divisor.unidades


def _ambito(no: dict | None, por_id: dict) -> str:
    """O anexo em que a parte está («corpo» fora dos anexos): o art. 1.º de um regulamento
    anexo não se confunde com o art. 1.º da convenção."""
    visto = set()
    while no and no["id"] not in visto:
        visto.add(no["id"])
        no = por_id.get(no.get("pai"))
        if no and no["tipo"] == "anexo":
            return chave("anexo", no["rotulo"]) or normalizar(no["rotulo"])
    return "corpo"


def _chave_seccao(no: dict, por_id: dict) -> str:
    partes, visto = [], set()
    while no and no["id"] not in visto and no["tipo"] in {"capitulo", "seccao"}:
        visto.add(no["id"])
        partes.append(normalizar(re.split(r"\s+[-–—]\s+", no["rotulo"], maxsplit=1)[0]))
        no = por_id.get(no.get("pai"))
    return "/".join(reversed(partes))


def documento(versao: dict) -> dict:
    """Documento comparável, a partir de `{"nos", "texto", "nome", "sha256", …}`."""
    texto, nos = versao["texto"], versao["nos"]
    por_id = {n["id"]: n for n in nos}
    folhas = sorted((n for n in nos if n.get("folha", True) and n["char_end"] > n["char_start"]),
                    key=lambda n: (n["char_start"], n["char_end"]))
    partes, de_no, posicao = [], {}, 0

    def abrir(no, tipo, rotulo, identificador, trecho, risco=""):
        curto, *titulo = re.split(r"\s+[-–—]\s+", rotulo, maxsplit=1)
        parte = {"tipo": tipo, "linha_rotulo": rotulo, "rotulo": curto, "titulo": titulo[0] if titulo else "",
                 "chave": identificador, "ambito": _ambito(no, por_id), "texto": trecho, "risco": risco,
                 "consolidado": bool(no) and no.get("origem") == "consolidado"}
        partes.append(parte)
        return parte

    for no in folhas:
        if texto[posicao:no["char_start"]].strip():
            abrir(None, "bloco", "Texto fora da estrutura", "", texto[posicao:no["char_start"]],
                  "texto que a extração não ligou a nenhuma parte")
        trecho = texto[max(posicao, no["char_start"]):no["char_end"]]
        posicao = max(posicao, no["char_end"])
        rotulo = no["rotulo"].strip()
        if no["tipo"] == "bloco":
            pai = de_no.get(no.get("pai"))
            if rotulo == "ASSINATURAS":
                abrir(no, "assinaturas", "Assinaturas", "assinaturas", trecho)
            elif pai is not None:
                pai["texto"] += trecho
            elif trecho.strip():
                abrir(no, "bloco", rotulo.capitalize(), normalizar(rotulo), trecho)
        elif trecho.strip():
            tipo = TIPOS.get(no["tipo"], "bloco")
            identificador = {"secção": lambda: _chave_seccao(no, por_id), "preâmbulo": lambda: "preambulo",
                             "bloco": lambda: ""}.get(tipo, lambda: chave(no["tipo"], rotulo))()
            de_no[no["id"]] = abrir(no, tipo, "Preâmbulo" if tipo == "preâmbulo" else rotulo, identificador, trecho)
    if texto[posicao:].strip():
        abrir(None, "bloco", "Texto fora da estrutura", "", texto[posicao:],
              "texto que a extração não ligou a nenhuma parte")

    # Numa alteração com republicação, compara-se o texto integral final.
    articulado = [p for p in partes if p["tipo"] in {"clausula", "artigo", "anexo"}]
    consolidado = [p for p in articulado if p["consolidado"]]
    excluidos = []
    if consolidado and len(consolidado) >= len(articulado) * 0.5:
        excluidos = [{"parte": p["rotulo"], "motivo": "fora da republicação consolidada", "texto": p["texto"].strip()}
                     for p in partes if not p["consolidado"]]
        partes = [p for p in partes if p["consolidado"]]

    grupos = []
    for parte in partes:
        parte.pop("consolidado")
        linha_rotulo = parte.pop("linha_rotulo")
        parte["texto"] = parte["texto"].strip()
        grupo = {"id": f"G{len(grupos) + 1:04d}", **parte}
        grupo["unidades"] = _unidades(parte["texto"], linha_rotulo, parte["titulo"])
        contagem: dict[tuple, int] = {}
        for u in grupo["unidades"]:
            codigo = (u["pai"], u["tipo"], u["marcador"])
            contagem[codigo] = contagem.get(codigo, 0) + 1
            u["id"] = f"{grupo['id']}/{u['pai'] or 'raiz'}/{u['tipo']}:{u['marcador'] or '_'}:{contagem[codigo]}"
        conteudo = [u for u in grupo["unidades"] if u["tipo"] != "cabeçalho"]
        grupo["corpo"] = "\n".join(u["texto"] for u in conteudo)
        grupo["forma"] = [u["tipo"] for u in conteudo]
        if grupo["tipo"] in {"clausula", "artigo"} and not conteudo \
                and not SEM_CORPO_LEGITIMO.search(normalizar(linha_rotulo)):
            grupo["risco"] = "cláusula sem corpo na extração"
        grupos.append(grupo)
    if not any(g["tipo"] in {"clausula", "artigo", "anexo"} for g in grupos):
        raise ValueError(f"{versao['nome']}: a extração não encontrou cláusulas, artigos nem anexos para comparar.")
    return {"nome": versao["nome"], "sha256": versao["sha256"], "extracao": versao["extracao"],
            "markdown_sha256": versao.get("markdown_sha256"), "grupos": grupos, "excluidos": excluidos}


def assinalar_fundidas(doc: dict, docling: dict | None) -> None:
    """Marca as tabelas que o Docling leu com células fundidas: a posição de um valor
    nessas tabelas não é segura. Sem o JSON do Docling, vale só a forma da grelha."""
    from .paginas import esqueleto
    fundidas = set()
    for tabela in (docling or {}).get("tables", []):
        celulas = (tabela.get("data") or {}).get("table_cells") or []
        if any(c.get("row_span", 1) > 1 or c.get("col_span", 1) > 1 for c in celulas if c.get("text")):
            fundidas.add("".join(sorted(esqueleto(" ".join(c.get("text", "") for c in celulas))[0])))
    for grupo in doc["grupos"]:
        for u in grupo["unidades"]:
            # Compara-se o conteúdo sem a ordem: a reconstrução pode trocar a das células.
            if u["tipo"] == "tabela" and not u["risco"] and "".join(sorted(esqueleto(u["texto"])[0])) in fundidas:
                u["risco"] = RISCO_FUNDIDAS

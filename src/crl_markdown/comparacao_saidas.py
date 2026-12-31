"""Ficheiros de uma comparação: tabela para o MAXQDA, documento de leitura e relatório técnico.

Tudo é derivado do resultado calculado, por regras fixas. As notas dizem o que mudou e
onde; não interpretam efeitos jurídicos nem calculam variações.
"""

import json
import re
import zipfile
from difflib import SequenceMatcher
from xml.sax.saxutils import escape

from .diacronia import DESLOCADA, ELIMINADA, FORMA, IGUAL, NOVA, RENUMERADA, RISCO, TEXTO, VALIDAR

ESTADOS = ("Nova", "Eliminada", "Alterada", "Renumerada", "Alterada só na forma", "Por validar", "Igual")
EXPLICACAO = {
    "Nova": "Existe só na versão nova.",
    "Eliminada": "Existe só na versão anterior.",
    "Alterada": "O conteúdo mudou: texto, números ou alíneas acrescentados, retirados, renumerados ou deslocados.",
    "Renumerada": "A cláusula mudou de número e manteve o conteúdo.",
    "Alterada só na forma": "Mudou apenas a forma (espaços, hífenes, pontuação sem contar as vírgulas, maiúsculas ou grafia "
                            "anterior ao Acordo Ortográfico). O conteúdo é o mesmo.",
    "Por validar": "As regras não decidem (fórmulas, tabelas com células fundidas, correspondências "
                   "ambíguas). Uma pessoa tem de confirmar no PDF.",
    "Igual": "Texto igual nas duas versões.",
}
CORES = {"Nova": "E2EFDA", "Eliminada": "FCE4D6", "Alterada": "FFF2CC", "Renumerada": "DDEBF7", "Alterada só na forma": "EDEDED",
         "Por validar": "F8CBAD"}
LIMITE_CELULA = 32767
COLUNAS = (("ID", 34), ("Document Group", 20), ("Cláusula anterior", 18), ("Cláusula nova", 18), ("Título", 34),
           ("Estado", 20), ("O que mudou", 50), ("Por validar", 11), ("Páginas BTE anterior", 12),
           ("Páginas BTE nova", 12), ("Texto anterior", 70), ("Texto novo", 70))


def _unidade(x: dict) -> str:
    tipo, marcador = x["tipo"], x["marcador"]
    if tipo == "número":
        return f"n.º {marcador}"
    if tipo == "subalínea":
        return f"n.º {marcador}" if "." in marcador else f"subalínea {marcador})"
    if tipo == "alínea":
        return f"alínea {marcador})"
    nomes = {"cabeçalho": "título", "tabela": "tabela", "fórmula": "fórmula", "corpo": "texto"}
    if tipo in nomes:
        return nomes[tipo]
    inicio = " ".join(x["texto"].split()).lstrip("–—•- ").replace(";", ",")
    inicio = inicio[:45].rsplit(" ", 1)[0] + "…" if len(inicio) > 45 else inicio
    return f"parágrafo «{inicio}»" if inicio else "parágrafo"


_FEMININAS = ("alínea", "subalínea", "tabela", "fórmula")
_NOVO, _ELIMINADO = dict.fromkeys(_FEMININAS, "nova"), dict.fromkeys(_FEMININAS, "eliminada")


def _diferenca(linha: dict) -> dict | None:
    """O que mudou numa unidade: `{"nome", "tipo", "tipos", "nota"}`; `None` se nada mudou."""
    classes, a, b = set(linha["classes"]), linha["anterior"], linha["novo"]
    if classes == {IGUAL}:
        return None
    nome, tipos = _unidade(b or a), []
    if classes & {VALIDAR, RISCO}:
        tipos, nota = ["por_validar"], f"{nome}: por validar"
    elif NOVA in classes:
        tipos, nota = ["novo"], f"{nome} {_NOVO.get((b or a)['tipo'], 'novo')}"
    elif ELIMINADA in classes:
        tipos, nota = ["eliminado"], f"{nome} {_ELIMINADO.get((b or a)['tipo'], 'eliminado')}"
    else:
        partes = [f"{_unidade(a)} passa a {nome}" if RENUMERADA in classes else nome]
        tipos += ["renumerado"] * (RENUMERADA in classes)
        if TEXTO in classes:
            tipos.append("texto")
            partes.append("texto alterado")
        elif FORMA in classes:
            tipos.append("forma")
            partes.append("só forma")
        if DESLOCADA in classes:
            tipos.append("deslocado")
            partes.append("mudou de posição")
        nota = ", ".join(partes)
    return {"nome": nome, "tipo": (b or a)["tipo"], "tipos": tipos, "nota": nota}


def _estado(parte: dict, unidades: list[dict]) -> str:
    classes = set(parte["classes"])
    internas = {c for u in unidades for c in u["classes"]}
    if NOVA in classes:
        return "Nova"
    if ELIMINADA in classes:
        return "Eliminada"
    if (classes | internas) & {TEXTO, NOVA, ELIMINADA} or internas & {RENUMERADA, DESLOCADA}:
        return "Alterada"
    if classes & {VALIDAR, RISCO}:
        return "Por validar"
    if RENUMERADA in classes:           # tenha ou não mudado também de posição
        return "Renumerada"
    if DESLOCADA in classes:
        return "Alterada"
    return "Alterada só na forma" if FORMA in classes | internas else "Igual"


def _paginas(x: dict | None) -> str:
    return ", ".join(map(str, x["paginas_bte"])) if x else ""


def clausulas(resultado: dict) -> list[dict]:
    """Uma entrada por cláusula, artigo, anexo, capítulo, preâmbulo ou assinaturas, com o
    estado, a nota do que mudou e os textos. A ordem é a da versão nova."""
    saida, linhas = [], resultado["linhas"]
    inicios = [i for i, r in enumerate(linhas) if r["nivel"] == "grupo"]
    por_parte = {}
    for posicao, i in enumerate(inicios):
        fim = inicios[posicao + 1] if posicao + 1 < len(inicios) else len(linhas)
        por_parte[linhas[i]["id"]] = [r for r in linhas[i + 1:fim] if DESLOCADA not in r["classes"]
                                      or not _outra_parte(r)]
    for i in inicios:
        r, unidades = linhas[i], por_parte[linhas[i]["id"]]
        a, b = r["anterior"], r["novo"]
        x = b or a
        artigo = x["tipo"] in ("clausula", "artigo")
        estado = _estado(r, unidades)
        diferencas = [d for d in map(_diferenca, unidades) if d]
        notas, geral = [d["nota"] for d in diferencas], []
        if estado == "Nova":
            nota = "Cláusula nova." if artigo else "Parte nova."
        elif estado == "Eliminada":
            nota = "Cláusula eliminada." if artigo else "Parte eliminada."
        elif estado == "Igual":
            nota = ""
        else:
            nota = "; ".join(notas) + "." if notas else ""
            if not (a and b):
                nota = ""
                geral.append(f"Sem correspondência certa: {r['criterio']}.")
            elif RISCO in r["classes"] and not notas:
                nota = ""
                geral.append(f"Por validar: {r['criterio']}.")
        for lado in (a, b):
            for tabela in resultado["linhas"]:
                if lado and _outra_parte(tabela) and tabela["anterior" if lado is a else "novo"]["clausula"] \
                        == lado["clausula"] and tabela["anterior" if lado is a else "novo"]["ambito"] == lado["ambito"]:
                    destino = tabela["novo" if lado is a else "anterior"]["clausula"]
                    geral.insert(0, f"Tabela igual {'passou para' if lado is a else 'veio de'} {destino}.")
                    estado = "Alterada" if estado in ("Igual", "Alterada só na forma", "Renumerada") else estado
        if DESLOCADA in r["classes"]:
            geral.insert(0, "Mudou de posição no documento.")
        if RENUMERADA in r["classes"]:
            geral.insert(0, f"Renumerada de {a['clausula']} para {b['clausula']}.")
        por_validar = any({VALIDAR, RISCO} & set(u["classes"]) for u in [r, *unidades])
        saida.append({
            "id": r["id"], "tipo": x["tipo"], "anterior": a["clausula"] if a else "", "nova": b["clausula"] if b else "",
            "titulo": x["titulo"], "estado": estado, "nota": " ".join(filter(None, [*geral, nota])),
            "geral": geral, "diferencas": diferencas, "por_validar": por_validar,
            "paginas_anterior": _paginas(a), "paginas_nova": _paginas(b), "corpo_vazio": x["corpo_vazio"],
            "texto_anterior": a["texto"] if a else "", "texto_novo": b["texto"] if b else ""})
    return saida


def _outra_parte(r: dict) -> bool:
    a, b = r["anterior"], r["novo"]
    return bool(r["nivel"] == "unidade" and a and b and a["tipo"] == b["tipo"] == "tabela"
                and r["criterio"].startswith("tabela igual e única"))


def contagem(resultado: dict) -> dict[str, int]:
    lista = clausulas(resultado)
    return {estado: sum(c["estado"] == estado for c in lista) for estado in ESTADOS}


def _visivel(valor):
    """O XML não representa certos caracteres de controlo: ficam com o código à vista."""
    if not isinstance(valor, str):
        return valor
    return "".join(c if c in "\t\n\r" or 32 <= ord(c) <= 0xD7FF or 0xE000 <= ord(c) <= 0xFFFD or ord(c) > 0xFFFF
                   else f"\\u{ord(c):04x}" for c in valor)


def _celula(texto: str) -> str:
    texto = _visivel(texto)
    if len(texto) <= LIMITE_CELULA:
        return texto
    aviso = (f"\n[Texto com {len(texto)} caracteres, cortado no limite do Excel. "
             "O texto integral está em leitura.docx e em resultado.json.]")
    return texto[:LIMITE_CELULA - len(aviso)] + aviso


def _folha(folha, colunas, linhas):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    folha.append([c for c, _ in colunas])
    alinhamento = Alignment(vertical="top", wrap_text=True)
    for linha in linhas:
        folha.append([_celula(v) if isinstance(v, str) else v for v in linha])
        for celula in folha[folha.max_row]:
            celula.alignment = alinhamento
            if isinstance(celula.value, str):
                celula.data_type = "s"      # «=R x 2» é texto do BTE, não uma fórmula do Excel
    for indice, (_, largura) in enumerate(colunas, 1):
        folha.column_dimensions[get_column_letter(indice)].width = largura
    for celula in folha[1]:
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor="17365D")
        celula.alignment = alinhamento
    folha.auto_filter.ref = f"A1:{get_column_letter(len(colunas))}{folha.max_row}"
    folha.freeze_panes = "B2"


def exportar_tabela(resultado: dict, destino) -> None:
    """`clausulas.xlsx`: uma folha, pronta para «Dados de inquérito» no MAXQDA."""
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill

    livro = Workbook()
    folha = livro.active
    folha.title = "Cláusulas"
    vistos, linhas = set(), []
    for c in clausulas(resultado):
        nome = c["nova"] or c["anterior"]
        if c["titulo"]:
            nome += f" ({c['titulo']})"
        nome = " ".join(nome.split())[:60]
        if nome.casefold() in vistos:
            nome = f"{nome[:52]} [{c['id']}]"
        vistos.add(nome.casefold())
        linhas.append([nome, c["estado"], c["anterior"], c["nova"], c["titulo"], c["estado"], c["nota"],
                       "Sim" if c["por_validar"] else "Não", c["paginas_anterior"], c["paginas_nova"],
                       c["texto_anterior"], c["texto_novo"]])
    _folha(folha, COLUNAS, linhas)
    for linha in folha.iter_rows(min_row=2, min_col=6, max_col=6):
        if linha[0].value in CORES:
            linha[0].fill = PatternFill("solid", fgColor=CORES[linha[0].value])
    livro.save(destino)


def exportar_tecnico(registo: dict, destino) -> None:
    """`tecnico.xlsx`: a correspondência unidade a unidade, para auditoria."""
    from openpyxl import Workbook

    resultado, ambiente = registo["resultado"], registo["ambiente"]
    livro = Workbook()
    resumo = livro.active
    resumo.title = "Resumo"
    linhas = [[estado, n, EXPLICACAO[estado]] for estado, n in contagem(resultado).items()]
    for nivel, nome in (("grupo", "Partes"), ("unidade", "Unidades")):
        linhas += [[f"{nome}: {classe}", n, "As categorias acumulam-se: a soma não é o total."]
                   for classe, n in resultado["resumo"][nivel].items()]
    _folha(resumo, (("Indicador", 44), ("N.º", 10), ("Significado", 90)), linhas)

    colunas = (("ID", 10), ("Nível", 10), ("Classificação", 28), ("Validação", 24), ("Critério", 40),
               ("Semelhança", 12), ("Cláusula anterior", 22), ("Unidade anterior", 24), ("Páginas BTE anterior", 12),
               ("Páginas PDF anterior", 12), ("Cláusula nova", 22), ("Unidade nova", 24), ("Páginas BTE nova", 12),
               ("Páginas PDF nova", 12), ("Texto anterior", 50), ("Texto novo", 50), ("Diferenças", 60))

    def lado(x, r):
        if not x:
            return ["", "", "", ""]
        return [x["clausula"], "" if r["nivel"] == "grupo" else _unidade(x), _paginas(x),
                ", ".join(map(str, x["paginas_pdf"]))]
    todas = [[r["id"], r["nivel"], "; ".join(r["classes"]), r["validacao"], r["criterio"], r["semelhanca"],
              *lado(r["anterior"], r), *lado(r["novo"], r),
              "" if r["nivel"] == "grupo" or not r["anterior"] else r["anterior"]["texto"],
              "" if r["nivel"] == "grupo" or not r["novo"] else r["novo"]["texto"], r["diferencas"]]
             for r in resultado["linhas"]]
    _folha(livro.create_sheet("Correspondência"), colunas, todas)
    _folha(livro.create_sheet("Por validar"), colunas,
           [linha for linha, r in zip(todas, resultado["linhas"]) if {VALIDAR, RISCO} & set(r["classes"])])
    _folha(livro.create_sheet("Alternativas"), (("ID", 10), ("Anterior", 40), ("Nova", 40), ("Semelhança", 12),
                                                ("Critério", 50)),
           [[r["id"], f"{c['clausula_anterior']} [{c['anterior']}]", f"{c['clausula_nova']} [{c['novo']}]",
             c["semelhanca"], c["criterio"]] for r in resultado["linhas"] for c in r["candidatos"]])
    _folha(livro.create_sheet("Excluído"), (("Versão", 12), ("Parte", 40), ("Motivo", 40), ("Texto", 90)),
           [[lado_, x["parte"], x["motivo"], x["texto"]] for lado_ in ("anterior", "novo")
            for x in resultado["excluidos"][lado_]])
    proveniencia = []
    for chave_, nome in (("anterior", "Versão anterior"), ("novo", "Versão nova")):
        doc = resultado["documentos"][chave_]
        proveniencia += [[f"{nome}: ficheiro", doc["nome"]], [f"{nome}: SHA-256 do PDF", doc["sha256"]],
                         [f"{nome}: extração", doc["extracao"]],
                         [f"{nome}: SHA-256 do Markdown", doc["markdown_sha256"] or ""],
                         [f"{nome}: conferência", ambiente["conferencia"][chave_]],
                         [f"{nome}: origem", ambiente["fonte"][chave_]]]
    proveniencia += [["Textos integrais confirmados", "sim" if resultado["textos_integrais"] else "não"],
                     ["Motor de comparação", resultado["motor"]],
                     ["Limites", json.dumps(resultado["limites"], ensure_ascii=False)],
                     ["Impressão digital do resultado", registo["sha256_resultado"]],
                     ["Versão da aplicação", ambiente["aplicacao"]], ["Data", ambiente["data"]]]
    proveniencia += [["Aviso", aviso] for aviso in ambiente["avisos"]]
    _folha(livro.create_sheet("Proveniência"), (("Campo", 40), ("Valor", 110)), proveniencia)
    livro.save(destino)


# Documento Word mínimo, escrito diretamente: sem dependências novas e com datas fixas. ------

_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
_FORMATOS = {
    "retirado": '<w:rPr><w:strike/><w:color w:val="C00000"/></w:rPr>',
    "novo": '<w:rPr><w:b/><w:color w:val="00703C"/><w:u w:val="single"/></w:rPr>',
    "forte": "<w:rPr><w:b/></w:rPr>", "nota": '<w:rPr><w:i/><w:color w:val="595959"/></w:rPr>'}


def _estilo(identificador, nome, tamanho, cor="", paragrafo="", nivel=None):
    esquema = f'<w:outlineLvl w:val="{nivel}"/>' if nivel is not None else ""
    return (f'<w:style w:type="paragraph" w:styleId="{identificador}"><w:name w:val="{nome}"/>'
            f'<w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:pPr>{paragrafo}{esquema}</w:pPr>'
            f'<w:rPr><w:b/><w:color w:val="{cor}"/><w:sz w:val="{tamanho}"/></w:rPr></w:style>')


_ESTILOS = (
    f'{_XML}<w:styles {_W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" '
    'w:cs="Calibri"/><w:sz w:val="21"/><w:lang w:val="pt-PT"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
    '<w:spacing w:after="60"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" '
    'w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
    + _estilo("Title", "Title", 36, "17365D", '<w:spacing w:after="200"/>')
    + _estilo("Heading1", "heading 1", 30, "17365D",
              '<w:keepNext/><w:pageBreakBefore/><w:spacing w:before="240" w:after="120"/>', 0)
    + _estilo("Heading2", "heading 2", 25, "1F4E79", '<w:keepNext/><w:spacing w:before="240" w:after="60"/>', 1)
    + _estilo("Heading3", "heading 3", 21, "404040", '<w:keepNext/><w:spacing w:before="120" w:after="40"/>', 2)
    + "</w:styles>")
_PACOTE = "http://schemas.openxmlformats.org/package/2006"
_OFICIO = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_TIPO = "application/vnd.openxmlformats-officedocument.wordprocessingml"
_PARTES = {
    "[Content_Types].xml": (
        f'{_XML}<Types xmlns="{_PACOTE}/content-types"><Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" '
        f'ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{_TIPO}.document.main+xml"/>'
        f'<Override PartName="/word/styles.xml" ContentType="{_TIPO}.styles+xml"/></Types>'),
    "_rels/.rels": (f'{_XML}<Relationships xmlns="{_PACOTE}/relationships"><Relationship Id="rId1" '
                    f'Type="{_OFICIO}/officeDocument" Target="word/document.xml"/></Relationships>'),
    "word/_rels/document.xml.rels": (f'{_XML}<Relationships xmlns="{_PACOTE}/relationships"><Relationship Id="rId1" '
                                     f'Type="{_OFICIO}/styles" Target="styles.xml"/></Relationships>'),
    "word/styles.xml": _ESTILOS,
}


def _texto(texto: str, formato: str = "") -> str:
    return f'<w:r>{_FORMATOS.get(formato, "")}<w:t xml:space="preserve">{escape(_visivel(texto))}</w:t></w:r>'


def _paragrafo(textos, estilo: str = "") -> str:
    propriedades = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f'<w:p>{propriedades}{"".join(textos)}</w:p>'


def _assinalar(anterior: str, novo: str):
    """Parágrafos dos dois textos com as palavras retiradas e acrescentadas assinaladas.

    Alinha primeiro as linhas; só as diferentes são comparadas palavra a palavra."""
    a, b = anterior.split("\n"), novo.split("\n")
    simples = [[" ".join(linha.split()) for linha in lado] for lado in (a, b)]
    saida_a, saida_b = [], []

    def palavras(linhas):
        return re.findall(r"\n|[^\S\n]+|\S+", "\n".join(linhas))

    def por(saida, partes, formato):
        for parte in partes:
            if parte == "\n":
                saida.append([])
            else:
                saida[-1].append(_texto(parte, formato if parte.strip() else ""))
    for tipo, a1, a2, b1, b2 in SequenceMatcher(None, *simples, autojunk=False).get_opcodes():
        if tipo == "equal":
            saida_a += [[_texto(linha)] for linha in a[a1:a2]]
            saida_b += [[_texto(linha)] for linha in b[b1:b2]]
            continue
        de_a, de_b = palavras(a[a1:a2]), palavras(b[b1:b2])
        linhas_a, linhas_b = [[]], [[]]
        for tipo_, x1, x2, y1, y2 in SequenceMatcher(None, de_a, de_b, autojunk=False).get_opcodes():
            por(linhas_a, de_a[x1:x2], "" if tipo_ == "equal" else "retirado")
            por(linhas_b, de_b[y1:y2], "" if tipo_ == "equal" else "novo")
        saida_a += linhas_a if a2 > a1 else []
        saida_b += linhas_b if b2 > b1 else []
    return saida_a, saida_b


def exportar_leitura(resultado: dict, destino) -> None:
    """`leitura.docx`: as cláusulas por estado, com as diferenças assinaladas no texto."""
    documentos, lista, total = resultado["documentos"], clausulas(resultado), contagem(resultado)
    corpo = [
        _paragrafo([_texto("Comparação de versões da convenção")], "Title"),
        _paragrafo([_texto("Versão anterior: ", "forte"), _texto(documentos["anterior"]["nome"])]),
        _paragrafo([_texto("Versão nova: ", "forte"), _texto(documentos["novo"]["nome"])]),
        _paragrafo([_texto("Como ler: ", "forte"), _texto("o texto retirado aparece "),
                    _texto("riscado a vermelho", "retirado"), _texto(" na versão anterior; o acrescentado aparece "),
                    _texto("sublinhado a verde", "novo"),
                    _texto(" na versão nova. As classificações seguem regras fixas e não são interpretação jurídica.")]),
        _paragrafo([_texto("Resumo", "forte")]),
        *(_paragrafo([_texto(f"{estado}: ", "forte"), _texto(f"{n}. {EXPLICACAO[estado]}")]) for estado, n in total.items()),
    ]
    if any("pdfplumber" in d["extracao"] for d in documentos.values()):
        corpo.append(_paragrafo([_texto("Atenção: pelo menos uma versão foi lida pelo método simples, sem a "
                                        "extração da aplicação. Confirme no PDF as diferenças que usar.", "forte")]))
    for estado in ESTADOS:
        if not total[estado]:
            continue
        corpo += [_paragrafo([_texto(f"{estado} ({total[estado]})")], "Heading1"),
                  _paragrafo([_texto(EXPLICACAO[estado], "nota")])]
        for c in (c for c in lista if c["estado"] == estado):
            nome = c["nova"] or c["anterior"]
            if c["anterior"] and c["nova"] and c["anterior"] != c["nova"]:
                nome += f" (antes {c['anterior']})"
            corpo.append(_paragrafo([_texto(nome + (f": {c['titulo']}" if c["titulo"] else ""))], "Heading2"))
            nota = [_texto("O que mudou: ", "forte"), _texto(c["nota"] + " ")] if c["nota"] else []
            if c["por_validar"] and estado != "Por validar":
                nota.append(_texto("Tem partes por validar. ", "forte"))
            paginas = [f"{qual} p. {c[campo]}" for qual, campo in (
                ("BTE anterior", "paginas_anterior"), ("BTE novo", "paginas_nova")) if c[campo]]
            if paginas:
                nota.append(_texto(f"Páginas: {'; '.join(paginas)}.", "nota"))
            if nota:
                corpo.append(_paragrafo(nota))
            antes, depois = c["texto_anterior"], c["texto_novo"]
            if estado == "Igual" or antes == depois:
                corpo += [_paragrafo([_texto(linha)]) for linha in (depois or antes).split("\n")]
            elif antes and depois:
                de_a, de_b = _assinalar(antes, depois)
                corpo += [_paragrafo([_texto("Versão anterior")], "Heading3"), *map(_paragrafo, de_a),
                          _paragrafo([_texto("Versão nova")], "Heading3"), *map(_paragrafo, de_b)]
            else:
                corpo += [_paragrafo([_texto(linha, "novo" if depois else "retirado")])
                          for linha in (depois or antes).split("\n")]
    documento = (f'{_XML}<w:document {_W}><w:body>{"".join(corpo)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                 '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" '
                 'w:gutter="0"/></w:sectPr></w:body></w:document>')
    escrever_zip(destino, {**_PARTES, "word/document.xml": documento})


def escrever_zip(destino, partes: dict) -> None:
    """ZIP com datas fixas: o mesmo conteúdo dá o mesmo ficheiro."""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as arquivo:
        for nome, dados in partes.items():
            info = zipfile.ZipInfo(nome, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0          # igual em Windows, macOS e Linux
            arquivo.writestr(info, dados.encode("utf-8") if isinstance(dados, str) else dados)

"""QDPX que assinala no MAXQDA as cláusulas alteradas, novas ou por validar (ADR-0038).

O texto de cada documento é o do Markdown em vigor, convertido pelas regras inferidas de
uma exportação REFI-QDA do MAXQDA 27.0.0 (ensaio de 07/12/2026 com um documento). O
ficheiro abre-se num projeto temporário e transfere-se por «trabalho em equipa» para o
projeto principal. Não se geram nem se alteram ficheiros próprios do MAXQDA. A mesma
entrada dá o mesmo ficheiro.
"""

import csv
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path

from .caminhos import longpath, replace_file
from .comparacao_saidas import clausulas, escrever_zip
from .comparacoes import MARCACAO, PASTA, RESULTADO, _alvos, ler_resultado
from .extracoes import Extracoes
from .paginas import esqueleto
from .pipeline import atomic_write

ESPACO = "urn:QDA-XML:project:1.0"
Q = f"{{{ESPACO}}}"
BASE = uuid.UUID("6f1c1e0a-5a5e-4c1b-9d0e-000000000c27")
DATA = "2026-01-01T00:00:00Z"          # fixa, para o ficheiro ser repetível
MARCAVEIS = {"clausula", "artigo", "anexo"}
ESTADOS = ("Alterada", "Nova", "Por validar")
LIMITE_COMENTARIO = 500                # o MAXQDA corta em 511
ANCORA, MINIMO, RAZAO = 60, 12, (0.8, 1.25)
TIPOS = {"texto": "Texto alterado", "novo": "Número ou alínea novos", "renumerado": "Renumeração interna",
         "tabela": "Tabela ou fórmula por validar", "fórmula": "Tabela ou fórmula por validar",
         "outro": "Outra parte por validar"}
# «Validada pela equipa» fica vazio: só pessoas o preenchem.
ARVORE = (("Estado", "Cláusula alterada"), ("Estado", "Cláusula nova"), ("Estado", "Só partes por validar"),
          ("Validação", "Confirmada pelo programa"), ("Validação", "Por validar"),
          ("Validação", "Validada pela equipa"),
          *(("Tipo de diferença", nome) for nome in dict.fromkeys(TIPOS.values())))
# Construções de Markdown ausentes do ensaio de referência: o MAXQDA pode tratá-las de outra forma.
POR_ENSAIAR = {
    "ênfase": re.compile(r"(?<!\\)(?:\*\*|__)"),
    "caracteres com barra invertida": re.compile(r"\\[\\`*_\[\]<>#.)|]"),
    "código": re.compile(r"(?<!\\)`"),
    "ligações": re.compile(r"(?<!\\)\[[^\]]*\]\([^)]*\)"),
    "listas numeradas": re.compile(r"^[ \t]*\d+\.[ \t]", re.M),
    "citações": re.compile(r"^[ \t]*>", re.M),
    "HTML": re.compile(r"(?<!\\)<[a-zA-Z/!][^>]*>"),
    "listas indentadas": re.compile(r"^[ \t]+[-*+][ \t]", re.M),
}
_SEPARADOR = re.compile(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?")


def texto_maxqda(markdown: str) -> tuple[str, list[int]]:
    """O texto tal como o MAXQDA o guarda e a posição de cada título.

    Desaparecem as linhas em branco e as marcas de título e de lista; cada parágrafo acaba
    em espaço e quebra de linha; cada célula de tabela é um parágrafo; uma tabela é seguida
    de um parágrafo vazio, que absorve uma última célula vazia."""
    saida, titulos, posicao, em_tabela = [], [], 0, False

    def juntar(texto):
        nonlocal posicao
        saida.append(texto)
        posicao += len(texto)

    def fechar_tabela():
        nonlocal em_tabela
        if em_tabela and saida[-1] != "\n":
            juntar("\n")
        em_tabela = False
    for linha in markdown.replace("\r\n", "\n").split("\n"):
        limpa = linha.strip()
        if not limpa:
            fechar_tabela()
        elif limpa.startswith("|"):
            em_tabela = True
            if not _SEPARADOR.fullmatch(limpa):
                for celula in re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", limpa)):
                    juntar(celula.strip() + " \n" if celula.strip() else "\n")
        else:
            fechar_tabela()
            if re.match(r"#{1,6}\s+", linha):
                titulos.append(posicao)
            juntar(re.sub(r"^[-*+]\s+", "", re.sub(r"^#{1,6}\s+", "", linha)) + " \n")
    if em_tabela:
        fechar_tabela()
    return "".join(saida).removesuffix(" \n"), titulos


def _ocorrencias(texto: str, procurado: str) -> list[int]:
    if len(procurado) < MINIMO:
        return []
    return [m.start() for m in re.finditer(f"(?={re.escape(procurado)})", texto)]


def _localizar(texto: str, titulos: list[int], reduzido: tuple[str, list[int]], clausula: str) -> dict:
    """Início e fim da cláusula, sem depender de espaços, pontuação nem hífenes."""
    letras, posicoes = reduzido
    procurado = esqueleto(clausula)[0]
    achados, metodo = _ocorrencias(letras, procurado), "texto integral"
    if len(achados) == 1:
        inicio, fim = achados[0], achados[0] + len(procurado)
    else:
        falha = {"inicio": None, "fim": None, "confirmada": False,
                 "metodo": f"ambígua ({len(achados)} ocorrências)" if achados else "não localizada"}
        if len(procurado) <= 2 * ANCORA:
            return falha
        inicios, fins = _ocorrencias(letras, procurado[:ANCORA]), _ocorrencias(letras, procurado[-ANCORA:])
        fins = [f + ANCORA for f in fins if len(inicios) == 1 and f >= inicios[0] + ANCORA]
        if not fins or not RAZAO[0] <= (fins[0] - inicios[0]) / len(procurado) <= RAZAO[1]:
            return falha
        inicio, fim, metodo = inicios[0], fins[0], "início e fim"
    inicio, fim = posicoes[inicio], posicoes[fim - 1] + 1
    while inicio > 0 and texto[inicio - 1] != "\n" and not texto[inicio - 1].isalnum():
        inicio -= 1
    while fim < len(texto) and texto[fim] != "\n" and not texto[fim].isalnum():
        fim += 1
    seguinte = min([t for t in titulos if t > inicio] + [len(texto)])
    confirmada = inicio in titulos and not any(c.isalnum() for c in texto[fim:seguinte])
    if confirmada:
        fim = len(texto[:seguinte].rstrip())
    return {"inicio": inicio, "fim": fim, "metodo": metodo, "confirmada": confirmada}


def _diferencas(nota: str) -> dict[str, list[str]]:
    """Unidades por tipo de diferença, a partir da nota escrita por `comparacao_saidas`."""
    tipos: dict[str, list[str]] = {k: [] for k in ("texto", "novo", "eliminado", "renumerado", "forma", *TIPOS)}
    for parte in re.split(r";\s", nota.rstrip(". ")):
        nome = re.split(r",\s|:\s| passa a | novo$| eliminado$", parte, maxsplit=1)[0]
        if parte.endswith(": por validar"):
            tipos[nome if nome in ("tabela", "fórmula") else "outro"].append(nome)
            continue
        if " passa a " in parte and not parte.startswith("Renumerada"):
            tipos["renumerado"].append(parte.split(",")[0])
        for fim, tipo in ((" novo", "novo"), (" eliminado", "eliminado"), ("texto alterado", "texto"),
                          ("só forma", "forma")):
            if fim in parte and (parte.endswith(fim) or tipo in ("texto", "forma")):
                tipos[tipo].append(nome.split(". ")[-1])
    return tipos


def _comentario(clausula: dict) -> str:
    if clausula["estado"] == "Nova":
        return "Cláusula nova."
    d = _diferencas(clausula["nota"])

    def lista(nomes):
        citados = list(dict.fromkeys(n for n in nomes if not n.startswith("parágrafo")))
        paragrafos = sum(n.startswith("parágrafo") for n in nomes)
        partes = citados[:4] + ([f"mais {len(citados) - 4}"] if len(citados) > 4 else [])
        return ", ".join(partes + ([f"{paragrafos} parágrafo{'s' * (paragrafos > 1)}"] if paragrafos else []))
    frases = [f"{inicio}: {lista(d[tipo])}." for inicio, tipo in (
        ("Texto alterado", "texto"), ("Novo", "novo"), ("Eliminado", "eliminado")) if d[tipo]]
    if d["renumerado"]:
        frases.append(f"Renumerações internas: {len(d['renumerado'])}.")
    por_validar = d["tabela"] + d["fórmula"] + d["outro"]
    if por_validar:
        frases.append("Por validar: " + ", ".join(f"{n} {nome}" if nome in ("tabela", "fórmula") and n > 1 else nome
                                                  for nome, n in Counter(por_validar).items()) + ".")
    if d["forma"]:
        frases.append(f"Só na forma: {len(d['forma'])}.")
    # Renumeração, deslocação e motivos ficam como estão na nota.
    gerais = re.match(r"(?:(?:Renumerada de|Mudou de posição|Tabela igual|Sem correspondência|Por validar:)[^.]*"
                      r"(?:\.ª[^.]*)*\.\s*)+", clausula["nota"])
    texto = " ".join(([gerais[0].strip()] if gerais else []) + frases) or clausula["nota"] or "Sem detalhe."
    return texto if len(texto) <= LIMITE_COMENTARIO else texto[:LIMITE_COMENTARIO - 1] + "…"


def _subcodigos(clausula: dict) -> list[tuple[str, str]]:
    estado = {"Nova": "Cláusula nova", "Alterada": "Cláusula alterada"}.get(clausula["estado"], "Só partes por validar")
    d = _diferencas(clausula["nota"])
    return [("Estado", estado),
            ("Validação", "Por validar" if clausula["por_validar"] else "Confirmada pelo programa"),
            *dict.fromkeys(("Tipo de diferença", nome) for tipo, nome in TIPOS.items() if d[tipo])]


def _guid(*partes: str) -> str:
    return str(uuid.uuid5(BASE, "\x1f".join(partes)))


def _qdpx(documentos: list[dict], codigo: str) -> bytes:
    ET.register_namespace("", ESPACO)
    pessoa = _guid("user", "comparador")
    projeto = ET.Element(Q + "Project", name="Marcação de alterações", origin="CRL PDF Markdown",
                         creationDateTime=DATA, modifiedDateTime=DATA)
    ET.SubElement(ET.SubElement(projeto, Q + "Users"), Q + "User", guid=pessoa, id="CMP", name="comparador")
    codigos = ET.SubElement(ET.SubElement(projeto, Q + "CodeBook"), Q + "Codes")
    elementos = {(): ET.SubElement(codigos, Q + "Code", guid=_guid("codigo", codigo), name=codigo,
                                   isCodable="true", color="#e53935")}
    for caminho in ARVORE:
        for ate in (1, 2):
            ramo = caminho[:ate]
            if ramo not in elementos:
                elementos[ramo] = ET.SubElement(elementos[ramo[:-1]], Q + "Code", guid=_guid("codigo", codigo, *ramo),
                                                name=ramo[-1], isCodable="true")
    fontes, textos = ET.SubElement(projeto, Q + "Sources"), {}
    for d in documentos:
        guid = _guid("doc", d["nome"])
        fonte = ET.SubElement(fontes, Q + "TextSource", guid=guid, name=d["nome"],
                              plainTextPath=f"internal://{guid}.txt", creatingUser=pessoa, creationDateTime=DATA)
        textos[f"Sources/{guid}.txt"] = d["texto"]
        for m in (m for m in d["marcas"] if m["inicio"] is not None):
            for ramo in [(), *m["subcodigos"]]:
                chave = (d["nome"], m["id"], *ramo)
                selecao = ET.SubElement(
                    fonte, Q + "PlainTextSelection", guid=_guid("sel", *chave), name=m["nome"][:250],
                    startPosition=str(m["inicio"]), endPosition=str(m["fim"]), creatingUser=pessoa, creationDateTime=DATA)
                if not ramo:
                    ET.SubElement(selecao, Q + "Description").text = m["comentario"]
                codificacao = ET.SubElement(selecao, Q + "Coding", guid=_guid("cod", *chave), creatingUser=pessoa,
                                            creationDateTime=DATA)
                ET.SubElement(codificacao, Q + "CodeRef", targetGUID=elementos[ramo].get("guid"))
    memoria = BytesIO()
    escrever_zip(memoria, {"project.qde": ET.tostring(projeto, encoding="utf-8", xml_declaration=True), **textos})
    return memoria.getvalue()


def ler_exportacao(caminho: Path) -> dict[str, str]:
    """Texto de cada documento de uma exportação REFI-QDA do MAXQDA."""
    textos = {}
    try:
        with zipfile.ZipFile(caminho) as arquivo:
            nomes = {n.lower(): n for n in arquivo.namelist()}
            bruto = arquivo.read(nomes["project.qde"])
            if b"<!DOCTYPE" in bruto[:4096] or b"<!ENTITY" in bruto[:4096]:
                raise ValueError("A exportação tem definições XML que não são de um projeto REFI-QDA.")
            repetidos = Counter()
            for fonte in ET.fromstring(bruto).iter(Q + "TextSource"):
                interno = fonte.get("plainTextPath", "").split("internal://", 1)[-1].lower()
                nome = nomes.get("sources/" + interno) or nomes.get(interno)
                if nome:
                    repetidos[fonte.get("name")] += 1
                    textos[fonte.get("name")] = arquivo.read(nome).decode("utf-8")
    except (zipfile.BadZipFile, KeyError, ET.ParseError, UnicodeDecodeError) as erro:
        raise ValueError(f"{Path(caminho).name} não é uma exportação REFI-QDA legível.") from erro
    return {nome: texto for nome, texto in textos.items() if repetidos[nome] == 1}


def _documento(pasta: Path, extracoes: Extracoes, exportados: dict[str, str] | None) -> dict:
    registo = ler_resultado(pasta)
    if registo is None:
        raise ValueError(f"{pasta.name}: ainda não foi comparada.")
    resultado = registo["resultado"]
    novo = resultado["documentos"]["novo"]
    versao = extracoes.obter(novo["sha256"])
    d = {"nome": pasta.name, "pasta": pasta.name, "texto": "", "marcas": [], "eliminadas": [], "sem_par": [], "bloqueios": [],
         "conferir": [], "ano": pasta.name[:4]}
    if versao is None:
        d["bloqueios"].append("a versão atual não tem Markdown da aplicação; converta-a e refaça a comparação")
        return d
    d["nome"] = versao["documento"]
    if versao["markdown_sha256"] != novo["markdown_sha256"]:
        d["bloqueios"].append("o Markdown mudou depois da comparação; refaça a comparação")
        return d
    markdown = Path(longpath(versao["markdown"])).read_text(encoding="utf-8")
    d["texto"], titulos = texto_maxqda(markdown)
    if not versao["aprovada"]:
        d["conferir"].append(f"o Markdown está {versao['conferencia']}; se for corrigido, as marcas mudam de sítio")
    if exportados is None:
        d["conferir"].append("o texto não foi confirmado com uma exportação REFI-QDA do projeto")
    elif d["nome"] not in exportados:
        d["conferir"].append("a exportação não tem um documento único com este nome; o texto não foi confirmado")
    elif exportados[d["nome"]] != d["texto"]:
        d["bloqueios"].append("o texto no MAXQDA não coincide com o Markdown: as marcas ficariam deslocadas")
    ensaiado = exportados is not None and exportados.get(d["nome"]) == d["texto"]
    por_ensaiar = [nome for nome, regra in POR_ENSAIAR.items() if regra.search(markdown)]
    if por_ensaiar and not ensaiado:
        d["conferir"].append(f"o Markdown tem construções ainda não ensaiadas no MAXQDA ({', '.join(por_ensaiar)}); "
                             "confirme com uma exportação REFI-QDA")
    reduzido = esqueleto(d["texto"])
    for c in clausulas(resultado):
        if c["tipo"] not in MARCAVEIS:
            continue
        nome = (c["nova"] or c["anterior"]) + (f" ({c['titulo']})" if c["titulo"] else "")
        if not c["nova"]:
            d["eliminadas" if c["estado"] == "Eliminada" else "sem_par"].append(nome)
        elif c["estado"] in ESTADOS:
            d["marcas"].append({"id": c["id"], "nome": nome, "estado": c["estado"], "comentario": _comentario(c),
                                "subcodigos": _subcodigos(c),
                                **_localizar(d["texto"], titulos, reduzido, c["texto_novo"])})
    certas = sorted((m["inicio"], m["fim"]) for m in d["marcas"] if m["inicio"] is not None)
    if any(b[0] < a[1] for a, b in zip(certas, certas[1:])) or any(not 0 <= i < f <= len(d["texto"]) for i, f in certas):
        d["bloqueios"].append("há marcas sobrepostas ou fora do texto")
    por_ancora = sum(m["metodo"] == "início e fim" for m in d["marcas"])
    if por_ancora:
        d["conferir"].append(f"{por_ancora} cláusulas localizadas só pelo início e pelo fim")
    divergem = sum(m["inicio"] is not None and not m["confirmada"] for m in d["marcas"])
    if divergem:
        d["conferir"].append(f"{divergem} cláusulas não começam e acabam nos títulos do Markdown")
    return d


def _verificacao(nome: str, veredicto: str, documentos: list[dict], impressao: str) -> str:
    def escapar(texto):
        return texto.replace("\n", " / ").replace("|", "\\|").strip()
    linhas = [f"# Verificação da marcação {nome}", "", f"Veredicto: **{veredicto}**.", "",
              f"SHA-256 do QDPX: `{impressao}`." if impressao else "O QDPX não foi gerado."]
    for d in documentos:
        localizadas = [m for m in d["marcas"] if m["inicio"] is not None]
        faltam = [m["nome"] + f" ({m['metodo']})" for m in d["marcas"] if m["inicio"] is None]
        linhas += ["", f"## {d['nome']}", "", f"{len(localizadas)} de {len(d['marcas'])} cláusulas marcadas."]
        for titulo, itens in (("Bloqueios", d["bloqueios"]), ("Pontos a conferir", d["conferir"]),
                              ("Não localizadas, a marcar à mão", faltam),
                              ("Eliminadas, que não existem no texto novo", d["eliminadas"]),
                              ("Só na versão anterior, por validar", d["sem_par"])):
            if itens:
                linhas += ["", f"### {titulo}: {d['nome']}", "", *(f"{n}. {item}" for n, item in enumerate(itens, 1))]
        if localizadas:
            fixas = [localizadas[0], localizadas[len(localizadas) // 2], localizadas[-1]]
            amostra = [m for m in localizadas if m in fixas or not m["confirmada"] or m["metodo"] == "início e fim"]
            linhas += ["", f"### Conferir no MAXQDA depois de importar: {d['nome']}", "",
                       "| Cláusula | Começa em | Acaba em |", "| --- | --- | --- |"]
            linhas += [f"| {escapar(m['nome'])} | {escapar(d['texto'][m['inicio']:m['inicio'] + 45])} "
                       f"| {escapar(d['texto'][max(m['inicio'], m['fim'] - 45):m['fim']])} |" for m in amostra]
    return "\n".join(linhas) + "\n"


def _proximo(base: Path) -> str:
    usados = [int(m[1]) for p in base.glob("marcas_*") if (m := re.match(r"marcas_(\d+)", p.name))]
    return f"marcas_{max(usados, default=0) + 1:02d}"


def marcar(root: Path, *, pastas=None, exportacao: Path | None = None, textos=()) -> dict:
    """Gera `3_analise/comparacoes/_marcacao/marcas_NN.qdpx` e o relatório de verificação."""
    alvos = [p for p in _alvos(root, pastas) if pastas or (p / RESULTADO).is_file()]
    if not alvos:
        raise ValueError("Ainda não há comparações feitas para marcar.")
    extracoes = Extracoes(root, textos)
    exportados = ler_exportacao(exportacao) if exportacao else None
    documentos = [_documento(p, extracoes, exportados) for p in alvos]
    anos = {d["ano"] for d in documentos}
    if len(anos) > 1:
        raise ValueError("As convenções escolhidas são de anos diferentes; marque um ano de cada vez.")
    codigo = f"Alterado em {anos.pop()}"
    if any(d["bloqueios"] for d in documentos):
        veredicto = "BLOQUEADO"
    elif any(m["inicio"] is None for d in documentos for m in d["marcas"]):
        veredicto = "INCOMPLETO"
    elif any(d["conferir"] for d in documentos):
        veredicto = "PRONTO, COM PONTOS A CONFERIR"
    else:
        veredicto = "PRONTO"
    base = Path(root) / PASTA / MARCACAO
    base.mkdir(parents=True, exist_ok=True)
    nome = _proximo(base)
    qdpx, impressao = None, ""
    if veredicto != "BLOQUEADO":
        dados = _qdpx(documentos, codigo)
        impressao = sha256(dados).hexdigest()
        qdpx = base / f"{nome}.qdpx"
        temporario = longpath(base) / f".{nome}.part"
        temporario.write_bytes(dados)
        replace_file(temporario, longpath(qdpx))
    verificacao = base / f"{nome}_verificacao.md"
    atomic_write(verificacao, _verificacao(nome, veredicto, documentos, impressao))
    tabela = StringIO(newline="")
    escritor = csv.writer(tabela, delimiter=";", lineterminator="\n")
    escritor.writerow(["documento", "clausula", "estado", "localizacao", "confirmada_pelos_titulos", "inicio", "fim",
                       "subcodigos", "comentario"])
    for d in documentos:
        for m in d["marcas"]:
            escritor.writerow([d["nome"], m["nome"], m["estado"], m["metodo"], "sim" if m["confirmada"] else "não",
                               m["inicio"], m["fim"], " | ".join(" > ".join(s) for s in m["subcodigos"]), m["comentario"]])
        for estado, nomes in (("Eliminada", d["eliminadas"]), ("Por validar", d["sem_par"])):
            for nome_ in nomes:
                escritor.writerow([d["nome"], nome_, estado, "não existe no texto novo", "", "", "", "", ""])
    atomic_write(base / f"{nome}.csv", tabela.getvalue())
    marcadas = sum(m["inicio"] is not None for d in documentos for m in d["marcas"])
    total = sum(len(d["marcas"]) for d in documentos)
    pontos = [f"{d['nome']}: {ponto}" for d in documentos for ponto in d["bloqueios"] + d["conferir"]]
    texto = "\n".join([f"{veredicto}: {marcadas} de {total} cláusulas localizadas em {len(documentos)} documento(s).",
                       *pontos, f"QDPX: {qdpx}" if qdpx else "O QDPX não foi gerado.", f"Verificação: {verificacao}"])
    return {"veredicto": veredicto, "qdpx": qdpx, "verificacao": verificacao, "marcadas": marcadas, "a_marcar": total,
            "texto": texto}

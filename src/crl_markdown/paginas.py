"""Página do BTE de cada parte de uma convenção, lida no próprio PDF.

A estrutura guardada pela aplicação não tem páginas. Em vez de mudar a extração (o que
obrigaria a repetir todas as conversões), procura-se cada linha do texto nas páginas do
PDF. Só conta uma linha que apareça numa única página; o resto fica em branco. A página
nunca é estimada (ADR-0038).
"""

import re
import unicodedata

from .caminhos import longpath

MINIMO = 25            # letras e algarismos: abaixo disto uma linha repete-se por acaso
RODAPE = re.compile(r"^\s*BTE\s*\d*\s*\|\s*(\d{1,5})\s*$", re.MULTILINE)
CABECALHO_ANTIGO = re.compile(r"Boletim do Trabalho e Emprego,?\s*n\.?\s*º\s*\d+", re.IGNORECASE)
# «…, n.º 45, 8/12/2018» até 2021; «… 41 8 novembro 2024» depois.
IDENTIFICACAO = re.compile(r"Boletim\s+do\s+Trabalho\s+e\s+Emprego,?\s*(?:n\.?\s*º\s*)?(\d{1,2}),?\s+"
                           r"(\d{1,2})\s*(?:/|\s(?:de\s+)?)\s*(\d{1,2}|[a-zç]+)\s*(?:/|\s(?:de\s+)?)\s*((?:19|20)\d{2})\b",
                           re.IGNORECASE)
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")
NUMERO_SOLTO = re.compile(r"^\s*(\d{1,5})\s*$")


def esqueleto(texto: str) -> tuple[str, list[int]]:
    """Só letras e algarismos, em minúsculas, com a posição de cada um no original."""
    letras, posicoes = [], []
    for i, original in enumerate(texto):
        if original.isalnum():
            for c in unicodedata.normalize("NFKC", original).casefold():
                letras.append(c)
                posicoes.append(i)
    return "".join(letras), posicoes


def ler(pdf) -> list[dict]:
    """Por página: o número impresso no BTE, se houver, e o texto reduzido."""
    import pypdfium2

    paginas = []
    # Em memória: a biblioteca não abre caminhos longos no Windows.
    documento = pypdfium2.PdfDocument(longpath(pdf).read_bytes())
    try:
        for pagina in documento:
            leitor = pagina.get_textpage()
            texto = leitor.get_text_range().replace("\r", "")
            leitor.close()
            pagina.close()
            rodapes = {int(n) for n in RODAPE.findall(texto)}
            if not rodapes and CABECALHO_ANTIGO.search(texto):
                linhas = [linha for linha in texto.split("\n") if linha.strip()]
                rodapes = {int(m[1]) for linha in (*linhas[:2], *linhas[-2:]) if (m := NUMERO_SOLTO.match(linha))}
            paginas.append({"bte": rodapes.pop() if len(rodapes) == 1 else None, "texto": esqueleto(texto)[0]})
    finally:
        documento.close()
    return paginas


def identificar(pdf) -> tuple[int, int, str] | None:
    """`(ano, número do BTE, data dd/mm/aaaa)` do cabeçalho das duas primeiras páginas, se for claro."""
    import pypdfium2

    documento = pypdfium2.PdfDocument(longpath(pdf).read_bytes())
    encontrados = set()
    try:
        for indice in range(min(2, len(documento))):
            pagina = documento[indice]
            leitor = pagina.get_textpage()
            linhas = [linha for linha in leitor.get_text_range().replace("\r", "").split("\n") if linha.strip()]
            leitor.close()
            pagina.close()
            # Só o cabeçalho: no corpo, uma convenção cita os BTE das versões que altera.
            for linha in linhas[:5]:
                if not (m := IDENTIFICACAO.match(linha.strip())):
                    continue
                mes = int(m[3]) if m[3].isdigit() else MESES.index(m[3].lower()) + 1 if m[3].lower() in MESES else 0
                if 1 <= mes <= 12 and 1 <= int(m[1]) <= 53:
                    encontrados.add((int(m[4]), int(m[1]), f"{int(m[2]):02d}/{mes:02d}/{m[4]}"))
    finally:
        documento.close()
    return encontrados.pop() if len(encontrados) == 1 else None


def _unica(paginas: list[dict], procurado: str) -> int | None:
    encontradas = [n for n, pagina in enumerate(paginas) if procurado in pagina["texto"]]
    return encontradas[0] if len(encontradas) == 1 else None


def localizar(doc: dict, paginas: list[dict]) -> int:
    """Põe `paginas_pdf` e `paginas_bte` em cada parte e unidade; devolve quantas partes ficaram sem página."""
    sem_pagina = 0

    def gravar(alvo, encontradas):
        # O texto de uma parte é seguido: entre duas páginas certas, as do meio também o são.
        folhas = list(range(min(encontradas), max(encontradas) + 1)) if encontradas else []
        alvo["paginas_pdf"] = [n + 1 for n in folhas]
        alvo["paginas_bte"] = [paginas[n]["bte"] for n in folhas if paginas[n]["bte"] is not None]

    def da_linha(linha):
        reduzida = esqueleto(linha)[0]
        if len(reduzida) < MINIMO:
            return set()
        inteira = _unica(paginas, reduzida)
        if inteira is not None:
            return {inteira}
        if len(reduzida) < 2 * MINIMO:
            return set()
        # A linha pode passar de uma página para a seguinte.
        inicio, fim = _unica(paginas, reduzida[:MINIMO]), _unica(paginas, reduzida[-MINIMO:])
        return {inicio, fim} if None not in (inicio, fim) and 0 <= fim - inicio <= 1 else set()

    for grupo in doc["grupos"]:
        do_grupo = set()
        for u in grupo["unidades"]:
            if u["tipo"] == "tabela":
                linhas = [linha.replace("|", " ") for linha in u["texto"].split("\n")]
            else:
                linhas = u["texto"].split("\n")
            encontradas = set().union(*(da_linha(linha) for linha in linhas)) if linhas else set()
            if u["tipo"] == "cabeçalho" and not encontradas:
                curto = _unica(paginas, esqueleto(u["texto"])[0]) if len(esqueleto(u["texto"])[0]) >= 12 else None
                encontradas = {curto} if curto is not None else set()
            gravar(u, encontradas)
            do_grupo |= encontradas
        if do_grupo and max(do_grupo) - min(do_grupo) > 60:
            do_grupo = set()       # achados incompatíveis com uma parte seguida
        gravar(grupo, do_grupo)
        sem_pagina += not do_grupo
    return sem_pagina

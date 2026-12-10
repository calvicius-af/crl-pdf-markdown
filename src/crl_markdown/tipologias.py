"""Natureza documental e relações explícitas, sem alterar os tipos publicados."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

RECURSO = Path(__file__).with_name("vocabularios") / "tipologias_documentais.json"
CAMPOS = ("familia", "familia_origem", "tipo_documental", "ambito_documental", "regra_tipologia",
          "tipologia_versao", "tipo_acordo_base", "referencia_acordo_base", "texto_consolidado",
          "operacao_documental", "processo_irct", "relacoes_documentais")
# Referência a um acordo publicado no Diário da República (`n.º 11/2021`); o ano
# termina aí (`11/20210` não é referência). Partilhado com as variáveis MAXQDA.
RE_ACORDO = re.compile(
    r"acordo\s+colec?tivo\s+(?:de\s+trabalho\s+)?n\.?\s*[º°o]?\s*(\d+)/(\d{4})(?!\d)", re.I)
RE_BTE = re.compile(
    r"^\s*([A-Z][A-Z-]*)\.\s*(\d{8}|\d{2}/\d{2}/\d{4})\.(\d+)/(\d{4})\s*$")
# ACEP pelo título, tolerando a gralha «cmpregador» que ocorre no índice (130/2026).
RE_ACEP_TITULO = re.compile(r"acordo coletivo de [ec]mpregador publico")
# Acordo coletivo de carreiras gerais (ACCG) pelo título ou contexto (issue #45). Só a
# designação do acordo: um ACEP municipal pode referir os trabalhadores das carreiras gerais.
RE_ACCG_CONTEXTO = re.compile(r"acordo colec?tivo de carreiras gerais|\baccg\b")
RE_AVISO = re.compile(r"^aviso\s+n\.?\s*[º°o]?\s*(\d+)/(\d{4})", re.I)
# Nome crl2026 (ADR-0023): ano, BTE, âmbito, família, SEQ, OBRA e, nas retificações e
# deliberações, a versão abrangida (`_537-2024`) antes das siglas.
RE_NOME_CRL2026 = re.compile(
    r"^\d{4}_\d{2}_(?P<ambito>[PSA])_(?P<familia>[CEDXJV])_\d{3}_[^_]+(?P<versao>_\d{3}-\d{4})?_")
PERFIL_FAMILIA_CRL2026 = {"E": "portaria", "X": "cessacao_vigencia", "V": "aviso",
                          "D": "adesao", "J": "acordao"}
# Título do documento, nas primeiras linhas: o nome crl2026 não distingue uma
# retificação de uma deliberação, nem uma convenção da sua alteração (issue #67).
RE_TITULO_RETIFICACAO = re.compile(r"\bre(?:c)?tificacao\b")
RE_TITULO_ALTERACAO = re.compile(r"\baltera(?:cao|coes)\b")


def normalizar(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto or ""))
                   if unicodedata.category(c) != "Mn")


def _perfil_crl2026(doc_id, titulo):
    """Perfil pelo nome crl2026, com o título como recurso onde o nome não basta."""
    match = RE_NOME_CRL2026.match(doc_id)
    if not match:
        return None
    if match["familia"] in PERFIL_FAMILIA_CRL2026:
        return PERFIL_FAMILIA_CRL2026[match["familia"]]
    titulo = normalizar(titulo).lower()
    if match["versao"]:  # na família C, só retificações e deliberações levam versão
        return "retificacao" if RE_TITULO_RETIFICACAO.search(titulo) else \
            "deliberacao_comissao_paritaria"
    alteracao = bool(RE_TITULO_ALTERACAO.search(titulo))
    if match["ambito"] == "A":
        return "alteracao_publica" if alteracao else "convencao_publica"
    return "alteracao_privada" if alteracao else "convencao_privada"


def perfil_documental(doc_id, metadata=None, titulo=""):
    """Tipologia/operação/âmbito explícitos, com fallback do nome canónico.

    `titulo`: as primeiras linhas do documento, usadas só com nomes crl2026 e sem
    metadados, onde o nome não distingue a operação.
    """
    if not metadata:
        perfil = _perfil_crl2026(str(doc_id), titulo)
        if perfil:
            return perfil
    record = metadata or {}
    kind = str(record.get('tipo_documental') or record.get('tipo') or '').upper()
    family = record.get('familia', '')
    identity = '_' + kind + '_' if metadata and (kind or family) else doc_id.upper() + '_'
    operation = record.get('operacao_documental', '')
    if "_CES-VIG_" in identity or family == 'cessacao' or operation == 'cessacao_vigencia':
        return "cessacao_vigencia"
    if re.search(r"_(?:ACEP|ACCE|ACCG)-DELI_", identity) or operation == 'deliberacao_comissao_paritaria':
        return "deliberacao_comissao_paritaria"
    if "-RECT_" in identity or kind == 'RECT' or operation == 'retificacao':
        return "retificacao"
    if family == 'extensao' or re.search(r'_(?:PE|PCT|PRT)_', identity):
        return 'portaria'
    if family == 'adesao' or re.search(r'_(?:AA|ADESAO)_', identity):
        return 'adesao'
    if family == 'acordao' or '_JUR_' in identity:
        return 'acordao'
    if family == 'aviso' or re.search(r'_(?:AVISO|AV)_', identity):
        return 'aviso'
    scope = record.get('ambito_documental') or record.get('nomeacao', {}).get('ambito')
    public = scope == 'APU' if scope else bool(re.search(r'_APU_|_(?:ACEP|ACCE|ACCG)(?:-|_)', identity))
    alteration = operation == 'alteracao' or '-ALT_' in identity
    if public:
        return 'alteracao_publica' if alteration else 'convencao_publica'
    if family == 'convencao' or re.search(r'_(?:CCT|ACT|ACTV|AE|DA)(?:-|_)', identity):
        return 'alteracao_privada' if alteration else 'convencao_privada'
    return "desconhecido"


def carregar(caminho=RECURSO):
    path = Path(caminho)
    return _carregar(str(path.resolve()), path.stat().st_mtime_ns)


@lru_cache(maxsize=16)
def _carregar(caminho, modificacao):
    data = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not data.get("versao") or not isinstance(data.get("regras"), list):
        raise ValueError("Vocabulário de tipologias inválido.")
    try:
        for regra in data["regras"]:
            for field in ("tipo_regex", "titulo_regex", "contexto_regex", "titulo_alternativo_regex"):
                if field in regra:
                    re.compile(regra[field])
    except (TypeError, re.error) as error:
        raise ValueError("Padrão inválido no vocabulário de tipologias.") from error
    return data


def classificar(entrada, regras=None):
    regras = regras or carregar()
    tipo = normalizar(entrada.get("tipo", "")).upper()
    titulo = normalizar(entrada.get("titulo", "")).lower()
    contexto = " ".join(normalizar(entrada.get(k, "")).lower()
                        for k in ("titulo", "outorgantes", "em_vigor", "altera"))
    result = {"familia_origem": entrada.get("familia_origem", entrada.get("familia")),
              "familia": entrada.get("familia_origem", entrada.get("familia")),
              "tipo_documental": tipo, "ambito_documental": "", "regra_tipologia": "tipo_publicado",
              "tipologia_versao": regras["versao"], "tipo_acordo_base": "",
              "referencia_acordo_base": "", "operacao_documental": "",
              "texto_consolidado": "texto consolidado" in titulo}
    if tipo.startswith(("ACEP", "ACCE", "ACCG")):
        result.update(familia="convencao", ambito_documental="APU", tipo_acordo_base=tipo.split("-")[0])
        if "-ALT" in tipo:
            result["operacao_documental"] = "alteracao"
        elif "-DELI" in tipo:
            result["operacao_documental"] = "deliberacao_comissao_paritaria"
    elif (tipo.startswith("ACT") and RE_ACCG_CONTEXTO.search(titulo)
          and not RE_ACEP_TITULO.search(titulo)):
        result.update(ambito_documental="APU", tipo_acordo_base="ACCG",
                      regra_tipologia="titulo_carreiras_gerais")
    elif tipo.startswith("ACT") and RE_ACEP_TITULO.search(titulo):
        result.update(ambito_documental="APU", tipo_acordo_base="ACEP",
                      regra_tipologia="titulo_empregador_publico")
    elif tipo.startswith("ACT") and re.search(r"carreira(?:s)? especia(?:l|is)", titulo):
        result.update(ambito_documental="APU", tipo_acordo_base="ACCE",
                      regra_tipologia="titulo_carreira_especial")
    for regra in regras["regras"]:
        if regra.get("titulo_alternativo_regex") and re.search(regra["titulo_alternativo_regex"], titulo):
            matched = True
        else:
            matched = bool(re.fullmatch(regra["tipo_regex"], tipo))
            matched &= not regra.get("titulo_regex") or bool(re.search(regra["titulo_regex"], titulo))
            matched &= not regra.get("contexto_regex") or bool(re.search(regra["contexto_regex"], contexto))
        if matched:
            if regra["id"].startswith("aviso_") and not re.search(r"acordo\s+colec?tivo", titulo):
                continue
            result.update({k: v for k, v in regra.items() if k in CAMPOS})
            result["regra_tipologia"] = regra["id"]
            break
    if (result["regra_tipologia"].startswith("aviso_acep_") and RE_ACCG_CONTEXTO.search(contexto)
            and not RE_ACEP_TITULO.search(titulo)):
        # Uma pasta com regras anteriores a 2026-12-09 não tem as do ACCG e
        # classificaria o aviso como ACEP (o título refere «empregadores públicos»).
        result["tipo_documental"] = result["tipo_documental"].replace("ACEP", "ACCG", 1)
        result["tipo_acordo_base"] = "ACCG"
        result["regra_tipologia"] += "+carreiras_gerais"
    if result["tipo_acordo_base"]:
        for campo in ("titulo", "altera", "em_vigor"):
            match = RE_ACORDO.search(normalizar(entrada.get(campo, "")))
            if match:
                result["referencia_acordo_base"] = f"{int(match[1])}/{match[2]}"
                break
    if result["referencia_acordo_base"]:
        result["processo_irct"] = f"APU:{result['tipo_acordo_base']}:{result['referencia_acordo_base']}"
    elif entrada.get("cod_irct"):
        result["processo_irct"] = "DGERT:" + str(entrada["cod_irct"])
    else:
        result["processo_irct"] = ""
    return result


def enriquecer(entradas, regras=None):
    """Mantém referências externas quando a publicação de base não está no lote."""
    entradas = list(entradas)
    for entrada in entradas:
        entrada.update(classificar(entrada, regras))
        entrada["relacoes_documentais"] = []
    for entrada in entradas:
        if entrada["familia"] != "cessacao" and not (entrada.get("referencia_acordo_base")
                                                     and entrada.get("operacao_documental")):
            continue
        relacoes = []
        for ref in re.split(r"[;\n]", entrada.get("altera") or ""):
            if not ref.strip():
                continue
            match = RE_BTE.fullmatch(normalizar(ref).upper())
            targets = []
            if match:
                identificador = f"{int(match[3])}/{match[4]}"
                targets = [e for e in entradas if e is not entrada and e.get("id_dgert") == identificador
                           and normalizar(e.get("tipo", "")).upper() == match[1]]
            else:
                identificador = ""
                aviso = RE_AVISO.match(normalizar(ref.strip()))
                acordo = RE_ACORDO.search(normalizar(ref))
                if aviso:
                    for e in entradas:
                        publicado = RE_AVISO.match(normalizar(e.get("titulo", "")))
                        if e is not entrada and publicado and publicado.groups() == aviso.groups():
                            targets.append(e)
                elif acordo:
                    referencia = f"{int(acordo[1])}/{acordo[2]}"
                    targets = [e for e in entradas if e is not entrada
                               and e.get("referencia_acordo_base") == referencia
                               and e.get("tipo_acordo_base") == entrada.get("tipo_acordo_base")
                               and not e.get("operacao_documental")]
            relation = {"relacao": "cessa_vigencia_de" if entrada["familia"] == "cessacao" else
                        "delibera_sobre" if "DELI" in entrada["tipo_documental"] else "altera",
                        "referencia": ref.strip(), "origem": "DocAlteradosPorEste",
                        "id_publicacao": identificador,
                        "estado": "ligado" if len(targets) == 1 else "ambiguo" if targets else "fora_do_lote"}
            if len(targets) == 1:
                relation["alvo_chave"] = targets[0]["chave"]
            relacoes.append(relation)
        if entrada.get("referencia_acordo_base"):
            targets = [e for e in entradas if e is not entrada and e.get("processo_irct") == entrada["processo_irct"]
                       and e.get("operacao_documental") not in {"alteracao", "deliberacao_comissao_paritaria"}]
            relation = {"relacao": "acordo_base", "referencia": entrada["referencia_acordo_base"],
                        "processo_irct": entrada["processo_irct"], "origem": "metadados_indice",
                        "estado": "ligado" if len(targets) == 1 else "ambiguo" if targets else "fora_do_lote"}
            if len(targets) == 1:
                relation["alvo_chave"] = targets[0]["chave"]
            relacoes.append(relation)
        entrada["relacoes_documentais"] = relacoes

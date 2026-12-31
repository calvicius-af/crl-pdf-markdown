"""Comparar as convenções do ano com a versão completa anterior da mesma convenção.

Comparam-se as revisões globais e as alterações «/ texto consolidado»; as alterações
«e texto consolidado» ficam de fora (`criterio`).

Percurso (ADR-0028 e ADR-0038):

1. `preparar` cria em `3_analise/comparacoes` uma pasta por convenção a comparar, com o nome
   `crl2026` e o PDF atual, e associa as pastas que a equipa já tinha, sem lhes tocar;
2. `converter` passa pela extração da aplicação as versões que ainda não passaram;
3. `comparar_pasta` e `comparar_tudo` escrevem a tabela, o documento de leitura, o
   relatório técnico e o resultado integral;
4. a marcação no MAXQDA está em `marcacao.py`.

A janela e a linha de comandos usam estas mesmas funções.
"""

import csv
import json
import re
import shutil
import tempfile
import unicodedata
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from io import StringIO
from pathlib import Path

from . import comparacao_saidas, diacronia, paginas, unidades
from .caminhos import display, longpath, replace_file
from .extracoes import AREA, Extracoes, ler_docling
from .nomeacao import ESTADOS_COM_NOME
from .pipeline import atomic_write
from .recolha import Registo, sha256_ficheiro

PASTA = "3_analise/comparacoes"
PENDENTES = "pendentes.csv"
POR_DECIDIR = "pastas_por_decidir.csv"
MARCACAO = "_marcacao"
# Nomes curtos e fixos dentro de cada pasta (ADR-0026).
TABELA, LEITURA, TECNICO, RESULTADO = "clausulas.xlsx", "leitura.docx", "tecnico.xlsx", "resultado.json"
SAIDAS = (TABELA, LEITURA, TECNICO, RESULTADO)
ESCOLHA = "escolha.json"
SUFIXO_EXCEL = "_comparacao.xlsx"          # até à 0.4.0rc11; conserva-se o que existir
NOMEADOS = ESTADOS_COM_NOME
CAMPOS_PENDENTES = (
    "pasta", "criterio", "anotar", "estado", "versao_anterior_indice", "aviso_indice", "ficheiros_anteriores", "markdown_anterior",
    "pasta_equipa",
    "textos_integrais", "comparacao", "num_bte", "ano", "id_dgert", "tipo", "cod_irct", "titulo", "observacoes",
)
_RE_REFERENCIA = re.compile(r"([A-Z]+(?:-[A-Z]+)*)\s*\.\s*(\d{4})(\d{2})(\d{2})\s*\.\s*(\d+/\d{4})")
ESTADOS = {
    "por_nomear": "Convenção ainda sem nome atribuído; corra primeiro a nomeação",
    "a_criar": "Pasta a criar com o PDF atual",
    "sem_pdf_actual": "PDF atual não encontrado ou com conteúdo diferente do registo",
    "sem_anterior": "Falta descarregar a versão anterior para a pasta",
    "anterior_igual_ao_actual": "O ficheiro posto como anterior é o próprio documento atual",
    "varias_anteriores": "Mais de um PDF anterior na pasta; falta escolher qual comparar",
    "por_extrair": "Falta converter pelo menos uma das versões",
    "pronta": "Pronta para comparar",
    "comparada": "Comparação feita",
    "desatualizada": "Uma das versões ou as regras de comparação mudaram; refazer",
    "falhou": "A comparação falhou",
}


def _sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto or "")
                   if unicodedata.category(c) != "Mn").lower()


REVISAO_GLOBAL, BARRA_CONSOLIDADO, E_CONSOLIDADO = "Revisão global", "/ texto consolidado", "e texto consolidado"
# A prática da coordenação do CRL (ADR-0038). `None`: não é objeto de comparação.
ANOTAR = {REVISAO_GLOBAL: "o que mudou e o sentido da mudança", BARRA_CONSOLIDADO: "o que mudou", E_CONSOLIDADO: None}


def criterio(entrada: dict) -> str:
    """A expressão do título que decide se a convenção é comparada; vazio se não tiver nenhuma."""
    titulo = re.sub(r"\s+", " ", _sem_acentos(entrada.get("titulo", "")))
    if "revisao global" in titulo:
        return REVISAO_GLOBAL
    if re.search(r"/ ?texto consolidado", titulo):
        return BARRA_CONSOLIDADO
    return E_CONSOLIDADO if re.search(r"\be texto consolidado", titulo) else ""


def referencias(altera: str) -> list[dict]:
    """`ACT-ALT.20250408.145/2025` → tipo, data e número do documento alterado."""
    refs = []
    for m in _RE_REFERENCIA.finditer(altera or ""):
        tipo, ano, mes, dia, numero = m.groups()
        refs.append({"referencia": m.group(0).replace(" ", ""), "tipo": tipo,
                     "data": f"{dia}/{mes}/{ano}", "documento": numero,
                     "parcial": tipo.endswith("-ALT") or "-ALT-" in tipo})
    return refs


def descrever_referencias(altera: str) -> tuple[str, str]:
    refs = referencias(altera)
    if not refs:
        return (altera or "", "Índice sem referência ao documento alterado; procurar à mão" if not altera
                else "Referência do índice não reconhecida; conferir à mão")
    texto = "; ".join(f"{r['tipo']} {r['documento']}, publicado a {r['data']} ({r['referencia']})"
                      for r in refs)
    aviso = ("Alteração: se não trouxer o texto consolidado, procurar o último texto completo anterior "
             "(revisão global, texto consolidado ou convenção inicial)"
             if all(r["parcial"] for r in refs) else "")
    return texto, aviso


@lru_cache(maxsize=4096)
def _sha_lido(caminho: str, tamanho: int, modificado: int) -> str:
    return sha256_ficheiro(Path(caminho))


def _sha(caminho: Path) -> str:
    """SHA-256 de um PDF; só volta a ler o ficheiro se ele tiver mudado."""
    caminho = longpath(caminho)
    dados = caminho.stat()
    return _sha_lido(str(caminho), dados.st_size, dados.st_mtime_ns)


def _pdfs(pasta: Path) -> list[Path]:
    return sorted(p for p in pasta.glob("*") if p.is_file() and p.suffix.lower() == ".pdf"
                  and not p.name.startswith("."))


def ler_escolha(pasta: Path) -> dict:
    """O que a equipa decidiu nesta pasta: a versão anterior a usar e se os textos são integrais."""
    caminho = Path(pasta) / ESCOLHA
    if not caminho.is_file():
        return {}
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    if not isinstance(dados, dict) or dados.get("schema") != 1:
        raise ValueError(f"{caminho.name} não é reconhecido na pasta {Path(pasta).name}. Conserve-o e peça apoio.")
    return dados


def escolher(pasta: Path, anterior: str | Path | None = None, *, integrais: bool | None = None) -> dict:
    """Regista a versão anterior escolhida e a confirmação de que os dois textos são integrais.
    Um PDF de outra pasta é copiado para esta, com verificação e sem substituir nenhum.

    A confirmação vale para aqueles dois ficheiros: se um deles mudar, volta a ser pedida."""
    from .naming import _copy_verified

    pasta = longpath(pasta)
    atual = _atual(pasta)
    if not atual.is_file():
        raise ValueError(f"{pasta.name}: falta o PDF atual.")
    ficheiro = Path(anterior) if anterior else _resolver_anterior(pasta)[0]
    if ficheiro is None:
        raise ValueError(f"{pasta.name}: escolha primeiro a versão anterior.")
    if not ficheiro.is_absolute() and not ficheiro.is_file():
        ficheiro = pasta / ficheiro
    if not ficheiro.is_file():
        raise ValueError(f"{pasta.name}: não existe {ficheiro.name}.")
    if longpath(ficheiro).resolve().parent != pasta.resolve():
        origem, ficheiro = ficheiro, pasta / ficheiro.name
        if _sha(origem) == _sha(atual):
            raise ValueError(f"{origem.name} é o próprio documento atual; falta a versão anterior.")
        _copy_verified(origem, ficheiro, _sha(origem))
    novo = {"schema": 1, "anterior": ficheiro.name, "sha256_anterior": _sha(ficheiro),
            "sha256_atual": _sha(atual)}
    if novo["sha256_anterior"] == novo["sha256_atual"]:
        raise ValueError(f"{ficheiro.name} é o próprio documento atual; falta a versão anterior.")
    antes = ler_escolha(pasta)
    mesma = all(antes.get(k) == novo[k] for k in ("sha256_anterior", "sha256_atual"))
    novo["textos_integrais"] = bool(integrais if integrais is not None else mesma and antes.get("textos_integrais"))
    novo["data"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    atomic_write(pasta / ESCOLHA, json.dumps(novo, ensure_ascii=False, indent=2) + "\n")
    return novo


def _atual(pasta: Path) -> Path:
    return Path(pasta) / (Path(pasta).name + ".pdf")


def anteriores(pasta: Path) -> list[Path]:
    """PDF que podem ser a versão anterior: todos menos o atual e as cópias dele."""
    atual = _atual(pasta)
    digest = _sha(atual) if atual.is_file() else None
    vistos, lista = set(), []
    for p in _pdfs(Path(pasta)):
        if p.name == atual.name:
            continue
        proprio = _sha(p)
        if proprio != digest and proprio not in vistos:
            vistos.add(proprio)
            lista.append(p)
    return lista


def _resolver_anterior(pasta: Path) -> tuple[Path | None, str]:
    """`(ficheiro, "")`, ou `(None, estado)` quando falta ou é preciso escolher."""
    pasta = Path(pasta)
    escolha = ler_escolha(pasta)
    if escolha:
        ficheiro = pasta / escolha["anterior"]
        if ficheiro.is_file() and _sha(ficheiro) == escolha["sha256_anterior"]:
            return ficheiro, ""
    candidatos = anteriores(pasta)
    if len(candidatos) == 1:
        return candidatos[0], ""
    if candidatos:
        return None, "varias_anteriores"
    return None, "anterior_igual_ao_actual" if len(_pdfs(pasta)) > 1 else "sem_anterior"


def _integrais(pasta: Path, sha_anterior: str, sha_atual: str) -> bool:
    escolha = ler_escolha(pasta)
    return bool(escolha.get("textos_integrais") and escolha["sha256_anterior"] == sha_anterior
                and escolha["sha256_atual"] == sha_atual)


def ler_resultado(pasta: Path) -> dict | None:
    caminho = Path(pasta) / RESULTADO
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else None


def estado_pasta(pasta: Path, extracoes: Extracoes, sha: str = "") -> str:
    """O passo em que está a comparação desta pasta (as chaves de `ESTADOS`)."""
    pasta = Path(pasta)
    atual = _atual(pasta)
    if not atual.is_file() or (sha and _sha(atual) != sha):
        return "sem_pdf_actual"
    anterior, estado = _resolver_anterior(pasta)
    registo = ler_resultado(pasta)
    if anterior is None:
        return estado
    versoes = {"anterior": extracoes.obter(_sha(anterior)), "novo": extracoes.obter(_sha(atual))}
    if registo:
        documentos = registo["resultado"]["documentos"]
        shas = {"anterior": _sha(anterior), "novo": _sha(atual)}
        mudou = any(documentos[k]["sha256"] != shas[k]
                    or (versoes[k] and documentos[k]["markdown_sha256"] != versoes[k]["markdown_sha256"])
                    for k in versoes)
        mudou = mudou or registo["resultado"]["textos_integrais"] != _integrais(pasta, shas["anterior"], shas["novo"])
        mudou = mudou or registo["resultado"]["motor"] != diacronia.MOTOR
        return "desatualizada" if mudou else "comparada"
    return "pronta" if all(versoes.values()) else "por_extrair"


# Pastas -----------------------------------------------------------------------

_RE_EQUIPA = re.compile(r"^0*(\d{1,3})_BTE_0*(\d{1,2})_(\d{4})(?:_(.*))?$", re.IGNORECASE)


class Preparacao(list):
    """As linhas do `pendentes.csv` e, à parte, as pastas da equipa que ninguém associou."""

    def __init__(self, linhas=(), por_decidir=(), avisos=()):
        super().__init__(linhas)
        self.fora = 0           # alterações «e texto consolidado», que não se comparam
        self.por_decidir, self.avisos = list(por_decidir), list(avisos)


def _palavras(texto: str) -> set[str]:
    return {p for p in re.split(r"[^a-z0-9]+", _sem_acentos(texto)) if len(p) >= 3 and not p.isdigit()}


def _nome(entrada: dict) -> str:
    nomeacao = entrada.get("nomeacao") or {}
    return nomeacao.get("nome") or nomeacao.get("doc_id") or ""


def _comparavel(entrada: dict) -> bool:
    return (entrada.get("familia") or "convencao") == "convencao" and bool(ANOTAR.get(criterio(entrada)))


def _fora_do_criterio(entradas: dict[str, dict]) -> set[str]:
    """Nomes que o catálogo conhece e que não são, ou deixaram de ser, para comparar."""
    return {_nome(e) for e in entradas.values() if not _comparavel(e)} - {""}


def _importar(copias: list[tuple[Path, str]], pasta: Path) -> None:
    """Copia todos os PDF da pasta da equipa ou nenhum: uma cópia a meio passaria por completa."""
    from .naming import _copy_verified

    feitas = []
    try:
        for pdf, digest in copias:
            destino = pasta / pdf.name
            novo = not destino.exists()
            _copy_verified(pdf, destino, digest)
            if novo:
                feitas.append(destino)
    except (ValueError, OSError):
        for destino in feitas:
            destino.unlink(missing_ok=True)
        raise


def _associar(base: Path, por_documento: dict[tuple, list[dict]], nomes: set[str], fora: set[str]):
    """Liga as pastas `NNN_BTE_NN_AAAA_INTERVENIENTES` às convenções, só quando não há dúvida.

    Devolve `({nome crl2026: (pasta, [PDF a copiar])}, [por decidir])`."""
    associadas, por_decidir = {}, []
    for pasta in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
        if pasta.name in nomes or pasta.name == MARCACAO or pasta.name.startswith("."):
            continue

        def decidir(motivo):
            try:
                ficheiros = ", ".join(p.name for p in _pdfs(pasta))
            except OSError:
                ficheiros = ""
            por_decidir.append({"pasta_equipa": pasta.name, "motivo": motivo, "ficheiros": ficheiros})
        if pasta.name in fora:
            decidir("Segundo o título no catálogo, já não cumpre o critério de comparação; fica como está")
            continue
        m = _RE_EQUIPA.match(pasta.name)
        if not m:
            decidir("O nome não indica o número do documento, o BTE e o ano")
            continue
        candidatas = por_documento.get((int(m[1]), int(m[2]), int(m[3])), [])
        if len(candidatas) != 1:
            decidir("Nenhuma convenção a comparar tem este número, BTE e ano" if not candidatas
                    else "Mais de uma convenção com este número, BTE e ano")
            continue
        linha = candidatas[0]
        if not _palavras(m[4] or "") & _palavras(f"{linha['pasta']} {linha['titulo']}"):
            decidir(f"Os intervenientes não coincidem com {linha['pasta']}")
            continue
        if linha["pasta"] in associadas:
            decidir(f"{linha['pasta']} já está associada à pasta {associadas[linha['pasta']][0].name}")
            continue
        copiar, atual, duvidosos = [], linha["_sha"], []
        try:
            lidos = [(pdf, _sha(pdf)) for pdf in _pdfs(pasta)]
        except OSError as erro:
            decidir(f"Não foi possível ler todos os PDF; nada foi copiado: {erro}")
            continue
        for pdf, digest in lidos:
            if digest == atual or digest in {d for _, d in copiar}:
                continue
            anos = {int(a) for a in re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", pdf.stem)}
            if anos and max(anos) >= int(m[3]):
                duvidosos.append(pdf.name)
            else:
                copiar.append((pdf, digest))
        if duvidosos:
            decidir(f"{', '.join(duvidosos)}: tem o ano da versão atual, mas não é o PDF registado de {linha['pasta']}")
            continue
        associadas[linha["pasta"]] = (pasta, copiar)
    return associadas, por_decidir


def _csv(linhas: list[dict], campos=CAMPOS_PENDENTES) -> str:
    texto = StringIO(newline="")
    escritor = csv.DictWriter(texto, fieldnames=campos, delimiter=";", lineterminator="\n", extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(linhas)
    return texto.getvalue()


def _identidade(linha: dict) -> tuple:
    """A convenção de uma linha, mesmo antes de ter nome."""
    return tuple(str(linha.get(c) or "") for c in ("ano", "num_bte", "id_dgert"))


def _observacoes(caminho: Path) -> dict[tuple, str]:
    """As notas da equipa. O Excel pode ter gravado o ficheiro na codificação do Windows."""
    if not caminho.is_file():
        return {}
    dados = caminho.read_bytes()
    try:
        texto = dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = dados.decode("cp1252", errors="replace")
    return {_identidade(r): r.get("observacoes") or "" for r in csv.DictReader(StringIO(texto), delimiter=";")}


def _preparar_linha(linha: dict, pasta: Path, associada, extracoes: Extracoes, linhas: Preparacao, copiar: bool) -> None:
    """Cria a pasta de uma convenção, se for pedido, e diz em que passo está."""
    from .naming import _copy_verified

    origem, sha = linha.pop("_origem"), linha.pop("_sha")
    destino = _atual(pasta)
    equipa, a_copiar = associada
    linha["pasta_equipa"] = equipa.name if equipa else ""
    presentes = {_sha(p) for p in _pdfs(pasta)} if pasta.is_dir() else set()
    a_copiar = [(pdf, digest) for pdf, digest in a_copiar if digest not in presentes]
    if not destino.exists():
        if not origem.is_file() or (sha and _sha(origem) != sha):
            linha["estado"] = "sem_pdf_actual"
            return
        if not copiar:
            linha.update(estado="a_criar", ficheiros_anteriores=", ".join(p.name for p, _ in a_copiar))
            return
        _copy_verified(origem, destino, sha or _sha(origem))
    if copiar and a_copiar:
        try:
            _importar(a_copiar, pasta)
        except (ValueError, OSError) as erro:
            linhas.por_decidir.append({"pasta_equipa": equipa.name, "ficheiros": ", ".join(p.name for p, _ in a_copiar),
                                       "motivo": f"Nada foi copiado para {pasta.name}: {erro}"})
    linha["estado"] = estado_pasta(pasta, extracoes, sha)
    anterior, _ = _resolver_anterior(pasta)
    # A confirmação vale só para os dois ficheiros que lá estavam.
    confirmados = anterior is not None and destino.is_file() and _integrais(pasta, _sha(anterior), _sha(destino))
    linha["textos_integrais"] = "sim" if confirmados else "por confirmar"
    linha["ficheiros_anteriores"] = ", ".join(p.name for p in anteriores(pasta))
    versao = extracoes.obter(_sha(anterior)) if anterior is not None else None
    linha["markdown_anterior"] = versao["documento"] if versao else ""
    linha["comparacao"] = TABELA if any((pasta / n).is_file() for n in SAIDAS) else ""


def preparar(root: Path, registo: Path | None = None, *, aplicar=False, copiar=True, textos=()) -> Preparacao:
    """Planeia (ou, com `aplicar`, cria) as pastas e o `pendentes.csv`.

    Nunca apaga, move nem substitui. As pastas da equipa com outros nomes são associadas
    pelo número do documento, BTE e ano, e as versões anteriores que lá estejam são
    copiadas com verificação; o que não é seguro fica em `pastas_por_decidir.csv`.
    Com `copiar=False` só atualiza os estados. `textos`: outras pastas de conversões.
    """
    root = Path(root)
    registo = Path(registo or root / "0_gestao/catalogo/registo_bte.jsonl")
    entradas = Registo.carregar(registo).entradas
    if not entradas:
        raise ValueError("Registo vazio ou inexistente. Faça primeiro a recolha a partir dos índices.")
    base = longpath(root / PASTA)
    observacoes = _observacoes(base / PENDENTES)
    linhas = Preparacao()
    por_documento: dict[tuple, list[dict]] = {}
    for entrada in sorted(entradas.values(), key=lambda e: (e.get("ano", 0), e.get("num_bte") or 0,
                                                             e.get("id_dgert", ""))):
        expressao = criterio(entrada)
        if (entrada.get("familia") or "convencao") != "convencao":
            continue
        if not expressao:
            if "texto consolidado" in _sem_acentos(entrada.get("titulo", "")):
                linhas.avisos.append(f"{entrada.get('id_dgert')}: o título fala em texto consolidado sem «/» nem «e»; "
                                     "decidir se é para comparar.")
            continue
        if ANOTAR[expressao] is None:
            linhas.fora += 1
            continue
        nomeacao = entrada.get("nomeacao") or {}
        nome = _nome(entrada)
        referencia, aviso = descrever_referencias(entrada.get("altera", ""))
        linha = {"pasta": nome, "criterio": expressao, "anotar": ANOTAR[expressao], "versao_anterior_indice": referencia,
                 "aviso_indice": aviso, "estado": "",
                 **{c: entrada.get(c, "") for c in ("num_bte", "ano", "id_dgert", "tipo", "cod_irct", "titulo")}}
        linha["observacoes"] = observacoes.get(_identidade(linha), "")
        linhas.append(linha)
        if nomeacao.get("estado") not in NOMEADOS or not nome or not nomeacao.get("caminho"):
            linha.update(estado="por_nomear", pasta="")
            continue
        linha.update(_origem=longpath(nomeacao["caminho"]), _sha=nomeacao.get("sha256", ""))
        numero = re.match(r"\s*(\d+)", str(entrada.get("id_dgert") or ""))
        if numero and entrada.get("num_bte") and entrada.get("ano"):
            por_documento.setdefault((int(numero[1]), int(entrada["num_bte"]), int(entrada["ano"])), []).append(linha)
    associadas, linhas.por_decidir = _associar(base, por_documento, {li["pasta"] for li in linhas if li["pasta"]},
                                                _fora_do_criterio(entradas))
    extracoes = Extracoes(root, textos)
    for linha in linhas:
        if linha["estado"]:
            continue
        nome = linha["pasta"]
        try:
            _preparar_linha(linha, base / nome, associadas.get(nome, (None, [])), extracoes, linhas, aplicar and copiar)
        except (ValueError, KeyError, OSError) as erro:
            # A falha de uma convenção não interrompe as outras.
            linha["estado"] = "falhou"
            linhas.avisos.append(f"{nome}: {erro}")
    linhas.avisos += extracoes.avisos
    if aplicar:
        base.mkdir(parents=True, exist_ok=True)
        atomic_write(base / PENDENTES, _csv(linhas))
        if linhas.por_decidir or (base / POR_DECIDIR).is_file():
            atomic_write(base / POR_DECIDIR, _csv(linhas.por_decidir, ("pasta_equipa", "motivo", "ficheiros")))
    return linhas


def texto_resumo(linhas: list[dict], *, aplicar: bool) -> str:
    contagem: dict[str, int] = {}
    for linha in linhas:
        contagem[linha["estado"]] = contagem.get(linha["estado"], 0) + 1
    globais = sum(linha["criterio"] == REVISAO_GLOBAL for linha in linhas)
    partes = [f"{len(linhas)} convenções a comparar: {globais} revisões globais e "
              f"{len(linhas) - globais} «{BARRA_CONSOLIDADO}»."]
    if getattr(linhas, "fora", 0):
        partes.append(f"Fora da comparação: {linhas.fora} «{E_CONSOLIDADO}».")
    partes += [f"  {contagem[estado]:>3}  {descricao}" for estado, descricao in ESTADOS.items() if estado in contagem]
    associadas = [linha for linha in linhas if linha.get("pasta_equipa")]
    if associadas:
        partes.append(f"Pastas da equipa associadas: {len(associadas)}. Ficam como estão; só se copia a versão anterior.")
    por_decidir = getattr(linhas, "por_decidir", [])
    if por_decidir:
        partes.append(f"Pastas da equipa por decidir: {len(por_decidir)}.")
        partes += [f"  {x['pasta_equipa']}: {x['motivo']}" for x in por_decidir]
    partes += [f"Aviso: {aviso}" for aviso in getattr(linhas, "avisos", [])]
    if not aplicar:
        partes.append("Simulação: nada foi escrito. Repita com --aplicar para criar as pastas.")
    return "\n".join(partes)


def pastas_de_comparacao(root: Path) -> list[Path]:
    """As pastas da aplicação que são para comparar.

    As da equipa, com outros nomes, só servem de origem. As que o catálogo dá como fora do
    critério (por exemplo, por retificação do título) só se comparam quando pedidas pelo nome."""
    base = longpath(Path(root) / PASTA)
    if not base.is_dir():
        return []
    fora = _fora_do_criterio(Registo.carregar(Path(root) / "0_gestao/catalogo/registo_bte.jsonl").entradas)
    return sorted(p for p in base.iterdir() if p.is_dir() and p.name not in fora and not _RE_EQUIPA.match(p.name)
                  and _atual(p).is_file())


def alvos(root: Path, pastas) -> list[Path]:
    """As pastas pedidas (nome ou caminho), ou todas, prontas para caminhos longos."""
    if not pastas:
        todas = pastas_de_comparacao(root)
        if not todas:
            raise ValueError("Não há pastas de comparação. Prepare primeiro as pastas (prepare-comparisons --aplicar).")
        return todas
    escolhidas = []
    for pasta in [pastas] if isinstance(pastas, (str, Path)) else pastas:
        alvo = Path(pasta)
        alvo = longpath(alvo if alvo.is_absolute() else Path(root) / PASTA / pasta)
        if not alvo.is_dir():
            raise ValueError(f"Não existe a pasta de comparação {alvo.name}.")
        escolhidas.append(alvo)
    return escolhidas


# Extração das versões que faltam ------------------------------------------------

def nome_anterior(pasta: str, pdf: Path, altera: str = "") -> str | None:
    """O nome próprio da versão anterior, pela regra das convenções do ano (ADR-0040).

    O ano e o BTE vêm do cabeçalho do PDF ou, sem ele, de um nome como `BRISA_41_2024.pdf`.
    O número do documento só se escreve se o índice indicar um documento da mesma data; se
    não, fica `000`. O setor, o código IRCT, que não muda entre revisões, e os intervenientes
    são os da convenção atual, e ligam as duas versões."""
    partes = pasta.split("_", 6)
    if len(partes) != 7:
        return None
    lido = paginas.identificar(pdf)
    if lido:
        ano, bte, data = lido
        numeros = {r["documento"] for r in referencias(altera) if r["data"] == data}
        numero = int(numeros.pop().split("/")[0]) if len(numeros) == 1 else 0
    else:
        m = re.search(r"_0*(\d{1,2})_((?:19|20)\d{2})(?!\d)", pdf.stem)
        if not m:
            return None
        ano, bte, numero = int(m[2]), int(m[1]), 0
    return f"{ano}_{bte:02d}_{partes[2]}_{partes[3]}_{numero:03d}_{partes[5]}_{partes[6]}"


def pares(root: Path) -> dict[str, list[str]]:
    """SHA-256 de cada versão anterior → convenções atuais com que se compara."""
    ligacoes: dict[str, list[str]] = {}
    for pasta in pastas_de_comparacao(root):
        try:
            anterior, _ = _resolver_anterior(pasta)
            if anterior is not None:
                ligacoes.setdefault(_sha(anterior), []).append(pasta.name)
        except (ValueError, OSError):
            continue
    return ligacoes


def por_converter(root: Path, pastas=None, extracoes: Extracoes | None = None, avisar=None) -> list[tuple[Path, Path]]:
    """`(PDF, nome do Markdown)` das versões sem extração, das pastas que já têm as duas."""
    extracoes = extracoes or Extracoes(root)
    entradas: dict[str, tuple[Path, Path]] = {}
    altera = {_nome(e): e.get("altera", "") for e in
              Registo.carregar(Path(root) / "0_gestao/catalogo/registo_bte.jsonl").entradas.values()}
    usados = {p.stem.casefold() for p in longpath(Path(root) / AREA).glob("*.md")}
    for pasta in alvos(root, pastas):
        anterior, _ = _resolver_anterior(pasta)
        if anterior is None:
            continue
        digest = _sha(anterior)
        for pdf, sha in ((anterior, digest), (_atual(pasta), _sha(_atual(pasta)))):
            if extracoes.obter(sha) is not None or sha in entradas:
                continue
            nome = pasta.name if pdf != anterior else nome_anterior(pasta.name, pdf, altera.get(pasta.name, ""))
            if nome is None:
                if avisar:
                    avisar(f"{pasta.name}: não foi possível ler em {pdf.name} o número e o ano do BTE. "
                           "Acrescente-os ao nome do ficheiro, por exemplo BRISA_41_2024.pdf, e converta de novo.")
                continue
            if nome.casefold() in usados:
                nome = f"{nome}-{sha[:4]}"       # outro PDF da mesma publicação
            usados.add(nome.casefold())
            entradas[sha] = (Path(display(pdf)), Path(nome + ".md"))
    return list(entradas.values())


def converter(root: Path, options, *, pastas=None, textos=(), progresso=print, converter=None) -> list[dict]:
    """Converte só o que falta, para uma área separada das convenções do ano."""
    from .pipeline import run

    avisos = []
    entradas = por_converter(root, pastas, Extracoes(root, textos), avisar=avisos.append)
    for aviso in avisos:
        progresso(aviso)
    if not entradas:
        if not avisos:
            progresso("Todas as versões com par já estão convertidas.")
        return []
    return run(Path(root) / PASTA, Path(root) / AREA, options, progress=progresso, converter=converter,
               entries_override=entradas, relative_sources=[nome.with_suffix(".pdf") for _, nome in entradas])


# Comparação -------------------------------------------------------------------

def _leitura_simples(pdf: Path, sha: str) -> dict:
    from .legacy.extractor import extrair_pdf
    estrutura, texto = extrair_pdf(pdf, doc_id=pdf.stem, subtipo="revisao_parcial_com_consolidado")
    return {"nos": estrutura["nos"], "texto": texto, "sha256": sha, "extracao": "leitura simples (pdfplumber)",
            "markdown_sha256": None, "conferencia": "sem conferência possível", "aprovada": False, "bloqueada": False,
            "regras": None, "fonte": "leitura direta do PDF"}


def _documento(pdf: Path, versao: dict, qual: str, avisos: list[str]) -> dict:
    doc = unidades.documento({**versao, "nome": pdf.name})
    unidades.assinalar_fundidas(doc, ler_docling(versao))
    try:
        folhas = paginas.ler(pdf)
    except Exception as erro:           # a página é um apoio à leitura, não o resultado
        avisos.append(f"Páginas da versão {qual} não lidas ({erro}).")
        return doc
    sem = paginas.localizar(doc, folhas)
    if sem:
        avisos.append(f"Versão {qual}: {sem} partes sem página localizada com segurança; ficam em branco.")
    elif not any(p["bte"] for p in folhas):
        avisos.append(f"Versão {qual}: o PDF não tem o número de página do BTE; ver a página do PDF em {TECNICO}.")
    return doc


def comparar_pasta(pasta: Path, *, substituir=False, extracoes: Extracoes, leitura_simples=False) -> dict:
    """Compara o PDF com o nome da pasta com a versão anterior e escreve os quatro ficheiros."""
    pasta = longpath(pasta)
    atual = _atual(pasta)
    resposta = {"pasta": pasta.name, "estado": "", "avisos": [], "ficheiros": []}
    avisos = resposta["avisos"]
    if not atual.is_file():
        return {**resposta, "estado": "sem_pdf_actual", "avisos": [f"Falta {atual.name}: o PDF atual tem o nome da pasta."]}
    anterior, estado = _resolver_anterior(pasta)
    if anterior is None:
        nomes = ", ".join(p.name for p in _pdfs(pasta) if p.name != atual.name)
        return {**resposta, "estado": estado, "avisos": [ESTADOS[estado] + (f": {nomes}." if nomes else ".")]}
    shas = {"anterior": _sha(anterior), "novo": _sha(atual)}
    if (pasta / RESULTADO).exists() and not substituir:
        # Um resultado feito não se troca sem pedido, mas avisa-se se já não corresponde.
        estado = estado_pasta(pasta, extracoes)
        return {**resposta, "estado": estado, "avisos": [ESTADOS[estado] + ". Para a refazer, use --substituir."]}
    if not substituir and any((pasta / nome).exists() for nome in SAIDAS):
        return {**resposta, "estado": "pronta", "avisos": [
            "Já existe na pasta um ficheiro com o nome dos resultados, sem uma comparação completa. "
            "Guarde-o com outro nome se for da equipa, ou use --substituir."]}
    versoes = {"anterior": extracoes.obter(shas["anterior"]), "novo": extracoes.obter(shas["novo"])}
    pdfs = {"anterior": anterior, "novo": atual}
    em_falta = [pdfs[k].name for k, v in versoes.items() if v is None]
    if em_falta and not leitura_simples:
        return {**resposta, "estado": "por_extrair", "avisos": [
            f"Falta converter: {', '.join(em_falta)}. Use «Converter o que falta» (convert-comparisons)."]}
    for lado, versao in versoes.items():
        if versao is None:
            versoes[lado] = _leitura_simples(pdfs[lado], shas[lado])
            avisos.append(f"{pdfs[lado].name} foi lido pelo método simples, a pedido, sem a extração da aplicação: "
                          "confirme no PDF as diferenças que usar.")
        elif not versao["aprovada"]:
            avisos.append(f"{pdfs[lado].name}: extração {versao['conferencia']}. "
                          "Um erro de leitura pode aparecer como alteração.")
        if versao and versao["bloqueada"]:
            avisos.append(f"{pdfs[lado].name}: a extração tem erros por resolver na conferência.")
    regras = {v["regras"] for v in versoes.values() if v["regras"]}
    if len(regras) > 1:
        avisos.append("As duas versões foram convertidas com regras de extração diferentes; use Reauditar lote "
                      "na mais antiga antes de confiar nas diferenças de forma.")
    if len(versoes["anterior"]["texto"]) < len(versoes["novo"]["texto"]) * 0.25:
        avisos.append("A versão anterior tem menos de um quarto do texto da atual: parece uma alteração parcial, "
                      "não um texto completo.")
    integrais = _integrais(pasta, shas["anterior"], shas["novo"])
    if not integrais:
        avisos.append("Falta confirmar que as duas versões são textos integrais da mesma convenção: "
                      "as cláusulas sem par ficam por validar, e não como novas ou eliminadas.")
    documentos = {k: _documento(pdfs[k], versoes[k], "anterior" if k == "anterior" else "nova", avisos) for k in versoes}
    resultado = diacronia.comparar(documentos["anterior"], documentos["novo"], integrais=integrais)
    if all(r["classes"] == [diacronia.IGUAL] for r in resultado["linhas"]):
        avisos.append("Os dois textos são iguais: confirme que a versão anterior não é o próprio documento atual.")
    from . import __version__
    # O ambiente fica fora do resultado: a impressão digital não muda com a instalação nem com a data.
    registo = {"schema": 1, "sha256_resultado": sha256(diacronia.canonico(resultado)).hexdigest(), "resultado": resultado,
               "ambiente": {"aplicacao": __version__, "data": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                            "conferencia": {k: v["conferencia"] for k, v in versoes.items()},
                            "fonte": {k: v["fonte"] for k, v in versoes.items()}, "avisos": avisos}}
    temporaria = Path(tempfile.mkdtemp(prefix=".cmp-", dir=longpath(pasta)))
    try:
        comparacao_saidas.exportar_tabela(resultado, temporaria / TABELA)
        comparacao_saidas.exportar_leitura(resultado, temporaria / LEITURA)
        comparacao_saidas.exportar_tecnico(registo, temporaria / TECNICO)
        (temporaria / RESULTADO).write_text(json.dumps(registo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        # Sem o resultado, a pasta não conta como comparada: retira-se antes de trocar os
        # outros ficheiros e só volta no fim. Um Word aberto não deixa uma mistura por assinalar.
        (pasta / RESULTADO).unlink(missing_ok=True)
        for nome in SAIDAS:
            replace_file(temporaria / nome, longpath(pasta) / nome)
            resposta["ficheiros"].append(display(pasta / nome))
    finally:
        shutil.rmtree(temporaria, ignore_errors=True)
    resposta.update(estado="comparada", anterior=anterior.name, resumo=comparacao_saidas.contagem(resultado),
                    sha256_resultado=registo["sha256_resultado"])
    return resposta


def comparar_tudo(root: Path, *, pastas=None, substituir=False, leitura_simples=False, textos=(),
                  progresso=print, evento=None) -> list[dict]:
    """Compara as pastas pedidas, ou todas. A falha de uma não interrompe as outras."""
    from .progress import track

    escolhidas = alvos(root, pastas)
    extracoes = Extracoes(root, textos)
    resultados = []
    for alvo in track(escolhidas, evento, stage="comparing", label="A comparar versões", unit="convenções"):
        progresso(f"A comparar {alvo.name}…")
        try:
            resposta = comparar_pasta(alvo, substituir=substituir, extracoes=extracoes,
                                      leitura_simples=leitura_simples)
        except Exception as erro:
            resposta = {"pasta": alvo.name, "estado": "falhou", "avisos": [f"{type(erro).__name__}: {erro}"],
                        "ficheiros": []}
        resultados.append(resposta)
        progresso("  " + frase_resultado(resposta))
    return resultados


def frase_resultado(resposta: dict) -> str:
    if resposta.get("resumo"):
        return "; ".join(f"{n} {estado.lower()}" for estado, n in resposta["resumo"].items() if n) + "."
    return " ".join(resposta["avisos"]) or ESTADOS[resposta["estado"]] + "."

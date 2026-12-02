"""Renomeação única para o esquema crl2026 dos PDFs nomeados num esquema anterior.

README de organização das pastas, secção 10. A simulação não move nada e escreve
`correspondencia_nomes_crl2026_simulacao.csv`. A aplicação escreve primeiro a
tabela de correspondência, depois move cada PDF verificado pelo SHA-256 para a
pasta plana da sua família, renomeia as pastas de comparação e atualiza o
registo, o catálogo e o `metadados_sharepoint.xlsx`.

Repetir a aplicação é seguro: um PDF que já está no destino com o mesmo SHA-256
conta como renomeado, o que permite retomar uma execução interrompida.
"""

import copy
import csv
import os
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

from . import ambito, comparacoes, nomeacao, tipologias
from .caminhos import longpath
from .naming import ASSIGNED, _catalogs, execute_records
from .pipeline import atomic_write
from .recolha import sha256_ficheiro

CATALOGO = Path("0_gestao/catalogo")
TABELA = CATALOGO / "correspondencia_nomes_crl2026.csv"
SIMULACAO = CATALOGO / "correspondencia_nomes_crl2026_simulacao.csv"
CAMPOS = (
    "chave", "id_dgert", "familia", "estado", "nome_antigo", "nome_novo",
    "caminho_antigo", "caminho_novo", "sha256", "comparacao", "outros_ficheiros",
    "motivo", "data",
)
ESTADOS = {
    "proposto": "Simulação: seria renomeado",
    "renomeado": "Renomeado nesta execução",
    "ja_renomeado": "Já estava no destino com o mesmo SHA-256",
    "por_confirmar": "Não renomeado; ver o motivo",
}
SUBPASTAS_AMBITO = frozenset(ambito.VALORES)
# Pastas que a procura de outros ficheiros com o nome antigo não percorre:
# 1_fontes/irct e as comparações são tratadas pelo comando; o arquivo não se toca.
NAO_PROCURAR = ("1_fontes/irct", comparacoes.PASTA, "9_arquivo")


def _csv(linhas):
    texto = StringIO(newline="")
    escritor = csv.DictWriter(texto, fieldnames=CAMPOS, delimiter=";", lineterminator="\n",
                              extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(linhas)
    return texto.getvalue()


def _ler_tabela(caminho: Path) -> list[dict]:
    if not caminho.is_file():
        return []
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _pasta_plana(caminho: Path) -> Path:
    """`convencoes/PRI/x.pdf` → `convencoes/`; nas pastas já planas, a própria pasta."""
    pasta = caminho.parent
    return pasta.parent if pasta.name in SUBPASTAS_AMBITO else pasta


def _outros_ficheiros(root: Path, nomes_antigos: set[str]) -> dict[str, list[str]]:
    """Ficheiros da pasta de trabalho cujo nome começa por um nome antigo."""
    encontrados: dict[str, list[str]] = {}
    if not nomes_antigos:
        return encontrados
    excluidos = [root / p for p in NAO_PROCURAR]
    for atual, pastas, ficheiros in os.walk(root):
        atual = Path(atual)
        if any(atual == e or e in atual.parents for e in excluidos):
            pastas[:] = []
            continue
        for nome in [*pastas, *ficheiros]:
            for antigo in nomes_antigos:
                if nome == antigo or nome.startswith(antigo + ".") or nome.startswith(antigo + "_"):
                    encontrados.setdefault(antigo, []).append((atual / nome).relative_to(root).as_posix())
    return encontrados


def planear(registry, root, table, scopes=None) -> list[dict]:
    """Uma linha por documento já nomeado noutro esquema; não altera nada."""
    root = Path(root)
    if scopes is None:
        scopes = ambito.vocabulario_por_omissao()
    entradas = copy.deepcopy(list(registry.entradas.values()))
    regras_path = root / "0_gestao/vocabularios/tipologias_documentais.json"
    regras = tipologias.carregar(regras_path) if regras_path.is_file() else None
    nomeacao.resolver_convencoes_base(entradas, regras)
    linhas = []
    for entrada in entradas:
        atual = entrada.get("nomeacao") or {}
        antigo = atual.get("nome") or atual.get("doc_id") or ""
        if atual.get("estado") not in ASSIGNED or not antigo:
            continue
        if nomeacao.esquema_do_nome(antigo) == "crl2026":
            continue
        caminho = Path(atual.get("caminho") or "")
        linha = {"chave": entrada["chave"], "id_dgert": entrada.get("id_dgert", ""),
                 "familia": nomeacao._familia(entrada), "estado": "por_confirmar",
                 "nome_antigo": antigo, "nome_novo": "", "caminho_antigo": str(caminho),
                 "caminho_novo": "", "sha256": atual.get("sha256", ""), "comparacao": "",
                 "outros_ficheiros": "", "motivo": ""}
        linhas.append(linha)
        try:
            novo, avisos = nomeacao.nome_documento(entrada, tabela=table, vocabulario_ambito=scopes,
                                                   scheme="crl2026")
            linha["nome_novo"] = novo
            bloqueantes = nomeacao.avisos_bloqueantes(avisos)
            if bloqueantes:
                raise ValueError("Sigla ou metadados por confirmar: " + "; ".join(bloqueantes))
            if not str(caminho) or caminho.name != antigo + ".pdf":
                raise ValueError("Caminho atribuído em falta ou diferente do nome; reveja o registo.")
            destino = _pasta_plana(caminho) / (novo + ".pdf")
            linha["caminho_novo"] = str(destino)
            sha = linha["sha256"]
            if not sha:
                raise ValueError("Registo sem SHA-256 do PDF; não renomear.")
            origem_ok = longpath(caminho).is_file()
            destino_ok = longpath(destino).is_file()
            if destino_ok and sha256_ficheiro(longpath(destino)) == sha:
                linha["estado"] = "ja_renomeado"
            elif longpath(destino).exists():
                raise ValueError("Já existe outro ficheiro com o nome novo; não substituir.")
            elif not origem_ok:
                raise FileNotFoundError("PDF com o nome antigo não encontrado: " + str(caminho))
            elif sha256_ficheiro(longpath(caminho)) != sha:
                raise ValueError("SHA-256 do PDF diferente do registo; não renomear.")
            else:
                linha["estado"] = "proposto"
            pasta = root / comparacoes.PASTA / antigo
            if pasta.is_dir():
                linha["comparacao"] = (Path(comparacoes.PASTA) / novo).as_posix()
        except (ValueError, OSError) as erro:
            linha["motivo"] = str(erro)
    # Dois documentos com o mesmo nome novo: nenhum é renomeado.
    destinos: dict[str, list[dict]] = {}
    for linha in linhas:
        if linha["estado"] in {"proposto", "ja_renomeado"}:
            destinos.setdefault(linha["caminho_novo"], []).append(linha)
    for grupo in destinos.values():
        if len(grupo) > 1:
            for linha in grupo:
                linha.update(estado="por_confirmar",
                             motivo="Dois documentos com o mesmo nome novo; reveja o índice e as siglas.")
    outros = _outros_ficheiros(root, {r["nome_antigo"] for r in linhas})
    for linha in linhas:
        linha["outros_ficheiros"] = "; ".join(sorted(outros.get(linha["nome_antigo"], [])))
    return linhas


def _renomear_comparacao(root: Path, antigo: str, novo: str) -> None:
    base = root / comparacoes.PASTA
    pasta, destino = base / antigo, base / novo
    if not pasta.is_dir():
        return
    if destino.exists():
        raise ValueError(f"Já existe a pasta de comparação {novo}; não substituir.")
    for sufixo in (".pdf", comparacoes.SUFIXO_EXCEL):
        ficheiro = pasta / (antigo + sufixo)
        if ficheiro.is_file() and not (pasta / (novo + sufixo)).exists():
            os.rename(longpath(ficheiro), longpath(pasta / (novo + sufixo)))
    os.rename(longpath(pasta), longpath(destino))


def _atualizar_pendentes(root: Path, mapa: dict[str, str]) -> None:
    caminho = root / comparacoes.PASTA / comparacoes.PENDENTES
    if not mapa or not caminho.is_file():
        return
    with caminho.open(encoding="utf-8-sig", newline="") as f:
        leitor = csv.DictReader(f, delimiter=";")
        campos, linhas = leitor.fieldnames or [], list(leitor)
    if "pasta" not in campos:
        return
    for linha in linhas:
        linha["pasta"] = mapa.get(linha["pasta"], linha["pasta"])
    texto = StringIO(newline="")
    escritor = csv.DictWriter(texto, fieldnames=campos, delimiter=";", lineterminator="\n")
    escritor.writeheader()
    escritor.writerows(linhas)
    atomic_write(caminho, texto.getvalue())


def migrar(registry, root, table, scopes=None, *, apply=False) -> list[dict]:
    """Simula (por omissão) ou aplica a renomeação única para crl2026."""
    root = Path(root)
    linhas = planear(registry, root, table, scopes)
    data = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for linha in linhas:
        linha["data"] = data
    if not apply:
        atomic_write(root / SIMULACAO, _csv(linhas))
        return linhas
    # A tabela fica escrita antes de qualquer ficheiro se mover. As linhas de
    # execuções anteriores conservam-se: um documento já renomeado deixa de
    # aparecer no plano, porque o registo já tem o nome novo.
    _catalogs(registry, root)  # um catálogo inválido trava antes de mover PDFs
    anteriores = {r["chave"]: r for r in _ler_tabela(root / TABELA)}

    def gravar():
        atomic_write(root / TABELA, _csv([*{**anteriores, **{r["chave"]: r for r in linhas}}.values()]))

    gravar()
    mapa = {}
    for linha in linhas:
        if linha["estado"] not in {"proposto", "ja_renomeado"}:
            continue
        origem, destino = Path(linha["caminho_antigo"]), Path(linha["caminho_novo"])
        try:
            if linha["estado"] == "proposto":
                if longpath(destino).exists():
                    raise ValueError("Já existe outro ficheiro com o nome novo; não substituir.")
                longpath(destino.parent).mkdir(parents=True, exist_ok=True)
                os.rename(longpath(origem), longpath(destino))
                if sha256_ficheiro(longpath(destino)) != linha["sha256"]:
                    raise OSError("SHA-256 diferente depois de renomear; verifique o ficheiro.")
                linha["estado"] = "renomeado"
            if linha["comparacao"]:
                _renomear_comparacao(root, linha["nome_antigo"], linha["nome_novo"])
            entrada = registry.entradas[linha["chave"]]
            atual = entrada.get("nomeacao") or {}
            entrada["nomeacao"] = {**atual, "nome": linha["nome_novo"], "doc_id": linha["nome_novo"],
                                   "caminho": str(destino), "esquema": "crl2026",
                                   "nome_anterior": linha["nome_antigo"],
                                   "caminho_anterior": linha["caminho_antigo"],
                                   "esquema_anterior": atual.get("esquema", ""),
                                   "renomeado_em": data}
            mapa[linha["nome_antigo"]] = linha["nome_novo"]
        except (ValueError, OSError) as erro:
            linha.update(estado="por_confirmar", motivo=str(erro))
    registry.guardar()
    gravar()
    _atualizar_pendentes(root, mapa)
    for linha in linhas:  # subpastas de âmbito que ficaram vazias
        pasta = Path(linha["caminho_antigo"]).parent
        if pasta.name in SUBPASTAS_AMBITO:
            try:
                longpath(pasta).rmdir()
            except OSError:
                pass  # não vazia ou já removida
    # Catálogo e metadados com os nomes novos: a simulação do `name` reescreve-os
    # a partir do registo, sem mover PDFs.
    execute_records(registry, root, table, scopes, apply=False)
    return linhas


def resumo(linhas: list[dict]) -> dict:
    contagem: dict[str, int] = {}
    for linha in linhas:
        contagem[linha["estado"]] = contagem.get(linha["estado"], 0) + 1
    return contagem


def migrar_registo(registo, root, siglas, scopes_path=None, *, apply=False) -> list[dict]:
    """Entrada do comando `crl-md migrate-names`, com as mesmas fontes do `name`."""
    from .recolha import Registo

    records = Registo.carregar(Path(registo))
    if not records.entradas:
        raise ValueError("Registo vazio ou inexistente. Faça primeiro a recolha a partir dos índices.")
    scopes = None
    if scopes_path is not None and Path(scopes_path).is_file():
        with Path(scopes_path).open(encoding="utf-8-sig", newline="") as handle:
            scopes = {nomeacao.chave_entidade(row["nome"]): row["ambito"]
                      for row in csv.DictReader(handle, delimiter=";")}
    table = nomeacao.tabela_de_siglas(equipa=siglas)
    return migrar(records, root, table, scopes, apply=apply)

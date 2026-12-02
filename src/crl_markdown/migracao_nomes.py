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
from .naming import ASSIGNED, _catalogs, _copy_verified, execute_records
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


def _mover(origem: Path, destino: Path, sha: str = "") -> None:
    """Move sem nunca substituir o destino, mesmo que outro processo o crie ao mesmo tempo.

    A instalação é exclusiva (ligação física, ou criação exclusiva nas partilhas
    sem ligações, como em `naming._copy_verified`) e verificada pelo SHA-256; a
    origem só se apaga depois. Um destino já existente com o mesmo conteúdo
    conta como movido (retoma de uma execução interrompida)."""
    origem, destino = longpath(origem), longpath(destino)
    _copy_verified(origem, destino, sha or sha256_ficheiro(origem))
    origem.unlink()


def _concluir_origem(origem: Path, destino: Path, sha: str) -> None:
    """Remove o PDF com o nome antigo que ficou depois de o destino já estar instalado.

    Só remove a origem quando o destino existe, é um ficheiro e tem o SHA-256
    esperado, e quando a origem é uma cópia idêntica. Destino em falta ou
    diferente, origem diferente ou remoção recusada deixam o documento por
    confirmar, sem apagar nada."""
    origem, destino = longpath(origem), longpath(destino)
    if not origem.exists():
        return
    if not sha or not destino.is_file() or sha256_ficheiro(destino) != sha:
        raise ValueError("O PDF com o nome novo falta ou difere do registo; "
                         "o PDF com o nome antigo foi conservado. Reveja-os à mão.")
    if not origem.is_file() or sha256_ficheiro(origem) != sha:
        raise ValueError("O PDF com o nome antigo ainda existe com conteúdo diferente; reveja-o à mão.")
    try:
        origem.unlink()
    except OSError as erro:
        raise OSError(f"Não foi possível remover o PDF com o nome antigo ({erro}); repita o comando.") from erro


def _reconciliar(registry, anteriores: dict[str, dict]) -> list[dict]:
    """Retoma o que uma execução interrompida deixou a meio, a partir do registo.

    Um documento que o registo já dá como renomeado conclui a remoção do PDF
    antigo e finaliza a sua linha da tabela (que pode ter ficado `proposto` se a
    interrupção caiu entre guardar o registo e gravar a tabela). Devolve as
    linhas que ficaram por confirmar, para entrarem no resultado do comando."""
    falhas = []
    for entrada in registry.entradas.values():
        atual = entrada.get("nomeacao") or {}
        if atual.get("esquema") != "crl2026" or not atual.get("nome_anterior"):
            continue
        linha = anteriores.setdefault(entrada["chave"], {
            "chave": entrada["chave"], "id_dgert": entrada.get("id_dgert", ""),
            "familia": nomeacao._familia(entrada), "estado": "renomeado",
            "nome_antigo": atual["nome_anterior"], "nome_novo": atual.get("nome", ""),
            "caminho_antigo": atual.get("caminho_anterior", ""), "caminho_novo": atual.get("caminho", ""),
            "sha256": atual.get("sha256", ""), "data": atual.get("renomeado_em", "")})
        try:
            if atual.get("caminho_anterior"):
                _concluir_origem(Path(atual["caminho_anterior"]), Path(atual.get("caminho") or ""),
                                 atual.get("sha256", ""))
            if linha.get("estado") not in {"renomeado", "ja_renomeado"}:
                linha.update(estado="renomeado", motivo="")
        except (ValueError, OSError) as erro:
            linha.update(estado="por_confirmar", motivo=str(erro))
            falhas.append(linha)
    return falhas


def _renomear_comparacao(root: Path, antigo: str, novo: str) -> None:
    """Pasta `<antigo>/` passa a `<novo>/`, ficheiro a ficheiro e sem substituir nada.

    Os ficheiros com o nome antigo (PDF atual e Excel) recebem o nome novo; os
    restantes conservam o nome. Uma pasta nova já existente só se aceita para
    retomar uma execução interrompida: cada ficheiro continua a ser instalado em
    exclusivo."""
    base = root / comparacoes.PASTA
    pasta, destino = base / antigo, base / novo
    if not pasta.is_dir():
        return
    longpath(destino).mkdir(exist_ok=True)
    for ficheiro in sorted(pasta.iterdir()):
        nome = ficheiro.name
        if nome.startswith(antigo):
            nome = novo + nome[len(antigo):]
        if ficheiro.is_dir():
            if (destino / nome).exists():
                raise ValueError(f"Já existe {nome} na pasta de comparação {novo}; não substituir.")
            os.rename(longpath(ficheiro), longpath(destino / nome))
        else:
            _mover(ficheiro, destino / nome)
    longpath(pasta).rmdir()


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
        antigo = linha.get("pasta", "")
        if antigo in mapa:
            linha["pasta"] = mapa[antigo]
            excel = linha.get("comparacao") or ""
            if excel.startswith(antigo):
                linha["comparacao"] = mapa[antigo] + excel[len(antigo):]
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
    falhas = _reconciliar(registry, anteriores)

    def gravar():
        atomic_write(root / TABELA, _csv([*{**anteriores, **{r["chave"]: r for r in linhas}}.values()]))

    gravar()
    for linha in linhas:
        if linha["estado"] not in {"proposto", "ja_renomeado"}:
            continue
        origem, destino = Path(linha["caminho_antigo"]), Path(linha["caminho_novo"])
        try:
            if linha["estado"] == "proposto":
                if longpath(destino).exists():
                    raise ValueError("Já existe outro ficheiro com o nome novo; não substituir.")
                _mover(origem, destino, linha["sha256"])
                linha["estado"] = "renomeado"
            else:  # destino já instalado: concluir a remoção do PDF antigo
                _concluir_origem(origem, destino, linha["sha256"])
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
        except (ValueError, OSError) as erro:
            linha.update(estado="por_confirmar", motivo=str(erro))
    registry.guardar()
    gravar()
    # O mapa vem da tabela gravada, e não só desta execução: repetir o comando
    # conclui a atualização do pendentes.csv interrompida numa execução anterior.
    tabela = _ler_tabela(root / TABELA)
    mapa = {r["nome_antigo"]: r["nome_novo"] for r in tabela
            if r.get("estado") in {"renomeado", "ja_renomeado"} and r.get("nome_novo")}
    for entrada in registry.entradas.values():  # o registo também conta como prova
        atual = entrada.get("nomeacao") or {}
        if atual.get("esquema") == "crl2026" and atual.get("nome_anterior"):
            mapa.setdefault(atual["nome_anterior"], atual.get("nome", ""))
    _atualizar_pendentes(root, mapa)
    for linha in tabela:  # subpastas de âmbito que ficaram vazias
        if not linha.get("caminho_antigo"):
            continue
        pasta = Path(linha["caminho_antigo"]).parent
        if pasta.name in SUBPASTAS_AMBITO:
            try:
                longpath(pasta).rmdir()
            except OSError:
                pass  # não vazia ou já removida
    # Catálogo e metadados com os nomes novos: a simulação do `name` reescreve-os
    # a partir do registo, sem mover PDFs.
    execute_records(registry, root, table, scopes, apply=False)
    # Pendências da reconciliação também contam no resumo e no código de saída.
    planeadas = {linha["chave"] for linha in linhas}
    return linhas + [linha for linha in falhas if linha["chave"] not in planeadas]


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

"""Decisões da equipa sobre siglas: aplicar à lista_siglas_global e regerar o siglas.csv.

Duas entradas, escritas pela recolha ao lado do registo:

1. `siglas_novas.csv`: entidades fora da lista que receberam sigla por regra.
   Entram todas, sem revisão (decisão de 2026-11-27), com um `id_entidade`
   NOM-NNNN. Uma entidade que já esteja na lista não se repete.
2. `siglas_pendentes.csv`: siglas que bloqueiam documentos. Só contam as
   linhas com `aprovar` na coluna `decisao`. A entidade é a do `id_entidade`
   da linha ou, sem ele, a de nome com a mesma grafia exata (Mosteiro e
   Mosteirô são diferentes), ou a que tem esse nome como rótulo CRL. A sigla
   aprovada passa a ser a dela, sem pendentes em `revisao`; outras entidades
   com a mesma grafia e outra sigla ficam `Desativada`. Se a sigla aprovada já
   pertence a outra entidade, o nome entra como rótulo dela e o registo
   genérico fica `Desativada` (a sigla nunca se duplica). Um nome fora da
   lista cuja sigla já pertence a uma só entidade entra como rótulo dela;
   senão, entra como entidade nova.

O comando `scripts/acrescentar_siglas.py` aplica estas regras à lista do
repositório. Na pasta de trabalho RNC há uma só coisa que a equipa escreve, o
diário `0_gestao/vocabularios/decisoes_siglas.csv`. A lista que vem com a
aplicação é a semente; a lista efectiva e o siglas.csv da pasta são sempre
gerados de semente mais diário (`sincronizar_pasta`) e nunca se editam.
"""

import csv
import hashlib
import io
import json
import re
import shutil
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from . import nomeacao, siglas_lista
from .caminhos import replace_file

APROVAR = {"aprovar", "aprovado", "aprovada", "sim", "s"}


def _ler(caminho: Path) -> tuple[list[str], list[dict], str]:
    bruto = Path(caminho).read_bytes().decode("utf-8-sig")
    fim = "\r\n" if "\r\n" in bruto else "\n"
    leitor = csv.DictReader(io.StringIO(bruto), delimiter=";")
    return list(leitor.fieldnames or []), list(leitor), fim


def _escrever_lista(caminho: Path, campos: list[str], linhas: list[dict], fim: str) -> None:
    texto = io.StringIO()
    escritor = csv.DictWriter(texto, fieldnames=campos, delimiter=";", lineterminator=fim,
                              extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(linhas)
    Path(caminho).write_text(texto.getvalue(), encoding="utf-8", newline="")


def _proximo_id(linhas: list[dict]) -> int:
    numeros = [int(m.group(1)) for linha in linhas
               if (m := re.fullmatch(r"NOM-(\d+)", linha.get("id_entidade", "")))]
    return max(numeros, default=0) + 1


def _nova(nome: str, sigla: str, ident: int, hoje: str, categoria: str) -> dict:
    return {"sigla": sigla, "nome": nome, "fonte": nomeacao.FONTE_REGRA, "categoria": categoria,
            "estado": "Em uso", "sigla_unica": "VERDADEIRO", "id_entidade": f"NOM-{ident:04d}",
            "data_atualizacao": hoje}


def _rotulos(linha: dict) -> list[str]:
    return [r.strip() for r in (linha.get("rotulos_crl") or "").split("|") if r.strip()]


def _ativa(linha: dict) -> bool:
    return (linha.get("estado") or "").strip().casefold() != "desativada"


def _sigla(valor: str) -> str:
    return nomeacao.normalizar_sigla(valor).casefold()


def aplicar(lista: list[dict], novas: list[dict], decisoes: list[dict], hoje: str) -> dict:
    """Altera `lista` no lugar e devolve o relatório do que mudou.

    A entidade identifica-se pelo `id_entidade` da decisão ou, sem ele, pela
    grafia exata do nome (`chave_grafia`), nunca pela chave sem acentos:
    Mosteiro e Mosteirô são entidades diferentes. Um nome que é rótulo CRL de
    uma entidade (`rotulos_crl`) aplica a decisão a essa entidade."""
    rel = {"acrescentadas": [], "ja_na_lista": [], "aprovadas": [], "desativadas": [],
           "rotulos": [], "conflitos": [], "ignoradas": 0}
    por_id = {linha.get("id_entidade", ""): linha for linha in lista if linha.get("id_entidade")}
    por_grafia: dict[str, list[dict]] = {}
    por_rotulo: dict[str, list[dict]] = {}
    for linha in lista:
        por_grafia.setdefault(nomeacao.chave_grafia(linha["nome"]), []).append(linha)
        for rotulo in _rotulos(linha):
            por_rotulo.setdefault(nomeacao.chave_grafia(rotulo), []).append(linha)
    ident = _proximo_id(lista)

    def acrescentar(nome, sigla, categoria):
        nonlocal ident
        linha = _nova(nome, sigla, ident, hoje, categoria)
        ident += 1
        lista.append(linha)
        por_id[linha["id_entidade"]] = linha
        por_grafia.setdefault(nomeacao.chave_grafia(nome), []).append(linha)
        return linha

    # Os índices de rótulos acompanham cada mudança, para que a decisão
    # seguinte veja a lista como ficou depois da anterior (tomada na mesma
    # sessão ou reaplicada a partir do diário).
    def juntar_rotulo(dono, nome, grafia):
        if grafia not in {nomeacao.chave_grafia(r) for r in _rotulos(dono)}:
            dono["rotulos_crl"] = " | ".join([*_rotulos(dono), nome])
        dono["data_atualizacao"] = hoje
        donos_do_rotulo = por_rotulo.setdefault(grafia, [])
        if not any(linha is dono for linha in donos_do_rotulo):
            donos_do_rotulo.append(dono)

    def tirar_rotulo(linha, grafia):
        linha["rotulos_crl"] = " | ".join(r for r in _rotulos(linha) if nomeacao.chave_grafia(r) != grafia)
        linha["data_atualizacao"] = hoje
        por_rotulo[grafia] = [outra for outra in por_rotulo.get(grafia, []) if outra is not linha]
        if not por_rotulo[grafia]:
            del por_rotulo[grafia]

    for nova in novas:
        nome, sigla = nova.get("nome", "").strip(), nova.get("sigla", "").strip()
        if not nome or not sigla:
            rel["ignoradas"] += 1
            continue
        grafia = nomeacao.chave_grafia(nome)
        if grafia in por_grafia or grafia in por_rotulo:
            rel["ja_na_lista"].append(nome)
            continue
        linha = acrescentar(nome, sigla, nova.get("categoria") or "Entidade nova")
        rel["acrescentadas"].append((linha["id_entidade"], sigla, nome))

    for decisao in decisoes:
        if (decisao.get("decisao") or "").strip().casefold() not in APROVAR:
            rel["ignoradas"] += 1
            continue
        nome, sigla = decisao.get("nome", "").strip(), decisao.get("sigla", "").strip()
        if not nome or not sigla:
            rel["ignoradas"] += 1
            continue
        grafia = nomeacao.chave_grafia(nome)
        ids = [i for i in (decisao.get("id_entidade") or "").split() if i in por_id]
        pelo_rotulo = False
        if ids:
            candidatos = [por_id[i] for i in ids]
        else:
            candidatos = [linha for linha in por_grafia.get(grafia, []) if _ativa(linha)]
            if not candidatos:
                candidatos = [linha for linha in por_rotulo.get(grafia, []) if _ativa(linha)]
                pelo_rotulo = bool(candidatos)
        if not candidatos:
            # Fora da lista: um nome alternativo de uma entidade que já tem esta
            # sigla entra como rótulo dela; senão, é uma entidade nova.
            donos = {id(linha): linha for linha in lista if _ativa(linha) and _sigla(linha["sigla"]) == _sigla(sigla)}
            if len(donos) == 1:
                dono = next(iter(donos.values()))
                juntar_rotulo(dono, nome, grafia)
                rel["rotulos"].append((dono["id_entidade"], sigla, nome))
            else:
                linha = acrescentar(nome, sigla, "Entidade nova (aprovada pela equipa)")
                rel["aprovadas"].append((linha["id_entidade"], sigla, nome))
            continue
        # A sigla aprovada já é de outra entidade (por exemplo «Freguesia de
        # Mosteiro» aprovada como JF-MOSTEIRO-BRAGA): o nome passa a rótulo
        # dessa entidade e o registo genérico sai, em vez de duplicar a sigla.
        ids_candidatos = {id(linha) for linha in candidatos}
        donos = {linha.get("id_entidade") or id(linha): linha for linha in lista
                 if _ativa(linha) and id(linha) not in ids_candidatos and _sigla(linha["sigla"]) == _sigla(sigla)}
        if len(donos) > 1:
            rel["conflitos"].append((sigla, nome, sorted(str(i) for i in donos)))
            continue
        if donos and not pelo_rotulo:
            dono = next(iter(donos.values()))
            juntar_rotulo(dono, nome, grafia)
            rel["rotulos"].append((dono["id_entidade"], sigla, nome))
            for generica in candidatos:
                generica["estado"] = "Desativada"
                generica["revisao"] = (f"nome associado a {dono['id_entidade']} ({sigla}) "
                                       f"por decisão da equipa de {hoje}")
                generica["data_atualizacao"] = hoje
                rel["desativadas"].append((generica["id_entidade"], generica["sigla"], generica["nome"]))
            continue
        if donos:
            # Um rótulo partilhado aprovado com a sigla de outra entidade: o
            # rótulo passa para essa entidade e sai das outras.
            dono = next(iter(donos.values()))
            for outra in candidatos:
                tirar_rotulo(outra, grafia)
            juntar_rotulo(dono, nome, grafia)
            rel["rotulos"].append((dono["id_entidade"], sigla, nome))
            continue
        escolhida = next((linha for linha in candidatos if _sigla(linha["sigla"]) == _sigla(sigla)), candidatos[0])
        escolhida["sigla"], escolhida["revisao"], escolhida["data_atualizacao"] = sigla, "", hoje
        rel["aprovadas"].append((escolhida["id_entidade"], sigla, nome))
        for outra in candidatos:
            if outra is escolhida or _sigla(outra["sigla"]) == _sigla(sigla):
                continue
            if pelo_rotulo:
                # O rótulo deixa de apontar para as outras entidades.
                tirar_rotulo(outra, grafia)
                continue
            outra["estado"] = "Desativada"
            outra["revisao"] = f"substituída por {sigla} (decisão da equipa de {hoje})"
            outra["data_atualizacao"] = hoje
            rel["desativadas"].append((outra["id_entidade"], outra["sigla"], outra["nome"]))
    return rel


def regerar(lista: Path, destinos: list[Path]) -> str:
    """Regera cada siglas.csv indicado (e o manifesto ao lado) a partir da lista."""
    linhas, relatorio = siglas_lista.converter(siglas_lista.ler_lista(lista), Path(lista).name)
    for destino in destinos:
        destino = Path(destino)
        temporario = destino.with_name(destino.name + ".novo")
        temporario.unlink(missing_ok=True)
        siglas_lista.escrever(linhas, temporario)
        replace_file(temporario, destino)
        manifesto = destino.with_name(destino.stem + ".manifest.json")
        siglas_lista.escrever_manifesto(lista, destino, relatorio, manifesto)
    return siglas_lista.texto_relatorio(relatorio)


# Pasta de trabalho RNC ------------------------------------------------------
#
# Fonte e derivados (proposta de fonte única aprovada a 02/12/2026):
# 1. semente: a lista_siglas_global que vem com a aplicação (só muda por PR);
# 2. diário: 0_gestao/vocabularios/decisoes_siglas.csv, só acrescentado pela
#    janela de aprovação; é a única fonte escrita pela equipa;
# 3. derivados: lista_siglas_efectiva.csv, siglas.csv e siglas.manifest.json da
#    pasta, gerados de semente mais diário. O manifesto guarda os hashes das
#    duas fontes; quando um deles muda, os derivados são regerados.

LISTA = "lista_siglas_global.csv"
LISTA_EFECTIVA = "lista_siglas_efectiva.csv"
DIARIO = "decisoes_siglas.csv"
SEMENTE = Path(__file__).resolve().parent / "vocabularios" / LISTA
DERIVADOS = (LISTA_EFECTIVA, "siglas.csv", "siglas.manifest.json")
CAMPOS_PENDENTES = ("nome", "sigla", "decisao", "id_entidade", "documentos", "atencao")
# id_entidade: a entidade a que a decisão ficou ligada; id_indicado: a que vinha
# no siglas_pendentes.csv, usada para voltar a aplicar a decisão sobre uma
# semente nova.
CAMPOS_REGISTO = ("data", "responsavel", "nome", "sigla", "id_entidade", "resultado", "documentos",
                  "id_indicado")
NAO_APLICADA = "não aplicada"
_SIGLA_VALIDA = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")


def vocabularios(workspace: Path) -> Path:
    return Path(workspace) / "0_gestao/vocabularios"


def ficheiro_pendentes(workspace: Path) -> Path:
    return Path(workspace) / "0_gestao/catalogo/siglas_pendentes.csv"


def linhas_para_decidir(workspace: Path) -> list[dict]:
    """O que a janela de aprovação mostra: o siglas_pendentes.csv da última recolha
    e as decisões do diário que a lista actual já não deixa aplicar.

    As segundas não precisam de nova recolha: chegam com a sigla decidida antes
    (para corrigir), a entidade indicada e os documentos, e o aviso em `atencao`."""
    linhas = ler_pendentes(workspace)
    vistas = {nomeacao.chave_grafia(linha["nome"]) for linha in linhas}
    for pendente in decisoes_por_resolver(workspace):
        if nomeacao.chave_grafia(pendente.get("nome", "")) in vistas:
            continue
        linhas.append({"nome": pendente.get("nome", ""), "sigla": pendente.get("sigla", ""), "decisao": "",
                       "id_entidade": pendente.get("id_entidade", ""),
                       "documentos": pendente.get("documentos", ""),
                       "atencao": f"decidida a {pendente.get('data', '')}, deixou de se aplicar: "
                                  f"{pendente.get('motivo', '')}"})
    return linhas


def ler_pendentes(workspace: Path) -> list[dict]:
    """Linhas do siglas_pendentes.csv escrito pela última recolha (vazio se não houver)."""
    caminho = ficheiro_pendentes(workspace)
    if not caminho.is_file():
        return []
    return [{campo: (linha.get(campo) or "").strip() for campo in CAMPOS_PENDENTES}
            for linha in _ler(caminho)[1] if (linha.get("nome") or "").strip()]


def validar_sigla(sigla: str) -> str:
    """Erro em linguagem simples, ou '' se a sigla serve."""
    sigla = (sigla or "").strip()
    if not sigla:
        return "Escreva a sigla."
    if not _SIGLA_VALIDA.fullmatch(sigla):
        return "Use só letras sem acentos, algarismos e hífenes."
    if len(nomeacao.normalizar_sigla(sigla)) < len(sigla.replace("-", "")):
        return f"A sigla tem mais de {nomeacao.MAX_SIGLA} letras e algarismos."
    return ""


def _sha(caminho: Path) -> str:
    caminho = Path(caminho)
    return hashlib.sha256(caminho.read_bytes()).hexdigest() if caminho.is_file() else ""


def _semente(semente: Path | None) -> Path:
    semente = Path(semente) if semente else SEMENTE
    if not semente.is_file():
        raise ValueError("Esta versão da aplicação não traz a lista de siglas. Use o pacote "
                         "de atualização mais recente.")
    return semente


def ler_diario(workspace: Path) -> list[dict]:
    """Decisões do diário da pasta, pela ordem em que foram tomadas."""
    caminho = vocabularios(workspace) / DIARIO
    if not caminho.is_file():
        return []
    return [linha for linha in _ler(caminho)[1] if (linha.get("nome") or "").strip()]


def decisoes_do_diario(linhas: list[dict]) -> list[tuple[str, dict]]:
    """(data, decisão) pela ordem do diário, prontas para `aplicar`, sem as não aplicadas."""
    return [((linha.get("data") or "").strip(),
             {"nome": linha.get("nome", ""), "sigla": linha.get("sigla", ""), "decisao": "aprovar",
              "id_entidade": (linha.get("id_indicado") or "").strip(),
              "documentos": (linha.get("documentos") or "").strip()})
            for linha in linhas if (linha.get("resultado") or "").strip() != NAO_APLICADA]


_grafia = lru_cache(maxsize=None)(nomeacao.chave_grafia)


def entidades_da_decisao(lista: list[dict], decisao: dict) -> set[str]:
    """Os `id_entidade` a que uma decisão se refere, resolvidos como em `aplicar`:
    os indicados na decisão; sem eles, as entidades activas com a mesma grafia do
    nome; sem estas, as que têm esse nome como rótulo CRL. Vazio quando o nome
    não está na lista."""
    existentes = {linha.get("id_entidade", "") for linha in lista}
    ids = {i for i in (decisao.get("id_entidade") or "").split() if i in existentes}
    if ids:
        return ids
    grafia = _grafia(decisao.get("nome", "").strip())
    ativas = [linha for linha in lista if _ativa(linha)]
    ids = {linha.get("id_entidade", "") for linha in ativas if _grafia(linha["nome"]) == grafia}
    if not ids:
        ids = {linha.get("id_entidade", "") for linha in ativas
               if any(_grafia(r) == grafia for r in _rotulos(linha))}
    return ids - {""}


def reaplicar_diario(lista: list[dict], diario: list[dict]) -> dict:
    """Reaplica o diário à lista, uma decisão de cada vez e pela ordem em que foi tomada.

    Devolve o relatório acumulado. `nao_reaplicadas` lista as decisões que a
    lista actual já não deixa aplicar (por exemplo, uma semente nova deu a
    mesma sigla a várias entidades) e que nenhuma decisão posterior sobre a
    mesma entidade resolveu. A entidade identifica-se pelo `id_entidade`
    (indicado ou resolvido como em `aplicar`, incluindo rótulos CRL); só sem
    nenhum se usa a grafia do nome. Assim, um rótulo e o nome canónico da mesma
    entidade fecham a mesma pendência, e duas entidades homónimas com IDs
    diferentes ficam separadas. Cada pendência é um dicionário com data, nome,
    sigla, motivo, id_entidade e documentos, pronto para a janela de aprovação."""
    total = {"aprovadas": [], "rotulos": [], "desativadas": [], "conflitos": []}
    abertas: list[dict] = []

    def mesma_entidade(aberta, ids, grafia):
        return bool(aberta["_ids"] & ids) if aberta["_ids"] or ids else aberta["_grafia"] == grafia

    for data, decisao in decisoes_do_diario(diario):
        ids = entidades_da_decisao(lista, decisao)
        grafia = _grafia(decisao["nome"].strip())
        rel = aplicar(lista, [], [decisao], data)
        for chave in total:
            total[chave] += rel[chave]
        if rel["aprovadas"] or rel["rotulos"]:
            # Uma decisão aplicada fecha as pendências da mesma entidade, e também
            # as da entidade a que o nome ficou ligado.
            tocadas = ids | {ident for ident, _s, _n in rel["aprovadas"] + rel["rotulos"] if ident}
            abertas = [a for a in abertas if not mesma_entidade(a, tocadas, grafia)]
        for sigla, nome, conflito in rel["conflitos"]:
            abertas = [a for a in abertas if not mesma_entidade(a, ids, grafia)]
            abertas.append({
                "data": data, "nome": nome, "sigla": sigla,
                "motivo": f"a sigla pertence a várias entidades ({', '.join(conflito)})",
                # O ID resolvido segue para a janela, para a nova decisão cair na mesma entidade.
                "id_entidade": decisao.get("id_entidade", "") or " ".join(sorted(ids)),
                "documentos": decisao.get("documentos", ""), "_ids": ids, "_grafia": grafia})
    total["nao_reaplicadas"] = [{k: v for k, v in a.items() if not k.startswith("_")} for a in abertas]
    return total


def _efectiva(semente: Path, diario: list[dict]) -> tuple[list[str], list[dict], str, dict]:
    campos, linhas, fim = _ler(semente)
    return campos, linhas, fim, reaplicar_diario(linhas, diario)


def _guardar_anteriores(pasta: Path, carimbo: str) -> Path | None:
    nomes = [nome for nome in (*DERIVADOS, LISTA) if (pasta / nome).is_file()]
    if not nomes:
        return None
    destino = pasta / "anteriores" / carimbo
    destino.mkdir(parents=True, exist_ok=True)
    for nome in nomes:
        shutil.copy2(pasta / nome, destino / nome)
    return destino


def _estado_manifesto(pasta: Path) -> dict:
    try:
        return json.loads((pasta / "siglas.manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _escrever_derivados(pasta: Path, semente: Path, campos, linhas, fim, nao_reaplicadas=()) -> str:
    """Escreve lista efectiva, siglas.csv e manifesto, cada um por troca atómica."""
    pasta.mkdir(parents=True, exist_ok=True)
    lista = pasta / LISTA_EFECTIVA
    temporario = lista.with_name(lista.name + ".novo")
    _escrever_lista(temporario, campos, linhas, fim)
    replace_file(temporario, lista)
    texto = regerar(lista, [pasta / "siglas.csv"])
    manifesto = pasta / "siglas.manifest.json"
    dados = _estado_manifesto(pasta)
    from . import __version__
    dados.update({
        "gerado_por": "crl_markdown.siglas_decisoes (semente da aplicação + diário da equipa)",
        "aviso": "Ficheiros gerados: não editar. Para mudar uma sigla, use «Aprovar siglas pendentes…».",
        "semente": {"ficheiro": LISTA, "versao_aplicacao": __version__, "sha256": _sha(semente)},
        "diario": {"ficheiro": DIARIO, "sha256": _sha(pasta / DIARIO),
                   "decisoes": len(decisoes_do_diario(ler_diario(pasta.parents[1]))),
                   "nao_reaplicadas": list(nao_reaplicadas)},
    })
    manifesto.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return texto


def desactualizada(workspace: Path, *, semente: Path | None = None) -> str:
    """Porque é que os derivados da pasta têm de ser regerados, ou '' se estão em dia."""
    pasta = vocabularios(workspace)
    semente = _semente(semente)
    if not all((pasta / nome).is_file() for nome in DERIVADOS):
        return "derivados em falta"
    dados = _estado_manifesto(pasta)
    if (dados.get("semente") or {}).get("sha256") != _sha(semente):
        return "semente nova" if dados.get("semente") else "siglas.csv de uma versão anterior da aplicação"
    if (dados.get("diario") or {}).get("sha256") != _sha(pasta / DIARIO):
        return "diário alterado"
    if dados.get("sha256_saida") != _sha(pasta / "siglas.csv"):
        return "siglas.csv alterado à mão"
    return ""


def sincronizar_pasta(workspace: Path, *, semente: Path | None = None) -> dict | None:
    """Regera os derivados da pasta quando a semente ou o diário mudaram.

    Devolve None quando já estavam em dia; senão, o motivo e a pasta onde ficou
    a versão anterior (se havia). Não perde decisões: o diário volta a ser
    aplicado por cima da semente nova."""
    semente = _semente(semente)
    motivo = desactualizada(workspace, semente=semente)
    if not motivo:
        return None
    pasta = vocabularios(workspace)
    anteriores = _guardar_anteriores(pasta, datetime.now().strftime("%Y%m%d_%H%M%S"))
    campos, linhas, fim, rel = _efectiva(semente, ler_diario(workspace))
    texto = _escrever_derivados(pasta, semente, campos, linhas, fim, rel["nao_reaplicadas"])
    return {"motivo": motivo, "pasta_anteriores": str(anteriores) if anteriores else None,
            "relatorio_siglas": texto, "nao_reaplicadas": rel["nao_reaplicadas"]}


def decisoes_por_resolver(workspace: Path) -> list[dict]:
    """Decisões do diário que a última geração não conseguiu reaplicar (do manifesto)."""
    dados = _estado_manifesto(vocabularios(workspace))
    return list((dados.get("diario") or {}).get("nao_reaplicadas") or [])


def texto_por_resolver(pendentes: list[dict]) -> str:
    """Aviso em linguagem simples para a aplicação e a linha de comandos, ou ''."""
    if not pendentes:
        return ""
    linhas = [f"Atenção: {len(pendentes)} decisão(ões) do diário de siglas já não se aplicam à lista "
              "actual e os documentos dessas entidades voltam a ficar por confirmar. Volte a decidir "
              "em «Aprovar siglas pendentes…»:"]
    linhas += [f"  {p['nome']} = {p['sigla']} (decidida a {p['data']}): {p['motivo']}" for p in pendentes]
    return "\n".join(linhas)


def _escrever_csv(caminho: Path, campos, linhas, *, acrescentar=False):
    novo = not caminho.is_file() or not acrescentar
    texto = io.StringIO()
    escritor = csv.DictWriter(texto, fieldnames=campos, delimiter=";", lineterminator="\n",
                              extrasaction="ignore")
    if novo:
        escritor.writeheader()
    escritor.writerows(linhas)
    if acrescentar and not novo:
        with caminho.open("a", encoding="utf-8", newline="") as f:
            f.write(texto.getvalue())
        return
    temporario = caminho.with_name(caminho.name + ".novo")
    temporario.write_text(texto.getvalue(), encoding="utf-8-sig", newline="")
    replace_file(temporario, caminho)


def aplicar_na_pasta(workspace: Path, decisoes: list[dict], *, responsavel: str = "",
                     hoje: str | None = None, semente: Path | None = None) -> dict:
    """Regista no diário as decisões aprovadas e regera os derivados da pasta.

    `decisoes` tem as colunas do siglas_pendentes.csv; só contam as que têm
    `aprovar` em `decisao`. As decisões são aplicadas à lista efectiva (semente
    mais diário); só as que mudam alguma coisa entram no diário como aplicadas.
    Guarda antes os derivados em `anteriores/<data e hora>` e tira do
    siglas_pendentes.csv as linhas aplicadas. Devolve o relatório de `aplicar`
    com `aplicadas` (nomes) e `pasta_anteriores`."""
    workspace = Path(workspace)
    aprovadas = [d for d in decisoes if (d.get("decisao") or "").strip().casefold() in APROVAR]
    for decisao in aprovadas:
        erro = validar_sigla(decisao.get("sigla", ""))
        if erro:
            raise ValueError(f"{decisao.get('nome', '')}: {erro}")
    hoje = hoje or date.today().isoformat()
    semente = _semente(semente)
    pasta = vocabularios(workspace)
    campos, linhas, fim, rel_diario = _efectiva(semente, ler_diario(workspace))
    rel = aplicar(linhas, [], aprovadas, hoje)
    aplicadas = {nome for _ident, _sigla, nome in rel["aprovadas"] + rel["rotulos"]}
    rel["aplicadas"] = sorted(aplicadas)
    if not aplicadas:
        rel["pasta_anteriores"] = None
        rel["nao_reaplicadas"] = rel_diario["nao_reaplicadas"]
        return rel
    pasta.mkdir(parents=True, exist_ok=True)
    anteriores = _guardar_anteriores(pasta, datetime.now().strftime("%Y%m%d_%H%M%S"))
    rel["pasta_anteriores"] = str(anteriores) if anteriores else None
    por_nome = {ident_nome: (ident, sigla) for ident, sigla, ident_nome in rel["aprovadas"] + rel["rotulos"]}
    registo = []
    for decisao in aprovadas:
        nome = decisao["nome"].strip()
        if nome in por_nome:
            ident, sigla = por_nome[nome]
            resultado = "rótulo de entidade existente" if (ident, sigla, nome) in rel["rotulos"] else "aprovada"
        else:
            ident, sigla, resultado = decisao.get("id_entidade", ""), decisao["sigla"], NAO_APLICADA
        registo.append({"data": hoje, "responsavel": responsavel, "nome": nome, "sigla": sigla,
                        "id_entidade": ident, "resultado": resultado,
                        "documentos": decisao.get("documentos", ""),
                        "id_indicado": (decisao.get("id_entidade") or "").strip()})
    _escrever_csv(pasta / DIARIO, CAMPOS_REGISTO, registo, acrescentar=True)
    # Os derivados saem de semente mais diário completo, como numa regeneração:
    # o resultado é o mesmo, e uma decisão antiga que esta resolve sai das
    # pendências.
    campos, linhas, fim, rel_diario = _efectiva(semente, ler_diario(workspace))
    rel["nao_reaplicadas"] = rel_diario["nao_reaplicadas"]
    rel["relatorio_siglas"] = _escrever_derivados(pasta, semente, campos, linhas, fim,
                                                  rel_diario["nao_reaplicadas"])
    pendentes = ficheiro_pendentes(workspace)
    if pendentes.is_file():
        restantes = [linha for linha in ler_pendentes(workspace) if linha["nome"] not in aplicadas]
        if restantes:
            _escrever_csv(pendentes, CAMPOS_PENDENTES, restantes)
        else:
            pendentes.unlink()
    return rel

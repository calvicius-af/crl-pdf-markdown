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

O comando `scripts/acrescentar_siglas.py` aplica estas regras a qualquer lista.
A janela «Aprovar siglas pendentes…» aplica-as à pasta de trabalho RNC com
`aplicar_na_pasta`: a lista e o siglas.csv ficam em `0_gestao/vocabularios`,
as versões anteriores em `0_gestao/vocabularios/anteriores` e cada decisão em
`0_gestao/vocabularios/decisoes_siglas.csv`.
"""

import csv
import io
import os
import re
import shutil
from datetime import date, datetime
from importlib.resources import files
from pathlib import Path

from . import nomeacao, siglas_lista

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
                dono["rotulos_crl"] = " | ".join([*_rotulos(dono), nome])
                dono["data_atualizacao"] = hoje
                por_rotulo.setdefault(grafia, []).append(dono)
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
            if grafia not in {nomeacao.chave_grafia(r) for r in _rotulos(dono)}:
                dono["rotulos_crl"] = " | ".join([*_rotulos(dono), nome])
            dono["data_atualizacao"] = hoje
            por_rotulo.setdefault(grafia, []).append(dono)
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
                outra["rotulos_crl"] = " | ".join(
                    r for r in _rotulos(outra) if nomeacao.chave_grafia(r) != grafia)
                outra["data_atualizacao"] = hoje
            if grafia not in {nomeacao.chave_grafia(r) for r in _rotulos(dono)}:
                dono["rotulos_crl"] = " | ".join([*_rotulos(dono), nome])
            dono["data_atualizacao"] = hoje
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
                outra["rotulos_crl"] = " | ".join(
                    r for r in _rotulos(outra) if nomeacao.chave_grafia(r) != grafia)
                outra["data_atualizacao"] = hoje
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
        os.replace(temporario, destino)
        manifesto = destino.with_name(destino.stem + ".manifest.json")
        siglas_lista.escrever_manifesto(lista, destino, relatorio, manifesto)
    return siglas_lista.texto_relatorio(relatorio)


# Pasta de trabalho RNC ------------------------------------------------------

LISTA = "lista_siglas_global.csv"
CAMPOS_PENDENTES = ("nome", "sigla", "decisao", "id_entidade", "documentos", "atencao")
CAMPOS_REGISTO = ("data", "responsavel", "nome", "sigla", "id_entidade", "resultado", "documentos")
_SIGLA_VALIDA = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")


def vocabularios(workspace: Path) -> Path:
    return Path(workspace) / "0_gestao/vocabularios"


def ficheiro_pendentes(workspace: Path) -> Path:
    return Path(workspace) / "0_gestao/catalogo/siglas_pendentes.csv"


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


def _lista_da_pasta(workspace: Path) -> Path:
    """A lista da pasta de trabalho; na primeira vez, copiada da aplicação."""
    lista = vocabularios(workspace) / LISTA
    if not lista.is_file():
        origem = files("crl_markdown").joinpath("vocabularios", LISTA)
        if not origem.is_file():
            raise ValueError("Esta versão da aplicação não traz a lista de siglas. Use o pacote "
                             "de atualização mais recente.")
        lista.parent.mkdir(parents=True, exist_ok=True)
        temporario = lista.with_name(lista.name + ".novo")
        temporario.write_bytes(origem.read_bytes())
        os.replace(temporario, lista)
    return lista


def _guardar_anteriores(pasta: Path, carimbo: str) -> Path:
    destino = pasta / "anteriores" / carimbo
    destino.mkdir(parents=True, exist_ok=True)
    for nome in (LISTA, "siglas.csv", "siglas.manifest.json"):
        if (pasta / nome).is_file():
            shutil.copy2(pasta / nome, destino / nome)
    return destino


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
    os.replace(temporario, caminho)


def aplicar_na_pasta(workspace: Path, decisoes: list[dict], *, responsavel: str = "",
                     hoje: str | None = None) -> dict:
    """Aplica as decisões aprovadas à lista da pasta de trabalho e regera o siglas.csv.

    `decisoes` tem as colunas do siglas_pendentes.csv; só contam as que têm
    `aprovar` em `decisao`. Guarda antes a lista e o siglas.csv em
    `anteriores/<data e hora>`, regista cada decisão em `decisoes_siglas.csv` e
    tira do siglas_pendentes.csv as linhas aplicadas. Devolve o relatório de
    `aplicar` com `aplicadas` (nomes) e `pasta_anteriores`."""
    workspace = Path(workspace)
    aprovadas = [d for d in decisoes if (d.get("decisao") or "").strip().casefold() in APROVAR]
    for decisao in aprovadas:
        erro = validar_sigla(decisao.get("sigla", ""))
        if erro:
            raise ValueError(f"{decisao.get('nome', '')}: {erro}")
    hoje = hoje or date.today().isoformat()
    pasta = vocabularios(workspace)
    lista = _lista_da_pasta(workspace)
    campos, linhas, fim = _ler(lista)
    rel = aplicar(linhas, [], aprovadas, hoje)
    aplicadas = {nome for _ident, _sigla, nome in rel["aprovadas"] + rel["rotulos"]}
    rel["aplicadas"] = sorted(aplicadas)
    if not aplicadas:
        rel["pasta_anteriores"] = None
        return rel
    rel["pasta_anteriores"] = str(_guardar_anteriores(pasta, datetime.now().strftime("%Y%m%d_%H%M%S")))
    temporario = lista.with_name(lista.name + ".novo")
    _escrever_lista(temporario, campos, linhas, fim)
    os.replace(temporario, lista)
    rel["relatorio_siglas"] = regerar(lista, [pasta / "siglas.csv"])
    por_nome = {ident_nome: (ident, sigla) for ident, sigla, ident_nome in rel["aprovadas"] + rel["rotulos"]}
    registo = []
    for decisao in aprovadas:
        nome = decisao["nome"].strip()
        if nome in por_nome:
            ident, sigla = por_nome[nome]
            resultado = "rótulo de entidade existente" if (ident, sigla, nome) in rel["rotulos"] else "aprovada"
        else:
            ident, sigla, resultado = decisao.get("id_entidade", ""), decisao["sigla"], "não aplicada"
        registo.append({"data": hoje, "responsavel": responsavel, "nome": nome, "sigla": sigla,
                        "id_entidade": ident, "resultado": resultado,
                        "documentos": decisao.get("documentos", "")})
    _escrever_csv(pasta / "decisoes_siglas.csv", CAMPOS_REGISTO, registo, acrescentar=True)
    pendentes = ficheiro_pendentes(workspace)
    if pendentes.is_file():
        restantes = [linha for linha in ler_pendentes(workspace) if linha["nome"] not in aplicadas]
        if restantes:
            _escrever_csv(pendentes, CAMPOS_PENDENTES, restantes)
        else:
            pendentes.unlink()
    return rel

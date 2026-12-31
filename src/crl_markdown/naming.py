"""Nomeação e cópia verificadas, com um único motor para os dois esquemas RNC."""

import copy
import csv
import errno
import json
import os
import shutil
import tempfile
from io import StringIO
from pathlib import Path

from . import ambito, metadados, nomeacao, tipologias, variaveis_maxqda
from .caminhos import display, longpath
from .pipeline import atomic_write
from .recolha import Registo, sha256_ficheiro

key = nomeacao.chave_entidade
load_siglas = nomeacao.carregar_siglas
ASSIGNED = nomeacao.ESTADOS_COM_NOME


def make_name(entry, table, scopes, *, scheme=nomeacao.ESQUEMA_POR_OMISSAO):
    """Nome sem efeitos laterais; siglas e relações incertas ficam pendentes."""
    name, warnings = nomeacao.nome_documento(entry, tabela=table,
                                           vocabulario_ambito=scopes, scheme=scheme)
    blocking = nomeacao.avisos_bloqueantes(warnings)
    if blocking:
        raise ValueError("Sigla ou metadados por confirmar: " + "; ".join(blocking))
    scope = nomeacao.ambito_documento(entry, scopes)[0]
    return name, scope


def _catalogs(registry, root):
    """Validar todos os catálogos antes de copiar um PDF ou alterar o registo."""
    catalogs = {}
    for year in sorted({entry["ano"] for entry in registry.entradas.values()}):
        path = longpath(Path(root) / f"0_gestao/catalogo/catalogo_irct_{year}.csv")
        rows, fields = {}, []
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle, delimiter=";")
                fields = reader.fieldnames or []
                if "chave" not in fields:
                    raise ValueError("Catálogo anterior sem chave estável; conserve-o e peça revisão ao apoio.")
                for row in reader:
                    if not row.get("chave") or row["chave"] in rows or None in row:
                        raise ValueError("Catálogo anterior com chave vazia, repetida ou linha inválida; reveja-o antes da nomeação.")
                    rows[row["chave"]] = row
        catalogs[year] = (path, fields, rows)
    return catalogs


def _csv(rows, fields=None):
    fields = list(dict.fromkeys([*(fields or []), *(field for row in rows for field in row)]))
    text = StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=fields, delimiter=";", lineterminator="\n")
    writer.writeheader()
    writer.writerows({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value
                     for key, value in row.items()} for row in rows)
    return text.getvalue()


def _copy_verified(source, destination, digest):
    # Forma estendida só para as operações em disco: a pasta sincronizada do
    # SharePoint já é longa e o nome temporário acrescenta cerca de 20 caracteres.
    source, destination = longpath(source), longpath(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, path = tempfile.mkstemp(prefix="." + destination.name + ".", suffix=".part",
                                dir=destination.parent)
    os.close(fd)
    temporary = Path(path)
    try:
        shutil.copyfile(source, temporary)
        if sha256_ficheiro(temporary) != digest:
            raise OSError("Falha na cópia do PDF; conteúdo diferente do registo de recolha.")
        try:
            # Instalação atómica sem substituir uma criação concorrente.
            os.link(temporary, destination)
        except FileExistsError:
            if not destination.is_file() or sha256_ficheiro(destination) != digest:
                raise ValueError("Já existe outro PDF com este nome; não substituir.")
        except OSError as error:
            if error.errno not in {errno.EXDEV, errno.EOPNOTSUPP, errno.EPERM, errno.ENOSYS,
                                   # O Windows responde assim numa partilha sem hard links.
                                   errno.EINVAL, errno.EACCES}:
                raise
            # Algumas partilhas não suportam hard links. A criação exclusiva
            # conserva a proteção contra substituição e apaga uma cópia incompleta.
            owned = False
            try:
                with destination.open("xb") as handle:
                    owned = True
                    with temporary.open("rb") as original:
                        shutil.copyfileobj(original, handle)
                    handle.flush()
                    os.fsync(handle.fileno())
                if sha256_ficheiro(destination) != digest:
                    raise OSError("Falha na cópia do PDF para a partilha; conteúdo diferente.")
            except FileExistsError:
                if not destination.is_file() or sha256_ficheiro(destination) != digest:
                    raise ValueError("Já existe outro PDF com este nome; não substituir.")
            except BaseException:
                if owned:
                    destination.unlink(missing_ok=True)
                raise
    finally:
        temporary.unlink(missing_ok=True)


def execute_records(registry, root, table, scopes=None, *, apply=False, scheme=nomeacao.ESQUEMA_POR_OMISSAO,
                    families=None, workspace=True, accept_warnings=False, named_root=None,
                    progress_event=None, export_only=False, sources=None):
    """Pré-verifica o lote; a simulação não altera identidades nem o registo.

    `export_only` corre a mesma verificação de todo o registo, sem copiar nem
    escrever nada além do XLSX de variáveis MAXQDA, e devolve `(caminhos,
    resultado)` do gerador. É a única forma de produzir esse XLSX: a nomeação
    aplicada e `crl-md maxqda-variables` consultam assim a mesma decisão.

    `sources` guarda os ficheiros de onde vieram `table` e `scopes` (`siglas`,
    `ambitos`), para que o comando de recuperação os repita."""
    if export_only:
        apply, families, progress_event = False, None, None
    if scheme not in nomeacao.ESQUEMAS:
        raise ValueError("Esquema desconhecido; use crl2026, adr0022 ou v4.")
    if scopes is None:
        scopes = ambito.vocabulario_por_omissao()
    catalogs = _catalogs(registry, root) if workspace else {}
    entries = copy.deepcopy(list(registry.entradas.values()))
    rules_path = Path(root) / "0_gestao/vocabularios/tipologias_documentais.json"
    rules_path = longpath(rules_path)
    rules = tipologias.carregar(rules_path) if workspace and rules_path.is_file() else None
    nomeacao.resolver_convencoes_base(entries, rules)
    prepared = {entry["chave"]: entry for entry in entries}
    results, plans = [], []
    from .progress import track
    for entry in track(entries, progress_event, stage="planning_names",
                       label="A conferir os nomes e o catálogo", unit="registos"):
        family = nomeacao._familia(entry)
        if families is not None and family not in families:
            continue
        if not workspace and (entry.get("descarga") or {}).get("estado") not in nomeacao.ESTADOS_COM_FICHEIRO:
            continue
        previous = entry.get("nomeacao") or {}
        result = {"chave": entry["chave"], "estado": "por_confirmar", "nome": "",
                  "motivo": "", "sha256": "", "ambito_origem": "", "avisos": []}
        results.append(result)
        if family in nomeacao.FAMILIAS_SO_METADADO:
            result["estado"] = "metadado"
            continue
        try:
            name, warnings = nomeacao.nome_documento(entry, tabela=table,
                                                     vocabulario_ambito=scopes, scheme=scheme)
            scope, origin, _ = nomeacao.ambito_documento(entry, scopes)
            result.update(nome=name, ambito_origem=origin, avisos=warnings)
            old_name = previous.get("nome") or previous.get("doc_id")
            assigned = previous.get("estado") in ASSIGNED and old_name
            if assigned and old_name != name:
                if nomeacao.esquema_do_nome(old_name) != nomeacao.esquema_do_nome(name):
                    # Nome atribuído noutro esquema: conserva-se até à renomeação única
                    # com tabela de correspondência (README de organização, secção 10).
                    result["nome_proposto"] = name
                    warnings.append(nomeacao.informacao(
                        f"nome atribuído noutro esquema conservado ({old_name}); "
                        f"no esquema {scheme} seria {name}"))
                    name = old_name
                    result["nome"] = name
                elif old_name.rsplit("_", 1)[0] == name.rsplit("_", 1)[0]:
                    result["nome_proposto"] = name
                    warnings.append(nomeacao.informacao(f"rótulos atualizados propõem {name}; "
                                                        f"nome atribuído {old_name} conservado"))
                    name = old_name
                    result["nome"] = name
                else:
                    if not workspace:
                        result["estado"] = "conflito"
                    raise ValueError(f"Nome já atribuído {old_name} difere da proposta; preserve o nome e reveja o conflito.")
            source = longpath(Path((entry.get("descarga") or {}).get("caminho") or ""))
            digest = (entry.get("descarga") or {}).get("sha256")
            if not source.is_file() and assigned:
                source = longpath(Path(previous.get("caminho") or ""))
            if not source.is_file():
                raise FileNotFoundError("PDF ainda não recolhido: " + entry.get("ficheiro", ""))
            if not digest or sha256_ficheiro(source) != digest:
                raise ValueError("Hash do PDF diferente do registo de recolha; não copiar.")
            folder = Path(root)
            if workspace:
                folder = Path(named_root) if named_root else folder / "1_fontes/irct"
            else:
                folder = folder / f"bte_{entry['ano']}"
            folder /= nomeacao.PASTA_FAMILIA[family]
            if family in nomeacao.FAMILIAS_COM_AMBITO and scheme != "crl2026":
                folder /= scope  # crl2026: pastas planas; o âmbito está no nome
            destination = folder / (name + ".pdf")
            if assigned and previous.get("caminho"):
                # Preservar também a localização atribuída; nunca migrar silenciosamente.
                destination = Path(previous["caminho"])
                if destination.name != name + ".pdf":
                    raise ValueError(f"O PDF nomeado ({destination.name}) não tem o nome atribuído {name}.pdf.")
            existing = longpath(destination)  # o destino na pasta sincronizada pode ser longo
            if export_only and assigned and not existing.is_file():
                # Exportar é declarar que o PDF com este nome já existe; não há cópia que o reponha.
                raise FileNotFoundError(f"PDF nomeado em falta: {display(destination)}")
            if existing.exists() and (not existing.is_file() or sha256_ficheiro(existing) != digest):
                raise ValueError("Já existe outro PDF com este nome; não substituir.")
            result["sha256"] = digest
            blocking = nomeacao.avisos_bloqueantes(warnings)
            if blocking and not accept_warnings and not assigned:
                result["motivo"] = "; ".join(blocking)
                continue
            result["estado"] = "nomeado" if assigned else "proposto"
            plans.append((entry, result, source, destination, digest, scope))
        except (ValueError, OSError) as error:
            result["motivo"] = str(error)
    # O nome do ficheiro é o nome do documento no MAXQDA: tem de ser único no lote,
    # mesmo em pastas de família diferentes e mesmo quando o conteúdo é igual.
    names = {}
    for entry, _, _, destination, digest, _ in plans:
        names.setdefault(destination.name.casefold(), []).append((entry["chave"], digest))
    for entry, result, source, destination, digest, scope in track(
            plans, progress_event, stage="applying_names", label="A organizar os PDFs nomeados", unit="PDFs"):
        holders = names[destination.name.casefold()]
        if len({digest for _, digest in holders}) > 1:
            result.update(estado="por_confirmar", motivo="Dois PDFs diferentes têm o mesmo nome no lote; reveja o índice.")
            continue
        if len(holders) > 1:
            others = ", ".join(key for key, _ in holders if key != entry["chave"])
            result.update(estado="por_confirmar",
                          motivo=f"O mesmo nome foi atribuído a outro documento do registo ({others}); reveja o índice.")
            continue
        if not apply:
            continue
        try:
            target = longpath(destination)
            existing = target.exists()
            if existing:
                if not target.is_file() or sha256_ficheiro(target) != digest:
                    raise ValueError("Já existe outro PDF com este nome; não substituir.")
            else:
                _copy_verified(source, destination, digest)
            result["estado"] = "ja_existente" if existing and not workspace else "nomeado"
            named = {**(entry.get("nomeacao") or {}), "nome": result["nome"],
                     "doc_id": result["nome"], "estado": result["estado"],
                     "caminho": str(destination), "sha256": digest, "ambito": scope,
                     "ambito_origem": result["ambito_origem"], "avisos": result["avisos"],
                     "esquema": scheme}
            original = registry.entradas[entry["chave"]]
            original["nomeacao"] = named
            for field in ("cod_irct_base", "cod_irct_base_origem", "cod_irct_base_por_resolver",
                          "outorgantes", "outorgantes_origem", "portaria_dr", "portaria_dr_origem",
                          "data_publicacao_dr"):
                if field in entry:
                    original[field] = entry[field]
            for field in tipologias.CAMPOS:
                if field in entry:
                    original[field] = entry[field]
        except (ValueError, OSError) as error:
            result.update(estado="por_confirmar", motivo=str(error))
    if apply:
        registry.guardar()
        if workspace:
            atomic_write(Path(root) / "0_gestao/catalogo/relacoes_documentais.json", json.dumps(
                {"versao_tipologias": (rules or tipologias.carregar())["versao"],
                 "documentos": [{"chave": e["chave"], "processo_irct": e.get("processo_irct", ""),
                                  "relacoes": e.get("relacoes_documentais", [])} for e in entries
                                 if e.get("relacoes_documentais")]}, ensure_ascii=False, indent=2) + "\n")
    if export_only:
        return variaveis_maxqda.gerar_na_pasta(root, prepared, registry.entradas, results)
    if workspace:
        atomic_write(Path(root) / "0_gestao/catalogo/nomeacao.csv", _csv([
            {**{field: value for field, value in result.items() if field != "avisos"},
             "informacoes": "; ".join(result["avisos"])} for result in results]))
        assigned_names = {entry["chave"]: (entry.get("nomeacao") or {}).get("nome", "")
                          for entry in registry.entradas.values()
                          if (entry.get("nomeacao") or {}).get("estado") in ASSIGNED}
        versions = nomeacao.versoes_do_lote(entries, assigned_names, scopes)
        metadata_rows = []
        for entry in registry.entradas.values():
            assigned = entry.get("nomeacao") or {}
            if assigned.get("estado") in ASSIGNED and assigned.get("nome") and entry["chave"] in prepared:
                metadata_rows.append(metadados.linha(prepared[entry["chave"]], assigned["nome"],
                                                     assigned.get("ambito", ""),
                                                     versions.get(entry["chave"], "")))
        if metadata_rows:
            metadados.escrever(Path(root) / metadados.FICHEIRO, metadata_rows)
        by_key = {result["chave"]: result for result in results}
        for year, (catalog, fields, old) in catalogs.items():
            rows = []
            for entry in registry.entradas.values():
                if entry["ano"] != year or entry["chave"] not in by_key:
                    continue
                result = by_key[entry["chave"]]
                view = prepared[entry["chave"]]
                row = {**old.pop(entry["chave"], {}), **{field: entry.get(field, "") for field in (
                    "chave", "ano", "num_bte", "id_dgert", "tipo", "familia", "titulo",
                    "cod_irct", "cod_irct_base", "cod_irct_base_origem", "outorgantes", "outorgantes_origem",
                    "portaria_dr", "portaria_dr_origem", "data_publicacao_dr", "em_vigor", "altera",
                    "alterado_por", "url", "indice", "folha", "posicao")}}
                row.update({field: view.get(field, "") for field in tipologias.CAMPOS})
                assigned = entry.get("nomeacao") or {}
                stable = assigned.get("estado") in ASSIGNED
                row.update(nome_canonico=(assigned.get("nome") or assigned.get("doc_id")) if stable else result["nome"],
                           estado_nomeacao=assigned["estado"] if stable else result["estado"],
                           estado_proposta=result["estado"], motivo=result["motivo"],
                           sha256=assigned.get("sha256", "") if stable else result["sha256"],
                           ambito_origem=assigned.get("ambito_origem", result["ambito_origem"]) if stable else result["ambito_origem"],
                           versao=versions.get(entry["chave"], ""))
                row.setdefault("observacoes_equipa", "")
                rows.append(row)
            rows.extend(old.values())
            if rows:
                atomic_write(catalog, _csv(rows, fields))
    if workspace and apply:
        # Depois do catálogo: um XLSX aberto no Excel não deixa o catálogo por escrever.
        # Também com o lote todo pendente: a folha Revisao diz porquê.
        # Verificação de todo o registo, e não só das famílias deste lote.
        try:
            execute_records(registry, root, table, scopes, scheme=scheme, named_root=named_root,
                            export_only=True)
        except OSError as error:
            command = _recovery_command(root, registry.caminho, scheme, sources or {})
            raise OSError(
                f"Nomeação, registo e catálogo guardados, mas o XLSX de variáveis MAXQDA não foi "
                f"escrito ({error}). Feche o ficheiro no Excel e corra: {command}") from error
    return results


def _recovery_command(root, registry_path, scheme, sources):
    """`crl-md maxqda-variables` com a mesma configuração desta nomeação.

    Cada opção sai quando difere do que o comando usa por omissão, para que a
    regeneração tome a mesma decisão que a nomeação teria exportado."""
    root = Path(root)
    options = (("--registo", registry_path, root / "0_gestao/catalogo/registo_bte.jsonl"),
               ("--siglas", sources.get("siglas"), root / "0_gestao/vocabularios/siglas.csv"),
               ("--ambitos", sources.get("ambitos"), root / "0_gestao/vocabularios/empregadores_ambito.csv"))
    command = f'crl-md maxqda-variables --workspace "{display(root)}"'
    for option, value, default in options:
        if value is not None and Path(value) != default:
            command += f' {option} "{display(value)}"'
    if scheme != nomeacao.ESQUEMA_POR_OMISSAO:
        command += f" --esquema {scheme}"
    return command


def _inputs(registry, siglas, scopes_path):
    # Caminhos estendidos também na leitura: a pasta sincronizada do SharePoint é
    # longa e a nomeação tem de chegar à escrita do XLSX de variáveis.
    records = Registo.carregar(longpath(Path(registry)))
    if not records.entradas:
        raise ValueError("Registo vazio ou inexistente. Faça primeiro a recolha a partir dos índices.")
    scopes = None
    if scopes_path is not None:
        with longpath(Path(scopes_path)).open(encoding="utf-8-sig", newline="") as handle:
            scopes = {key(row["nome"]): row["ambito"] for row in csv.DictReader(handle, delimiter=";")}
    return records, nomeacao.tabela_de_siglas(equipa=longpath(Path(siglas))), scopes


def export_maxqda(registry, root, siglas, scopes_path=None, *, scheme=nomeacao.ESQUEMA_POR_OMISSAO,
                  named_root=None):
    """Regenera o XLSX de variáveis MAXQDA com a verificação da nomeação, sem copiar."""
    records, table, scopes = _inputs(registry, siglas, scopes_path)
    return execute_records(records, root, table, scopes, scheme=scheme, named_root=named_root,
                           export_only=True)


def name_records(registry, root, siglas, scopes_path=None, *, apply=False, scheme=nomeacao.ESQUEMA_POR_OMISSAO,
                 families=None, named_root=None, progress_event=None):
    records, table, scopes = _inputs(registry, siglas, scopes_path)
    return execute_records(records, root, table, scopes, apply=apply,
                           scheme=scheme, families=families, named_root=named_root,
                           progress_event=progress_event,
                           sources={"siglas": siglas, "ambitos": scopes_path})


def resumo_pendentes(results) -> list[str]:
    """Linhas do fim da organização para os documentos que ficaram por nomear (issue #79).

    Os documentos à espera de uma sigla têm nome próprio, «Por siglas pendentes», distinto
    do «Bloqueado por erros» da conferência, e remetem para a ação que os desbloqueia.
    """
    linhas, por_siglas = [], 0
    for row in results:
        if row.get("estado") != "por_confirmar":
            continue
        if "sigla" in row.get("motivo", "").lower():
            por_siglas += 1
            linhas.append(f"Por siglas pendentes {row['chave']}: {row['motivo']}")
        else:
            linhas.append(f"Por confirmar {row['chave']}: {row['motivo']}")
    if por_siglas:
        linhas.append(f"{por_siglas} documento(s) por siglas pendentes: use «Aprovar siglas "
                      "pendentes…», nesta janela; as decisões aplicam-se e a organização continua.")
    return linhas

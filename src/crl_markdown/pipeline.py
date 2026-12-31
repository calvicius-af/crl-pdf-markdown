"""Conversão local com Docling e saídas Markdown auditáveis."""

import difflib
import faulthandler
import hashlib
import json
import os
import sys
import tempfile
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from . import models
from .audit import abrir_duas_copias, audit_pdf
from .caminhos import display, longpath, replace_file
from .document import escape_text, plain_markdown, prepare
from .isolamento import ConversorIsolado, FalhaArranque
from .legacy import completude
from .policies import fingerprint, informative, model_fingerprint, policy, profile_context
from .quality import lint, parser
from .report import new_manifest, pending_documents, pending_reason, write_reports


@dataclass(frozen=True)
class Options:
    ocr: bool = False
    models: Path | None = None
    offline: bool = False
    timeout: float = 900


OFFLINE_KEYS = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")
# Valores do ambiente ao arrancar, para que o modo offline de uma corrida não
# fique ativo nas seguintes da mesma sessão da interface.
INITIAL_OFFLINE_ENV = {key: os.environ.get(key) for key in OFFLINE_KEYS}


def apply_offline(offline: bool):
    """Ativa ou repõe o modo offline do Hugging Face para esta corrida."""
    for key in OFFLINE_KEYS:
        initial = INITIAL_OFFLINE_ENV[key]
        if offline:
            os.environ[key] = "1"
        elif initial is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = initial
    # A interface pode ter importado huggingface numa corrida anterior.
    constants = sys.modules.get("huggingface_hub.constants")
    if constants is not None:
        initial = (INITIAL_OFFLINE_ENV["HF_HUB_OFFLINE"] or "").upper()
        constants.HF_HUB_OFFLINE = offline or initial in {"1", "ON", "YES", "TRUE"}


def check_models(options: Options):
    """Recusa à partida o que falharia em cada documento por falta de modelos."""
    if options.models and (options.models / models.MANIFEST).is_file():
        problems = models.verify(options.models)
        if problems:
            shown = "; ".join(problems[:3]) + ("; …" if len(problems) > 3 else "")
            raise ValueError(
                f"Os modelos em {options.models} não correspondem ao manifesto ({shown}). "
                "Copiar de novo a pasta preparada com `crl-md models download`."
            )
    if not options.ocr:
        return
    if options.models and not models.has_ocr_models(options.models):
        raise ValueError(
            f"OCR pedido, mas {options.models} não tem os modelos do OCR "
            f"({models.OCR_FOLDER}). Prepará-los com `crl-md models download`."
        )
    if options.offline and not options.models:
        raise ValueError(
            "OCR em modo offline requer a pasta de modelos (--models), preparada com "
            "`crl-md models download`; sem ela, o OCR iria buscar os modelos à rede."
        )


def validate_options(options: Options):
    """O que se pode recusar antes de carregar o Docling."""
    if options.timeout <= 0:
        raise ValueError("O tempo máximo deve ser positivo.")
    if options.models and not options.models.is_dir():
        raise ValueError(f"Pasta de modelos inexistente: {options.models}")
    check_models(options)


def make_converter(options: Options):
    validate_options(options)
    apply_offline(options.offline)
    from docling.datamodel.backend_options import ThreadedDoclingParseBackendOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TableFormerMode
    from docling.document_converter import DocumentConverter, PdfFormatOption

    pipeline = PdfPipelineOptions(
        do_ocr=options.ocr,
        do_table_structure=True,
        enable_remote_services=False,
        allow_external_plugins=False,
        document_timeout=options.timeout,
        artifacts_path=options.models,
    )
    if options.ocr:
        pipeline.ocr_options = models.ocr_options()
    pipeline.table_structure_options.mode = TableFormerMode.ACCURATE
    pipeline.table_structure_options.do_cell_matching = True
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(
            pipeline_options=pipeline,
            # Mitigação a validar em Windows: limitar os leitores nativos após
            # quedas observadas no parser; não reduz as threads dos modelos.
            backend_options=ThreadedDoclingParseBackendOptions(parser_threads=1),
        )},
    )


def _options_record(options) -> dict:
    """Opções para os relatórios, com os caminhos sempre na forma simples."""
    record = {**asdict(options), "models": str(options.models) if options.models else None}
    return {k: display(v) if isinstance(v, str) else v for k, v in record.items()}


def discover(source: Path) -> list[tuple[Path, Path]]:
    if source.is_file() and source.suffix.lower() == ".pdf":
        return [(source, Path(source.stem + ".md"))]
    if source.is_dir():
        files = sorted(p for p in source.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")
        return [(p, p.relative_to(source).with_suffix(".md")) for p in files]
    raise ValueError("A entrada deve ser um PDF ou uma pasta de PDFs.")


def atomic_write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        replace_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


# Nome fixo dos ficheiros dentro de uma correção (ADR-0026): o nome real do
# documento está no revision.json e no apontador da versão ativa.
PUBLICATION_NAME = "doc"


def audit_paths(target: Path, audit_dir: Path | None = None) -> tuple[Path, Path]:
    """Exportação Docling e relatório de qualidade de um documento."""
    folder = audit_dir if audit_dir is not None else target.parent / "_auditoria"
    return folder / (target.stem + ".docling.md"), folder / (target.stem + ".qualidade.json")


def previous_report(pdf: Path, target: Path, audit_dir: Path | None = None) -> dict | None:
    """O relatório de uma conversão anterior completa do mesmo PDF, se existir.

    O Markdown final é o último ficheiro escrito; com ele e o relatório, e o
    mesmo SHA-256 do PDF, a conversão terminou e pode ser reaproveitada.
    """
    _raw, report_target = audit_paths(target, audit_dir)
    if not (target.is_file() and report_target.is_file()):
        return None
    try:
        report = json.loads(report_target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(report, dict) or report.get("quality_status") not in {"passed", "review", "blocked"}:
        return None
    artifacts = [(pdf, "source_sha256"), (target, "markdown_sha256"),
                 (_raw.with_suffix(".json"), "docling_document_sha256")]
    if report.get("raw_markdown_sha256"):
        artifacts.append((_raw, "raw_markdown_sha256"))
    try:
        if any(not p.is_file() or report.get(key) != models._sha256(p)
               for p, key in artifacts):
            return None
    except OSError:
        return None
    return report


def adopt_previous_report(pdf: Path, target: Path, audit_dir: Path) -> dict | None:
    """Reaproveita uma conversão anterior, incluindo as do formato antigo.

    Até aqui, a auditoria de cada documento ficava em `_auditoria` ao lado do
    Markdown. Uma conversão completa nesse formato é reaproveitada e os seus
    ficheiros passam para `audit_dir`; a pasta antiga sai se ficar vazia.
    """
    report = previous_report(pdf, target, audit_dir)
    if report is not None:
        return report
    legacy = target.parent / "_auditoria"
    report = previous_report(pdf, target, legacy)
    if report is None:
        return None
    audit_dir.mkdir(parents=True, exist_ok=True)
    for suffix in (".docling.md", ".docling.json", ".qualidade.json", ".qualidade.md"):
        old = legacy / (target.stem + suffix)
        if old.is_file():
            old.replace(audit_dir / old.name)
    if not any(legacy.iterdir()):
        legacy.rmdir()
    return report


def check_output_paths(target: Path, audit_dir: Path | None, *, overwrite=False):
    raw_target, report_target = audit_paths(target, audit_dir)
    if not overwrite and any(
        p.exists()
        for p in (
            target,
            raw_target,
            report_target,
            raw_target.with_suffix(".json"),
            report_target.with_suffix(".md"),
        )
    ):
        raise FileExistsError(f"Saída já existente: {target}; usar --overwrite para substituir.")


def pages_read_by_ocr(options) -> set[int]:
    """Páginas cujo texto veio de OCR dirigido, seguindo as reextrações encadeadas."""
    if not isinstance(options, dict) or not options.get("selected_pages"):
        return set()
    selected = set(options["selected_pages"])
    earlier = pages_read_by_ocr(options.get("parent_options")) - selected
    return earlier | selected if options.get("force_full_page_ocr") else earlier


def titulo_do_documento(markdown: str) -> str:
    """Primeiras linhas do documento, antes do primeiro cabeçalho estrutural."""
    from .legacy.sanidade import _linhas_do_titulo

    texto = "\n".join(linha.lstrip("#").strip() for linha in markdown.splitlines())
    return " ".join(_linhas_do_titulo(texto))


def convert_pdf(
    pdf: Path,
    target: Path,
    converter,
    options: Options,
    overwrite: bool = False,
    *,
    audit_dir: Path | None = None,
    markdown_override: str | None = None,
    generated_headings_override=None,
    logical_name=None,
) -> dict:
    raw_target, report_target = audit_paths(target, audit_dir)
    check_output_paths(target, audit_dir, overwrite=overwrite)
    source_digest = models._sha256(pdf)
    result = converter.convert(pdf)
    status = getattr(result.status, "value", str(result.status))
    if status != "success":
        raise RuntimeError(f"Conversão incompleta ({status}): {pdf.name}")
    raw = result.document.export_to_markdown(image_placeholder="<!-- image -->")
    doc_id = logical_name or pdf.stem
    subtype, profile_origin = profile_context(pdf.with_name(doc_id + pdf.suffix),
                                              titulo=titulo_do_documento(raw))
    reference = None
    reference_words = []
    try:
        plumber_referencia, plumber_auditoria = abrir_duas_copias(pdf)
    except Exception:
        plumber_referencia = plumber_auditoria = None  # cada passo abre o PDF e reporta a falha
    try:
        reference = completude.ler_referencia(pdf, plumber_referencia)
        cleaned = completude._juntar_paginas(
            [completude.sem_mobiliario(completude._normalizar(page))[0] for page in reference[0]]
        )
        reference_words = completude.palavras("\n".join(cleaned))
    except Exception:
        # A auditoria reportará a indisponibilidade; não inventar reparações.
        pass
    finally:
        if plumber_referencia is not None:
            plumber_referencia.close()  # já não serve; não fica em memória até ao fim
    try:
        from .table_repair import recover_fractions, recover_tables
        try:
            table_repairs = recover_tables(pdf, result.document, plumber_auditoria)
        except Exception:
            table_repairs = {}  # Conservar a extração e os seus bloqueios se não houver prova auxiliar.
        try:
            fractions = recover_fractions(pdf, result.document, plumber_auditoria)
        except Exception:
            fractions = None
        prepared = prepare(result.document, doc_id, subtype=subtype, reference_words=reference_words,
                           table_repairs=table_repairs, fractions=fractions)
        markdown = prepared.markdown
        if markdown_override is not None:
            from .quality import normalize
            from .revisions import correction_structure
            markdown = normalize(markdown_override)
            prepared.generated_headings = list(generated_headings_override or ())
            prepared.structure, prepared.structured_text = correction_structure(
                markdown, prepared.generated_headings, doc_id, subtype)
            prepared.tables = sum(t.type == 'table_open' for t in parser().parse(markdown))
            prepared.findings = [f for f in prepared.findings if f.rule != 'RENDER_CONTENT'
                                 # Uma fórmula já reescrita à mão deixa de estar por conferir.
                                 and not (f.rule == 'FORMULA' and escape_text(prepared.formulas.get(f.node, ''))
                                          not in markdown)]
            prepared.transformations.append({'stage': 'correcao_humana',
                'reason': 'Versão editada separadamente; nova auditoria de conteúdo e estrutura.'})
        title_added = not any(
            token.type == "heading_open" and token.tag == "h1" for token in parser().parse(markdown)
        )
        if title_added:
            title = doc_id.replace("_", " ")
            # Nome de ficheiro usado como texto, sem permitir sintaxe Markdown.
            for char in "\\`*_{}[]<>()#!|":
                title = title.replace(char, "\\" + char)
            heading = "# " + title.replace("\n", " ").replace("\r", " ")
            markdown = heading + "\n\n" + markdown
            prepared.generated_headings.append(heading)
        findings = lint(markdown) + prepared.findings
        audit, audit_findings, diagnostic = audit_pdf(
            pdf,
            plain_markdown(markdown, prepared.generated_headings),
            prepared.structure,
            prepared.structured_text,
            prepared.tables,
            reference=reference,
            docling_document=result.document,
            plumber_document=plumber_auditoria,
            ocr_pages=pages_read_by_ocr(getattr(converter, 'extraction_options', None)),
            formulas=list(prepared.formulas.values()),
            reread=prepared.reread,
        )
    finally:
        if plumber_auditoria is not None:
            plumber_auditoria.close()  # também quando a conversão falha a meio
    findings.extend(audit_findings)
    findings = informative(findings)
    state = "rever" if any(f.severity != "info" for f in findings) else "sem_alertas_automaticos"
    document_json = json.dumps(result.document.export_to_dict(), ensure_ascii=False) + "\n"
    report = {
        "source": display(pdf.resolve()),
        "document_profile": subtype,
        "profile_origin": profile_origin,
        "audit_policy_version": policy()['versao'],
        "pipeline_fingerprint": fingerprint(),
        "model_manifest_sha256": model_fingerprint(options.models),
        "output": display(target.resolve()),
        "source_sha256": source_digest,
        "markdown_sha256": hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
        "raw_markdown_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        "docling_version": getattr(converter, "docling_version", None) or version("docling"),
        "docling_document_sha256": hashlib.sha256(document_json.encode("utf-8")).hexdigest(),
        "cached_extraction": hasattr(converter, "extraction_options"),
        "options": getattr(converter, "extraction_options", None)
        or _options_record(options),
        "state": state,
        "quality_status": "blocked"
        if any(f.severity == "error" for f in findings)
        else "review"
        if state == "rever"
        else "passed",
        "pages": len(result.document.pages),
        "tables": len(result.document.tables),
        "title_from_filename": title_added,
        "generated_headings": prepared.generated_headings,
        "transformations": prepared.transformations,
        "rendering_diff": "".join(difflib.unified_diff(raw.splitlines(keepends=True),
            markdown.splitlines(keepends=True), fromfile="Docling bruto", tofile="Markdown final")),
        "structure_nodes": prepared.structure["nos"],
        "structure_offsets_reference": "structured_text, não são posições no Markdown",
        "structured_text": prepared.structured_text,
        "structure": {
            "clauses": sum(n["tipo"] == "clausula" for n in prepared.structure["nos"]),
            "articles": sum(n["tipo"] == "artigo" for n in prepared.structure["nos"]),
            "annexes": sum(n["tipo"] == "anexo" for n in prepared.structure["nos"]),
            "preambles": sum(n["tipo"] == "preambulo" for n in prepared.structure["nos"]),
            "reordered_by_geometry": prepared.reordered,
            "labels": [
                n["rotulo"]
                for n in prepared.structure["nos"]
                if n["tipo"] in {"clausula", "artigo", "anexo", "capitulo", "seccao"}
            ],
        },
        "completeness": audit,
        "findings": [finding.to_dict() for finding in findings],
    }
    if models._sha256(pdf) != source_digest:
        raise ValueError('O PDF mudou durante a conversão/auditoria. Repita com a fonte estável.')
    atomic_write(raw_target, raw)
    atomic_write(report_target, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    atomic_write(report_target.with_suffix(".md"), diagnostic)
    atomic_write(
        raw_target.with_suffix(".json"),
        document_json,
    )
    atomic_write(target, markdown)
    return report


def _run(
    source: Path,
    output: Path,
    options: Options,
    *,
    overwrite=False,
    progress=print,
    converter=None,
    converter_factory=None,
    entries_override=None,
    relative_sources=None,
    report_provider=None,
    provenance=None,
    publication=False,
) -> list[dict]:
    """Converte um PDF ou uma pasta de PDFs.

    Sem `converter`, o Docling corre num processo separado (`isolamento.py`),
    criado com `converter_factory` (por omissão `make_converter`): uma falha
    nativa leva esse processo, não a corrida. Com `converter`, a conversão
    corre neste processo, como nos testes e na reaplicação de uma cache.
    """
    entries = discover(source) if entries_override is None else entries_override
    if not entries:
        raise ValueError("Não foram encontrados PDFs.")
    if publication and (relative_sources is None or len(entries) != 1
                        or entries[0][1] != Path(PUBLICATION_NAME + '.md')):
        raise ValueError('Uma publicação de correção tem um único documento com nome fixo.')
    if relative_sources is not None and (
            len(relative_sources) != len(entries)
            or any(Path(name).is_absolute() or '..' in Path(name).parts
                   or (Path(name).with_suffix('.md') != relative and not publication)
                   for name, (_, relative) in zip(relative_sources, entries))):
        raise ValueError('As identidades documentais não correspondem às saídas da seleção.')
    # Detecta colisões também em volumes Windows/macOS que ignoram maiúsculas.
    names = [str(relative).casefold() for _, relative in entries]
    if len(names) != len(set(names)):
        raise ValueError("PDFs com nomes que colidem na saída Markdown.")
    if any("_auditoria" in relative.parts for _, relative in entries):
        raise ValueError("O nome _auditoria está reservado para os relatórios.")
    from .review_history import archive_legacy_manifest, protect_reviewed_outputs
    protect_reviewed_outputs(output, entries, overwrite=overwrite)
    archive_legacy_manifest(output)
    manifest = new_manifest(
        source,
        output,
        entries,
        {**_options_record(options), "overwrite": overwrite},
        relative_sources=relative_sources,
    )
    if provenance is not None:
        manifest['provenance'] = provenance
    if publication:
        manifest['publication'] = True
    reports = []
    # Os relatórios do lote são escritos já no início e atualizados a cada
    # documento: uma corrida longa interrompida (janela fechada, falta de
    # memória, falha de energia) deixa o diagnóstico do que foi feito.
    manifest["status"] = "em_curso"
    write_reports(manifest, output, atomic_write)
    # Uma falha nativa (numa biblioteca em C, ao ler um PDF) fecha o processo
    # sem exceção Python: a janela desaparece sem mensagem. O registo de
    # progresso diz em que documento ia, e o faulthandler deixa o rasto.
    audit = output / "_auditoria"
    log = open(audit / "progresso.log", "a", encoding="utf-8")  # noqa: SIM115
    native = None
    if not faulthandler.is_enabled():
        native = open(audit / "falha_nativa.log", "a", encoding="utf-8")  # noqa: SIM115
        faulthandler.enable(file=native)
    shown = progress

    def progress(line):
        log.write(f"{datetime.now().isoformat(timespec='seconds')} {line}\n")
        log.flush()
        shown(line)

    progress(f"Corrida {manifest['run_id']}: {len(entries)} PDF de {source}")
    isolated = None
    try:
        if converter is None and report_provider is None:
            validate_options(options)
            # O processo de conversão herda o ambiente: o modo offline tem de
            # estar decidido antes de ele arrancar.
            apply_offline(options.offline)
            isolated = ConversorIsolado(
                options,
                converter_factory or make_converter,
                registo_falhas=audit / "falha_nativa.log",
                aviso=progress,
            )
            manifest["execution_events"] = isolated.events
        for index, (pdf, relative) in enumerate(entries, 1):
            progress(f"[{index}/{len(entries)}] {pdf.name}")
            target = output / relative
            audit_dir = output / "_auditoria" / "documentos" / relative.parent
            try:
                report = None if overwrite or report_provider is not None else adopt_previous_report(pdf, target, audit_dir)
                if report is not None:
                    stored = report.get('options', {})
                    if (report.get('pipeline_fingerprint') != fingerprint()
                            or bool(stored.get('ocr')) != options.ocr
                            or stored.get('models') != (str(options.models) if options.models else None)
                            or report.get('model_manifest_sha256') != model_fingerprint(options.models)
                            or (converter is None and report.get('docling_version') != version('docling'))):
                        raise ValueError('As opções ou regras mudaram. Use Reauditar para reaplicar '
                                         'as regras numa saída nova; mudanças de OCR/modelos '
                                         'exigem nova extração numa pasta nova.')
                    # Retomar uma corrida: o mesmo PDF já foi convertido.
                    report["reused"] = True
                elif report_provider is not None:
                    report = report_provider(pdf, target, audit_dir)
                elif isolated is not None:
                    # Numa publicação o ficheiro chama-se sempre «doc»: o título e o
                    # perfil vêm do nome real do documento.
                    report = isolated.convert_pdf(
                        pdf, target, overwrite, audit_dir,
                        logical_name=(Path(relative_sources[index - 1]).stem if publication else None))
                else:
                    report = convert_pdf(
                        pdf, target, converter, options, overwrite, audit_dir=audit_dir,
                        logical_name=(Path(relative_sources[index - 1]).stem
                                      if relative_sources is not None else None),
                    )
            except Exception as exc:
                if isinstance(exc, FalhaArranque):
                    raise
                from .diagnostics import explain
                report = {
                    "source": display(pdf.resolve()),
                    "state": "falhou",
                    "error": str(exc),
                    "error_type": getattr(exc, "error_type", type(exc).__name__),
                    "recovery": explain(exc),
                    "traceback": getattr(exc, "remote_traceback", "") or "".join(traceback.format_exception(exc)),
                }
            report = {**manifest["documents"][index - 1], **report}
            from .occurrences import record_version
            try:
                record_version(output, report['relative_source'], report)
            except OSError as exc:
                # O histórico de ocorrências é complementar: uma falha aqui fica
                # registada neste documento e não interrompe os restantes.
                report["occurrence_record_error"] = f"{type(exc).__name__}: {exc}"
                progress(f"  Aviso: histórico de ocorrências não gravado ({exc})")
            manifest["documents"][index - 1] = report
            reports.append(report)
            progress(
                f"  {report['state']}"
                + (" (já convertido, reaproveitado)" if report.get("reused") else "")
                + (f": {report['error']}" if "error" in report else "")
            )
            try:
                write_reports(manifest, output, atomic_write)
            except PermissionError as exc:
                # O resumo é refeito a cada documento e no fim: um ficheiro
                # preso agora não justifica deixar documentos por converter.
                progress(f"  Aviso: relatório do lote não atualizado agora ({exc})")
        manifest["status"] = "concluida"
    except BaseException as exc:
        manifest["status"] = "interrompida"
        from .diagnostics import explain
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        manifest["recovery"] = explain(exc)
        manifest["traceback"] = getattr(exc, "remote_traceback", "") or "".join(traceback.format_exception(exc))
        raise
    finally:
        if isolated is not None:
            isolated.fechar()
        try:
            report_path = write_reports(manifest, output, atomic_write)
            pending = pending_documents(manifest)
            if pending:
                progress(f"Documentos sem Markdown nesta corrida: {len(pending)}")
                for record in pending:
                    progress(f"  - {record['relative_source']}: {pending_reason(record)}")
            progress(f"Relatório consolidado: {display(report_path.resolve())}")
        finally:
            log.close()
            if native is not None:
                faulthandler.disable()
                native.close()
                if (audit / "falha_nativa.log").stat().st_size == 0:
                    (audit / "falha_nativa.log").unlink()
    return reports


def run(source: Path, output: Path, options: Options, **kwargs) -> list[dict]:
    from .locking import exclusive

    # Raiz com prefixo estendido no Windows: todos os caminhos derivados
    # (ocorrências, correções, documentos) ficam livres do limite de 260.
    output = longpath(output)
    with exclusive(output / "_auditoria" / ".operacao.lock"):
        from .review_exchange import ensure_complete_imports
        ensure_complete_imports(output)
        return _run(source, output, options, **kwargs)

import argparse
import json
import sys
from pathlib import Path

from . import models, utf8_output
from .cache import CachedConverter
from .naming import name_records
from .pipeline import Options, run
from .quality import lint
from .recolha import add_arguments, collect
from .workspace import DOCUMENT_FOLDERS, document_source, initialize


def main(argv=None):
    utf8_output()
    parser = argparse.ArgumentParser(description="PDF → Docling → Markdown para MAXQDA")
    commands = parser.add_subparsers(dest="command", required=True)
    collection = commands.add_parser(
        "collect", help="Recolher PDFs a partir dos índices Excel do BTE"
    )
    add_arguments(collection)
    setup = commands.add_parser("init", help="Criar a árvore RNC sem mover ficheiros existentes")
    setup.add_argument("workspace", type=Path)
    naming = commands.add_parser("name", help="Propor ou copiar PDFs com nomes RNC")
    naming.add_argument("--workspace", required=True, type=Path)
    naming.add_argument("--registo", type=Path)
    naming.add_argument("--siglas", type=Path)
    naming.add_argument("--ambitos", type=Path)
    naming.add_argument("--esquema", choices=["crl2026", "adr0022", "v4"], default="crl2026")
    naming.add_argument("--aplicar", action="store_true")
    migration = commands.add_parser(
        "migrate-names",
        help="Renomear de uma vez para crl2026 os PDFs nomeados num esquema anterior")
    migration.add_argument("--workspace", required=True, type=Path)
    migration.add_argument("--registo", type=Path)
    migration.add_argument("--siglas", type=Path)
    migration.add_argument("--ambitos", type=Path)
    migration.add_argument("--aplicar", action="store_true",
                           help="Renomear; sem esta opção só simula e escreve a tabela proposta")
    maxqda = commands.add_parser(
        "maxqda-variables",
        help="Regenerar os XLSX de variáveis de documento para o MAXQDA, sem renomear")
    maxqda.add_argument("--workspace", required=True, type=Path)
    maxqda.add_argument("--registo", type=Path)
    maxqda.add_argument("--siglas", type=Path)
    maxqda.add_argument("--ambitos", type=Path)
    maxqda.add_argument("--esquema", choices=["crl2026", "adr0022", "v4"], default="crl2026")
    preparation = commands.add_parser(
        "prepare-comparisons",
        help="Criar em 3_analise/comparacoes uma pasta por convenção a comparar, com o PDF atual, e associar as da equipa")
    preparation.add_argument("--workspace", required=True, type=Path)
    preparation.add_argument("--registo", type=Path)
    preparation.add_argument("--aplicar", action="store_true",
                             help="Criar as pastas e o pendentes.csv; sem esta opção só simula")
    comparison_conversion = commands.add_parser(
        "convert-comparisons", help="Converter as versões a comparar que ainda não passaram pela extração")
    comparison_conversion.add_argument("--workspace", required=True, type=Path)
    comparison_conversion.add_argument("--pasta", action="append", help="Só esta pasta de comparação; repetível")
    comparison_conversion.add_argument("--ocr", action="store_true")
    comparison_conversion.add_argument("--models", type=Path)
    comparison_conversion.add_argument("--offline", action="store_true")
    comparison_conversion.add_argument("--timeout", type=float, default=900)
    comparison = commands.add_parser(
        "compare", help="Comparar a versão atual com a versão completa anterior")
    comparison.add_argument("--workspace", required=True, type=Path)
    comparison.add_argument("--pasta", action="append",
                            help="Só esta pasta de 3_analise/comparacoes (nome ou caminho); repetível")
    comparison.add_argument("--anterior", help="PDF da pasta a usar como versão anterior; fica registado")
    comparison.add_argument("--textos-integrais", action="store_true",
                            help="Confirmar que as duas versões são textos integrais da mesma convenção; fica registado")
    comparison.add_argument("--substituir", action="store_true", help="Refazer comparações já existentes")
    comparison.add_argument("--leitura-simples", action="store_true",
                            help="Ler com pdfplumber as versões por converter; fica assinalado no resultado")
    marking = commands.add_parser(
        "mark-comparisons", help="Gerar um QDPX que assinala no MAXQDA as cláusulas alteradas")
    marking.add_argument("--workspace", required=True, type=Path)
    marking.add_argument("--pasta", action="append", help="Só esta pasta de comparação; repetível")
    marking.add_argument("--qdpx", type=Path,
                         help="Exportação REFI-QDA do projeto MAXQDA, para confirmar o texto dos documentos")
    doctor = commands.add_parser("doctor", help="Verificar instalação e guardar instruções de reparação")
    doctor.add_argument("--models", type=Path)
    doctor.add_argument("--out", type=Path, default=Path("assistencia"))
    convert = commands.add_parser("convert", help="Converter PDF ou pasta recursivamente")
    convert.add_argument("source", type=Path, nargs="?")
    convert.add_argument("--out", type=Path)
    convert.add_argument("--workspace", type=Path, help="Usar convencoes e 2_processamento/texto")
    convert.add_argument("--familia", choices=list(DOCUMENT_FOLDERS), default="convencao",
                         help="Família a converter na pasta RNC; todos inclui cessações e avisos")
    convert.add_argument("--ocr", action="store_true", help="Ativar OCR para PDFs digitalizados")
    convert.add_argument("--models", type=Path, help="Pasta de modelos Docling")
    convert.add_argument("--offline", action="store_true", help="Usar apenas modelos locais")
    convert.add_argument("--timeout", type=float, default=900)
    convert.add_argument("--overwrite", action="store_true")
    convert.add_argument(
        "--docling-cache",
        type=Path,
        help="Reutilizar uma extração Docling auditada, verificando o hash do PDF",
    )
    convert.add_argument("--strict", action="store_true", help="Falhar também quando há avisos")
    model_files = commands.add_parser(
        "models", help="Descarregar e verificar os modelos Docling para uso sem rede"
    )
    models.add_arguments(model_files)
    check = commands.add_parser("lint", help="Validar Markdown existente, sem o modificar")
    check.add_argument("source", type=Path)
    check.add_argument("--strict", action="store_true")
    review = commands.add_parser("review", help="Registar a conferência humana de um documento")
    review.add_argument("--out", type=Path, required=True, help="Pasta da conversão")
    review.add_argument("--document", required=True, help="Caminho relativo do PDF no relatório")
    review.add_argument("--reviewer", required=True)
    review.add_argument("--decision", choices=["aprovado", "rejeitado"], required=True)
    review.add_argument("--scope", choices=["integral", "amostra"], required=True)
    review.add_argument("--notes", default="")
    delivery = commands.add_parser("deliver", help="Entregar Markdown aprovado e relatório metodológico")
    delivery.add_argument("--out", type=Path, required=True, help="Pasta da conversão")
    delivery.add_argument("--destination", type=Path, required=True, help="Nova pasta de entrega")
    audit_again = commands.add_parser('reaudit', help='Reauditar uma extração verificada numa pasta nova')
    audit_again.add_argument('--out', type=Path, required=True)
    audit_again.add_argument('--destination', type=Path)
    audit_again.add_argument('--document')
    audit_again.add_argument('--family', action='append', default=[],
                             help='Primeira subpasta do PDF, por exemplo convencoes; repetível; . para a raiz')
    audit_again.add_argument('--rule', action='append', default=[],
                             help='Regra presente na corrida anterior, por exemplo AMOUNTS; repetível')
    audit_again.add_argument('--status', action='append', default=[],
                             choices=['passed', 'review', 'blocked'],
                             help='Estado automático na corrida anterior; repetível')
    audit_again.add_argument('--dry-run', action='store_true',
                             help='Listar a seleção em JSON sem criar saídas nem carregar modelos')
    audit_again.add_argument('--jobs', type=int, choices=[1, 2], default=2)
    audit_again.add_argument('--history', action='store_true', help='Selecionar também documentos de corridas anteriores')
    revision = commands.add_parser('revise', help='Criar uma correção separada do original')
    revision.add_argument('--out', type=Path, required=True)
    revision.add_argument('--document', required=True)
    revision.add_argument('--reviewer', required=True)
    revision_audit = commands.add_parser('audit-revision', help='Auditar e publicar uma correção guardada')
    revision_audit.add_argument('revision', type=Path)
    revision_audit.add_argument('--resolutions', type=Path)
    ocr_pages = commands.add_parser('ocr-pages', help='Reextrair só as páginas indicadas com OCR local')
    ocr_pages.add_argument('--out', type=Path, required=True)
    ocr_pages.add_argument('--document', required=True)
    ocr_pages.add_argument('--reviewer', required=True)
    ocr_pages.add_argument('--models', type=Path, required=True)
    ocr_pages.add_argument('--pages', required=True)
    ocr_pages.add_argument('--rotate', type=int, choices=(0, 90, 180, 270), default=0,
                           help='Rodar as páginas (graus, sentido horário) antes de reextrair, '
                                'para tabelas impressas deitadas')
    ocr_pages.add_argument('--no-ocr', dest='ocr', action='store_false',
                           help='Reextrair sem OCR (só com --rotate)')
    ocr_pages.add_argument('--por-de-lado-correcao', dest='discard_active',
                           action='store_true',
                           help='Com uma correção ativa: pô-la de lado (fica no histórico) e '
                                'reextrair a partir da extração original (ADR-0031)')
    evaluation = commands.add_parser('evaluate', help='Comparar auditorias e casos de referência anotados')
    evaluation.add_argument('--baseline', type=Path, required=True)
    evaluation.add_argument('--candidate', type=Path, required=True)
    evaluation.add_argument('--out', type=Path, required=True)
    evaluation.add_argument('--reference', type=Path)
    occurrence_history = commands.add_parser('occurrences', help='Consultar o histórico de ocorrências de um documento')
    occurrence_history.add_argument('--out', type=Path, required=True)
    occurrence_history.add_argument('--document', required=True)
    confirmation = commands.add_parser('confirm-absence', help='Registar conferência de ocorrência histórica ausente')
    confirmation.add_argument('--out', type=Path, required=True)
    confirmation.add_argument('--document', required=True)
    confirmation.add_argument('--occurrence', required=True)
    confirmation.add_argument('--version', required=True)
    confirmation.add_argument('--reviewer', required=True)
    confirmation.add_argument('--notes', required=True)
    export = commands.add_parser('export-review', help='Preparar uma cópia completa para revisão noutra máquina')
    export.add_argument('--out', type=Path, required=True)
    export.add_argument('--destination', type=Path, required=True)
    export.add_argument('--reviewer', required=True)
    merge = commands.add_parser('merge-review', help='Incorporar revisão recebida sem sobrepor alterações concorrentes')
    merge.add_argument('--out', type=Path, required=True)
    merge.add_argument('--from', dest='branch', type=Path, required=True)
    merge.add_argument('--reviewer')
    merge.add_argument('--dry-run', action='store_true')
    recovery = commands.add_parser('recover-review-import', help='Recuperar uma importação de revisão interrompida')
    recovery.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'recover-review-import':
            from .review_exchange import recover_imports
            print(json.dumps(recover_imports(args.out), ensure_ascii=False, indent=2))
            return 0
        if args.command == 'export-review':
            from .review_exchange import export_review
            print(export_review(args.out, args.destination, reviewer=args.reviewer))
            return 0
        if args.command == 'merge-review':
            from .review_exchange import merge_review, plan_merge
            result = (plan_merge(args.out, args.branch) if args.dry_run else
                      merge_review(args.out, args.branch, reviewer=args.reviewer or ''))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return int(bool(result.get('conflicts') or result.get('conflicted_documents')))
        if args.command == 'occurrences':
            from .occurrences import history
            print(json.dumps(history(args.out, args.document), ensure_ascii=False, indent=2))
            return 0
        if args.command == 'confirm-absence':
            from .occurrences import confirm_absence
            print(confirm_absence(args.out, args.document, args.occurrence,
                                 reviewer=args.reviewer, notes=args.notes, expected_version=args.version))
            return 0
        if args.command == 'evaluate':
            from .evaluation import evaluate
            data = evaluate(args.baseline, args.candidate, args.out, reference=args.reference)
            print(f'Comparação: {args.out / "comparacao.md"}')
            return int(not data['comparable_complete_corpus'] or any(d['status'] != 'passed'
                       for d in data.get('reference_checks', {}).get('documents', [])))
        if args.command == 'ocr-pages':
            from .page_ocr import parse_pages, reextract_pages
            from .revisions import _record
            from .validation import _verified
            _, _, report = _verified(args.out, _record(args.out, args.document))
            selected = parse_pages(args.pages, report['pages'])
            destination, report = reextract_pages(args.out, args.document, args.reviewer, args.models, selected,
                                                  rotation=args.rotate, ocr=args.ocr,
                                                  discard_active=args.discard_active)
            changed = 'Markdown alterado' if report['markdown_changed'] else 'Markdown igual ao anterior'
            print(f'Reextração dirigida: {destination} ({report["quality_status"]}; {changed})')
            return int(report['quality_status'] == 'blocked')
        if args.command == 'revise':
            from .revisions import create_revision
            print(create_revision(args.out, args.document, args.reviewer))
            return 0
        if args.command == 'audit-revision':
            from .revisions import audit_revision
            resolutions = json.loads(args.resolutions.read_text(encoding='utf-8')) if args.resolutions else []
            publication, report = audit_revision(args.revision, resolutions=resolutions)
            print(f'Correção auditada: {publication} ({report["quality_status"]})')
            return int(report['quality_status'] == 'blocked')
        if args.command == 'reaudit':
            from .reaudit import plan_reaudit, reaudit
            filters = dict(relative_source=args.document, families=args.family,
                           rules=args.rule, statuses=args.status, include_history=args.history)
            if args.dry_run:
                _, _, selection = plan_reaudit(args.out, **filters)
                print(json.dumps(selection, ensure_ascii=False, indent=2))
                return 0
            destination, reports = reaudit(args.out, args.destination, **filters, jobs=args.jobs)
            print(f'Reauditoria: {destination}')
            return int(any(r.get('quality_status') == 'blocked' or r.get('state') == 'falhou' for r in reports))
        if args.command == "review":
            from .validation import decide
            print(decide(args.out, args.document, reviewer=args.reviewer,
                         decision=args.decision, scope=args.scope, notes=args.notes))
            return 0
        if args.command == "deliver":
            from .validation import deliver
            print(deliver(args.out, args.destination))
            return 0
        if args.command == "doctor":
            from .doctor import check as check_installation
            ok = check_installation(args.models, args.out)
            print(f"Verificação: {args.out / 'instalacao.md'}")
            return 0 if ok else 1
        if args.command == "init":
            print(f"Pastas prontas: {initialize(args.workspace, relatar=print).resolve()}")
            return 0
        if args.command == "prepare-comparisons":
            from .comparacoes import preparar, texto_resumo
            initialize(args.workspace, relatar=print)
            linhas = preparar(args.workspace, args.registo, aplicar=args.aplicar)
            print(texto_resumo(linhas, aplicar=args.aplicar))
            if args.aplicar:
                print(f"Pendentes: {args.workspace / '3_analise/comparacoes/pendentes.csv'}")
            return 0
        if args.command == "convert-comparisons":
            from .comparacoes import converter, preparar
            initialize(args.workspace, relatar=print)
            reports = converter(args.workspace, Options(args.ocr, args.models, args.offline, args.timeout),
                                pastas=args.pasta)
            if (args.workspace / "0_gestao/catalogo/registo_bte.jsonl").is_file():
                preparar(args.workspace, aplicar=True, copiar=False)  # estados do pendentes.csv
            return int(any(r["state"] == "falhou" for r in reports))
        if args.command == "compare":
            from .comparacoes import PASTA, comparar_tudo, escolher, preparar
            if args.anterior or args.textos_integrais:
                if len(args.pasta or []) != 1:
                    raise ValueError("--anterior e --textos-integrais usam-se com uma só --pasta.")
                folder = Path(args.pasta[0])
                escolher(folder if folder.is_absolute() else args.workspace / PASTA / folder, args.anterior,
                         integrais=True if args.textos_integrais else None)
            results = comparar_tudo(args.workspace, pastas=args.pasta, substituir=args.substituir,
                                    leitura_simples=args.leitura_simples)
            for result in results:
                for warning in result["avisos"]:
                    print(f"{result['pasta']}: {warning}")
            if (args.workspace / "0_gestao/catalogo/registo_bte.jsonl").is_file():
                preparar(args.workspace, aplicar=True, copiar=False)  # estados do pendentes.csv
            return int(any(r["estado"] == "falhou" for r in results))
        if args.command == "mark-comparisons":
            from .marcacao import marcar
            marked = marcar(args.workspace, pastas=args.pasta, exportacao=args.qdpx)
            print(marked["texto"])
            return {"BLOQUEADO": 1, "INCOMPLETO": 2}.get(marked["veredicto"], 0)
        if args.command == "name":
            initialize(args.workspace, relatar=print)
            args.siglas = args.siglas or args.workspace / "0_gestao/vocabularios/siglas.csv"
            args.ambitos = args.ambitos or args.workspace / "0_gestao/vocabularios/empregadores_ambito.csv"
            results = name_records(
                args.registo or args.workspace / "0_gestao/catalogo/registo_bte.jsonl",
                args.workspace, args.siglas, args.ambitos, apply=args.aplicar, scheme=args.esquema,
            )
            print(json.dumps(results, ensure_ascii=False, indent=2))
            print(f"Relatório: {args.workspace / '0_gestao/catalogo/nomeacao.csv'}")
            return 1 if any(row["estado"] == "por_confirmar" for row in results) else 0
        if args.command == "migrate-names":
            from .migracao_nomes import SIMULACAO, TABELA, migrar_registo, resumo
            initialize(args.workspace)
            siglas = args.siglas or args.workspace / "0_gestao/vocabularios/siglas.csv"
            ambitos = args.ambitos or args.workspace / "0_gestao/vocabularios/empregadores_ambito.csv"
            linhas = migrar_registo(args.registo or args.workspace / "0_gestao/catalogo/registo_bte.jsonl",
                                    args.workspace, siglas, ambitos, apply=args.aplicar)
            print(json.dumps(resumo(linhas), ensure_ascii=False, indent=2))
            print(f"Tabela: {args.workspace / (TABELA if args.aplicar else SIMULACAO)}")
            return 1 if any(linha["estado"] == "por_confirmar" for linha in linhas) else 0
        if args.command == "maxqda-variables":
            from . import variaveis_maxqda
            initialize(args.workspace)
            _caminhos, _resultado, texto = variaveis_maxqda.gerar_e_resumir(
                args.workspace, args.registo, args.siglas, args.ambitos, args.esquema)
            print(texto)
            return 0
        if args.command == "collect":
            return collect(args)
        if args.command == "models":
            return models.run_command(args)
        if args.command == "lint":
            files = sorted(args.source.rglob("*.md")) if args.source.is_dir() else [args.source]
            files = [p for p in files if "_auditoria" not in p.parts]
            if not files:
                raise ValueError("Não foram encontrados ficheiros Markdown.")
            reports = []
            for path in files:
                findings = lint(path.read_text(encoding="utf-8"))
                reports.append({"source": str(path), "findings": [f.to_dict() for f in findings]})
            print(json.dumps(reports, ensure_ascii=False, indent=2))
        else:
            if args.workspace:
                initialize(args.workspace, relatar=print)
                args.source = args.source or document_source(args.workspace, args.familia)
                args.out = args.out or args.workspace / "2_processamento/texto"
            if not args.source or not args.out:
                raise ValueError("Selecione entrada e saída, ou indique --workspace RNC_Dados_AAAA.")
            reports = run(
                args.source,
                args.out,
                Options(args.ocr, args.models, args.offline, args.timeout),
                overwrite=args.overwrite,
                converter=CachedConverter(args.docling_cache, Options(args.ocr, args.models, args.offline, args.timeout)) if args.docling_cache else None,
            )
        if any(
            r.get("state") == "falhou"
            or any(f["severity"] == "error" for f in r.get("findings", []))
            for r in reports
        ):
            return 1
        if args.strict and any(
            f["severity"] != "info" for r in reports for f in r.get("findings", [])
        ):
            return 2
        return 0
    except (ValueError, OSError, ImportError, RuntimeError) as exc:
        if args.command in {'reaudit', 'merge-review'} and args.dry_run:
            print(f'Erro: {exc}', file=sys.stderr)
            return 1
        from tempfile import gettempdir

        from .diagnostics import save_failure
        folder = (getattr(args, "workspace", None) or getattr(args, "out", None)
                  or Path(gettempdir()) / "CRL-assistencia")
        try:
            report = save_failure(exc, folder / "_assistencia", args.command)
        except OSError:
            report = save_failure(exc, Path(gettempdir()) / "CRL-assistencia", args.command)
        print(f"Erro: {exc}\nComo resolver: {report}", file=sys.stderr)
        return 1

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
    maxqda = commands.add_parser(
        "maxqda-variables",
        help="Regenerar os XLSX de variáveis de documento para o MAXQDA, sem renomear")
    maxqda.add_argument("--workspace", required=True, type=Path)
    maxqda.add_argument("--registo", type=Path)
    maxqda.add_argument("--siglas", type=Path)
    maxqda.add_argument("--ambitos", type=Path)
    maxqda.add_argument("--esquema", choices=["crl2026", "adr0022", "v4"], default="crl2026")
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
    convert.add_argument("--layout", choices=["torch", "onnx"], default="torch",
                         help="Motor do modelo de layout; onnx é mais rápido em CPU (experimental)")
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
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            from .doctor import check as check_installation
            ok = check_installation(args.models, args.out)
            print(f"Verificação: {args.out / 'instalacao.md'}")
            return 0 if ok else 1
        if args.command == "init":
            print(f"Pastas prontas: {initialize(args.workspace, relatar=print).resolve()}")
            return 0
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
                Options(args.ocr, args.models, args.offline, args.timeout, args.layout),
                overwrite=args.overwrite,
                converter=CachedConverter(args.docling_cache, Options(args.ocr, args.models, args.offline, args.timeout, args.layout)) if args.docling_cache else None,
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

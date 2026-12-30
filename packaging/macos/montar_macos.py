"""Passos do instalador macOS que correm no Python da própria aplicação.

`modelos PASTA` confirma os modelos; `aplicacao APP` escreve o que falta ao
pacote .app: Info.plist, ícone, arranque, comando de Terminal e manifesto com hashes.
"""

import argparse
import hashlib
import json
import platform
import plistlib
import re
import shutil
from importlib.metadata import distributions, version
from importlib.resources import files
from pathlib import Path

IDENTIFIER = "pt.crl.pdf-markdown"

# O registo do arranque fica no perfil: aberta pelo Finder, a aplicação não tem consola.
LAUNCHER = """#!/bin/bash
RAIZ="$(cd "$(dirname "$0")/../Resources/python" && pwd)"
REGISTOS="$HOME/Library/Logs/CRL-PDF-Markdown"
mkdir -p "$REGISTOS"
exec "$RAIZ/bin/python3" -I -X utf8 -B -m crl_markdown.desktop >"$REGISTOS/aplicacao.txt" 2>&1
"""

COMMAND = """#!/bin/bash
RAIZ="$(cd "$(dirname "$0")/../Resources/python" && pwd)"
exec "$RAIZ/bin/python3" -I -X utf8 -B -m crl_markdown "$@"
"""

FOLDER_REASON = "A aplicação CRL lê os PDF e guarda os documentos nas pastas que escolher."


def check_models(folder):
    """Problemas que impedem usar a pasta de modelos com o Docling instalado."""
    from crl_markdown import models
    problems = models.verify(folder)
    problems += models.required_files_problems(folder, ocr=True)
    if not problems:
        manifest = json.loads((folder / models.MANIFEST).read_text(encoding="utf-8"))
        if manifest.get("docling") != version("docling"):
            problems.append(f"modelos do Docling {manifest.get('docling')}; instalado {version('docling')}")
    return problems


def info_plist(app_version):
    numbers = re.findall(r"\d+", app_version)
    return {
        "CFBundleIdentifier": IDENTIFIER,
        "CFBundleName": f"CRL {app_version}",
        "CFBundleDisplayName": f"CRL {app_version}",
        "CFBundleExecutable": "CRL",
        "CFBundleIconFile": "CRL.icns",
        "CFBundlePackageType": "APPL",
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleShortVersionString": app_version,
        "CFBundleVersion": ".".join(numbers[:4]),
        "CFBundleDevelopmentRegion": "pt-PT",
        "LSMinimumSystemVersion": "14.0",
        "LSArchitecturePriority": ["arm64"],
        "NSHighResolutionCapable": True,
        "NSDocumentsFolderUsageDescription": FOLDER_REASON,
        "NSDesktopFolderUsageDescription": FOLDER_REASON,
        "NSDownloadsFolderUsageDescription": FOLDER_REASON,
        "NSRemovableVolumesUsageDescription": FOLDER_REASON,
        "NSNetworkVolumesUsageDescription": FOLDER_REASON,
    }


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def distribution(root, app_version, revision, versions):
    """Manifesto que o release_check confirma; sem .pyc, que o Python pode refazer."""
    return {
        "schema": 1, "version": app_version, "python": platform.python_version(),
        "platform": "macos-arm64", "versions": versions, "source_revision": revision,
        "validation": "candidato_por_validar",
        "files": {path.relative_to(root).as_posix(): sha256(path) for path in sorted(root.rglob("*"))
                  if path.is_file() and not path.is_symlink() and "__pycache__" not in path.parts},
    }


def assemble(app, components, versions=None):
    app_version = (components / "versao.txt").read_text(encoding="utf-8").strip()
    revision = (components / "revisao.txt").read_text(encoding="utf-8").strip()
    if versions is None:
        versions = {d.metadata["Name"].lower().replace("_", "-"): d.version for d in distributions()}
    if versions.get("crl-pdf-markdown") != app_version:
        raise ValueError(f"A aplicação instalada é {versions.get('crl-pdf-markdown')}, não {app_version}.")
    contents = app / "Contents"
    (contents / "MacOS").mkdir(parents=True, exist_ok=True)
    with (contents / "Info.plist").open("wb") as handle:
        plistlib.dump(info_plist(app_version), handle)
    for name, text in (("CRL", LAUNCHER), ("crl-md", COMMAND)):
        path = contents / "MacOS" / name
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)
    (contents / "Resources").mkdir(exist_ok=True)
    shutil.copyfile(str(files("crl_markdown") / "icones/crl.icns"), contents / "Resources/CRL.icns")
    root = contents / "Resources/python"
    (root / "distribuicao.json").write_text(
        json.dumps(distribution(root, app_version, revision, versions), ensure_ascii=False, indent=2),
        encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    models = commands.add_parser("modelos")
    models.add_argument("pasta", type=Path)
    application = commands.add_parser("aplicacao")
    application.add_argument("app", type=Path)
    application.add_argument("--componentes", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "modelos":
        problems = check_models(args.pasta)
        for problem in problems:
            print("PROBLEMA:", problem)
        return 1 if problems else 0
    assemble(args.app, args.componentes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

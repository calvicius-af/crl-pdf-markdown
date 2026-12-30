"""Passos do instalador macOS que correm no Python da própria aplicação.

`modelos PASTA` confirma os modelos; `reutilizar LISTA` diz se esta instalação está
intacta e tem as bibliotecas da lista; `aplicacao APP` escreve o que falta ao pacote
.app: Info.plist, arranque, comando de Terminal e manifesto com hashes.
"""

import argparse
import hashlib
import json
import platform
import re
import sys
from importlib.metadata import distributions, version
from pathlib import Path

PYTHON = "3.13.9"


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


def pins(text):
    """Bibliotecas e versões de uma lista de requisitos com hashes."""
    found = (re.match(r"([A-Za-z0-9._-]+)==([^\s;\\]+)", line) for line in text.splitlines())
    return {re.sub(r"[._-]+", "-", m[1]).lower(): m[2] for m in found if m}


def reuse_problems(wanted, root):
    """O que impede aproveitar o Python, as bibliotecas e os modelos desta instalação."""
    from crl_markdown.release_check import verify_files
    installed = {re.sub(r"[._-]+", "-", d.metadata["Name"]).lower(): d.version for d in distributions()}
    problems = [f"{name} {installed.get(name, 'ausente')}; esperado {expected}"
                for name, expected in wanted.items() if installed.get(name) != expected]
    if platform.python_version() != PYTHON:
        problems.append(f"Python {platform.python_version()}; esperado {PYTHON}")
    if not problems:
        try:
            verify_files(root)
        except (OSError, ValueError) as error:
            problems.append(str(error))
    return problems or check_models(root / "recursos/modelos")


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
    from crl_markdown import macos_app
    macos_app.write(app, app_version)
    root = app / "Contents/Resources/python"
    (root / "distribuicao.json").write_text(
        json.dumps(distribution(root, app_version, revision, versions), ensure_ascii=False, indent=2),
        encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    models = commands.add_parser("modelos")
    models.add_argument("pasta", type=Path)
    reuse = commands.add_parser("reutilizar")
    reuse.add_argument("lista", type=Path)
    application = commands.add_parser("aplicacao")
    application.add_argument("app", type=Path)
    application.add_argument("--componentes", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command != "aplicacao":
        problems = (check_models(args.pasta) if args.command == "modelos"
                    else reuse_problems(pins(args.lista.read_text(encoding="utf-8")), Path(sys.prefix)))
        for problem in problems:
            print("PROBLEMA:", problem)
        return 1 if problems else 0
    assemble(args.app, args.componentes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

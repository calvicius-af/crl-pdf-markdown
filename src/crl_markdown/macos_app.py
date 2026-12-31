"""O que identifica a aplicação no macOS: Info.plist, arranque e comando de Terminal.

O nome e o identificador nunca mudam: a ligação na Dock ou na Secretária serve para todas
as versões. O instalador e cada atualização executam este ficheiro sozinho, com o Python
da aplicação, para o pacote ficar com a versão do código que lá está.
"""

import argparse
import os
import plistlib
import re
import subprocess
import sys
from pathlib import Path

NAME = "CRL"
IDENTIFIER = "pt.crl.pdf-markdown"
LSREGISTER = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework"
              "/Support/lsregister")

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


def info_plist(app_version):
    numbers = re.findall(r"\d+", app_version)
    return {
        "CFBundleIdentifier": IDENTIFIER,
        "CFBundleName": NAME,
        "CFBundleDisplayName": NAME,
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


def bundle(root):
    """A `.app` que contém a pasta `python` da instalação, ou None fora do macOS."""
    root = Path(root)
    if root.parts[-3:] != ("Contents", "Resources", "python") or root.parents[2].suffix != ".app":
        return None
    return root.parents[2]


def write(app, app_version):
    folder = Path(app) / "Contents/MacOS"
    resources = folder.parent / "Resources"
    folder.mkdir(parents=True, exist_ok=True)
    resources.mkdir(exist_ok=True)
    icon = Path(__file__).with_name("icones") / "crl.icns"
    for path, data, mode in ((folder.parent / "Info.plist", plistlib.dumps(info_plist(app_version)), 0o644),
                             (folder / "CRL", LAUNCHER.encode(), 0o755),
                             (folder / "crl-md", COMMAND.encode(), 0o755),
                             (resources / "CRL.icns", icon.read_bytes(), 0o644)):
        temporary = path.with_name(path.name + ".novo")
        temporary.write_bytes(data)
        temporary.chmod(mode)
        os.replace(temporary, path)


def code_version():
    text = Path(__file__).with_name("__init__.py").read_text(encoding="utf-8")
    return re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE)[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    app = parser.parse_args(argv).app
    write(app, code_version())
    if sys.platform == "darwin":
        os.utime(app)
        subprocess.run([LSREGISTER, "-f", str(app)], check=False, capture_output=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

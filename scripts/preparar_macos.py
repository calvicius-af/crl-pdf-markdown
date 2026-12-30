"""Criar o ZIP do instalador macOS e o pacote de atualização (cerca de 1 MB cada).

O instalador serve para a primeira vez; descarrega o resto. O pacote
`CRL-atualizacao-VERSAO.zip` aplica-se dentro da aplicação já instalada, no macOS e no Windows.

    python scripts/preparar_macos.py --saida PASTA

Corre em qualquer sistema: a wheel da aplicação é só Python. O nome da pasta, dos
ZIP e do instalador levam o número da versão; a aplicação chama-se sempre «CRL».
"""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

from preparar_offline import write_smoke

ROOT = Path(__file__).resolve().parents[1]


def source_revision():
    """Commit de origem; assinala alterações por gravar para não passarem por essa versão."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    changed = git("status", "--porcelain", "--untracked-files=no")
    return git("rev-parse", "HEAD") + ("-com-alteracoes" if changed else "")


def update_package(output, source=ROOT / "src/crl_markdown"):
    """Pacote de atualização, com as versões das bibliotecas fixadas na lista do macOS."""
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "packaging/macos")]
    from montar_macos import pins

    from crl_markdown.atualizacao import build
    listed = pins((ROOT / "requirements/offline-macos-arm64-py313.txt").read_text(encoding="utf-8"))
    return build(output, source, listed)


def prepare(output):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    name = f"CRL-{version}-macos-arm64"
    target = output / f"{name}.zip"
    if target.exists():
        raise ValueError(f"Já existe {target}. Escolha outra pasta.")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / name
        components = folder / "componentes"
        components.mkdir(parents=True)
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps",
                        "--wheel-dir", str(components), str(ROOT)], check=True)
        if not (components / f"crl_pdf_markdown-{version}-py3-none-any.whl").is_file():
            raise ValueError("A wheel da aplicação não corresponde à versão do projeto.")
        (components / "versao.txt").write_text(version + "\n", encoding="utf-8")
        (components / "revisao.txt").write_text(source_revision() + "\n", encoding="utf-8")
        write_smoke(components / "smoke.pdf")
        for source, destination in (
                ("requirements/offline-macos-arm64-py313.txt", components / "bibliotecas.txt"),
                ("packaging/macos/montar_macos.py", components / "montar_macos.py"),
                ("LICENSE", components / "LICENCA-CRL.txt"),
                ("docs/operacao/instalacao-macos.md", folder / f"LEIA-PRIMEIRO {version}.md"),
                ("packaging/macos/Instalar CRL.command", folder / f"Instalar CRL {version}.command")):
            shutil.copyfile(ROOT / source, destination)
        (components / "SHA256SUMS.txt").write_text("".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            for path in sorted(components.iterdir())), encoding="utf-8")
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    entry = zipfile.ZipInfo.from_file(path, path.relative_to(temporary).as_posix())
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    # O duplo clique no Finder exige a permissão de execução.
                    mode = 0o755 if path.suffix == ".command" else 0o644
                    entry.create_system = 3
                    entry.external_attr = (0o100000 | mode) << 16
                    archive.writestr(entry, path.read_bytes())
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--saida", type=Path, required=True)
    folder = parser.parse_args().saida.absolute()
    print(prepare(folder))
    print(update_package(folder))

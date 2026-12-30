"""Contratos do instalador macOS: versões, conteúdo do ZIP e montagem da aplicação."""

import importlib.util
import json
import plistlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from crl_markdown import __version__

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "packaging/macos/Instalar CRL.command"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pins(name):
    lines = (ROOT / "requirements" / name).read_text(encoding="utf-8").splitlines()
    found = (re.match(r"([A-Za-z0-9._-]+)==([^\s;\\]+)", line) for line in lines)
    return {m[1].lower().replace(".", "-").replace("_", "-"): m[2] for m in found if m}


def test_macos_usa_as_mesmas_versoes_do_pacote_windows():
    windows = pins("offline-windows-py313.txt")
    for only_windows in ("pywin32", "colorama", "pip"):
        windows.pop(only_windows)
    macos = pins("offline-macos-arm64-py313.txt")
    assert macos == windows
    runtime = pins("runtime.txt")
    assert {name: macos[name] for name in runtime} == runtime


def test_todas_as_bibliotecas_tem_hash():
    text = (ROOT / "requirements/offline-macos-arm64-py313.txt").read_text(encoding="utf-8")
    blocks = re.split(r"\n(?=[a-z0-9])", text[text.index("\naccelerate"):].strip())
    assert len(blocks) == len(pins("offline-macos-arm64-py313.txt"))
    assert all("--hash=sha256:" in block for block in blocks)


@pytest.mark.skipif(sys.platform == "win32", reason="O instalador é um guião bash")
def test_instalador_tem_sintaxe_valida_e_recusa_pasta_incompleta(tmp_path):
    subprocess.run(["bash", "-n", str(INSTALLER)], check=True)
    copy = tmp_path / INSTALLER.name
    copy.write_bytes(INSTALLER.read_bytes())
    result = subprocess.run(["bash", str(copy), "--destino", str(tmp_path / "destino")],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert "componentes" in result.stdout
    assert not (tmp_path / "destino").exists()


def test_variaveis_coladas_a_acentos_ou_aspas_levam_chavetas():
    # O bash 3.2 do macOS junta o primeiro byte de «»» ao nome da variável
    # (ensaio no Mac de 29/12/2026: «NOME�: unbound variable»).
    text = INSTALLER.read_text(encoding="utf-8")
    assert re.findall(r"\$[A-Za-z_]\w*[^\x00-\x7f]", text, re.ASCII) == []


def test_montagem_escreve_versao_arranque_e_manifesto(tmp_path):
    module = load("montar_macos", ROOT / "packaging/macos/montar_macos.py")
    components = tmp_path / "componentes"
    components.mkdir()
    (components / "versao.txt").write_text("0.4.0rc8\n", encoding="utf-8")
    (components / "revisao.txt").write_text("abc\n", encoding="utf-8")
    app = tmp_path / "montagem"
    root = app / "Contents/Resources/python"
    (root / "lib/__pycache__").mkdir(parents=True)
    (root / "lib/modulo.py").write_text("x = 1\n", encoding="utf-8")
    (root / "lib/__pycache__/modulo.pyc").write_bytes(b"0")
    with pytest.raises(ValueError, match="não 0.4.0rc8"):
        module.assemble(app, components, {"crl-pdf-markdown": "0.4.0rc7"})
    module.assemble(app, components, {"crl-pdf-markdown": "0.4.0rc8"})
    plist = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert plist["CFBundleName"] == "CRL" and plist["CFBundleShortVersionString"] == "0.4.0rc8"
    assert plist["CFBundleVersion"] == "0.4.0.8"
    assert (app / "Contents/MacOS" / plist["CFBundleExecutable"]).is_file()
    manifest = json.loads((root / "distribuicao.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "0.4.0rc8" and manifest["source_revision"] == "abc"
    assert list(manifest["files"]) == ["lib/modulo.py"]


def test_zip_tem_a_versao_nos_nomes_e_o_instalador_executavel(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    module = load("preparar_macos", ROOT / "scripts/preparar_macos.py")

    def wheel(command, check):
        folder = Path(command[command.index("--wheel-dir") + 1])
        (folder / f"crl_pdf_markdown-{__version__}-py3-none-any.whl").write_bytes(b"wheel")

    monkeypatch.setattr(module.subprocess, "run", wheel)
    monkeypatch.setattr(module, "source_revision", lambda: "abc")
    package = module.prepare(tmp_path / "saida")
    name = f"CRL-{__version__}-macos-arm64"
    assert package.name == name + ".zip"
    with zipfile.ZipFile(package) as archive:
        entries = {entry.filename: entry for entry in archive.infolist()}
        sums = archive.read(f"{name}/componentes/SHA256SUMS.txt").decode("utf-8")
    installer = entries[f"{name}/Instalar CRL {__version__}.command"]
    assert (installer.external_attr >> 16) & 0o777 == 0o755
    components = {e.rsplit("/", 1)[1] for e in entries if "/componentes/" in e}
    assert {line.split("  ", 1)[1] for line in sums.splitlines()} == components - {"SHA256SUMS.txt"}
    with pytest.raises(ValueError, match="Já existe"):
        module.prepare(tmp_path / "saida")


def test_pacote_de_atualizacao_leva_as_bibliotecas_fixadas(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    module = load("preparar_macos", ROOT / "scripts/preparar_macos.py")
    package = module.update_package(tmp_path)
    assert package.name == f"CRL-atualizacao-{__version__}.zip"
    assert package.stat().st_size < 3_000_000
    from crl_markdown.atualizacao import DEPENDENCIES, read_package
    listed = pins("offline-macos-arm64-py313.txt")
    assert read_package(package)["dependencies"] == {name: listed[name] for name in DEPENDENCIES}


def test_instalacao_so_se_aproveita_com_as_mesmas_bibliotecas_e_intacta(tmp_path, monkeypatch):
    module = load("montar_macos", ROOT / "packaging/macos/montar_macos.py")
    installed = module.pins("pytest==0 \\\n    --hash=sha256:abc\n")
    assert installed == {"pytest": "0"}
    assert module.reuse_problems(installed, tmp_path)[0].startswith("pytest ")
    monkeypatch.setattr(module, "PYTHON", module.platform.python_version())
    monkeypatch.setattr(module, "check_models", lambda _folder: [])
    (tmp_path / "ficheiro").write_text("a", encoding="utf-8")
    manifest = {"files": {"ficheiro": module.sha256(tmp_path / "ficheiro")}, "versions": {}}
    (tmp_path / "distribuicao.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert module.reuse_problems({}, tmp_path) == []
    (tmp_path / "ficheiro").write_text("b", encoding="utf-8")
    assert "alterado" in module.reuse_problems({}, tmp_path)[0]


def test_ha_uma_so_aplicacao_e_a_montagem_nao_aparece_no_mac():
    text = INSTALLER.read_text(encoding="utf-8")
    assert 'NOME="CRL.app"' in text
    # O macOS registava cada pasta temporária «….app» como mais uma aplicação CRL.
    assert 'APP="$TRABALHO/montagem"' in text and 'TRABALHO="$TRABALHO.noindex"' in text

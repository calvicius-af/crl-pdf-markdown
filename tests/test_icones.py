"""O logótipo CRL chega à janela, à Dock e aos atalhos."""

import re
import tkinter as tk
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

from crl_markdown import janelas

ROOT = Path(__file__).resolve().parents[1]


def test_icones_vao_no_pacote_da_aplicacao():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "icones/*" in data["tool"]["setuptools"]["package-data"]["crl_markdown"]
    assert {path.name for path in janelas.ICONS.iterdir() if not path.name.startswith(".")} == {
        "crl.icns", "crl.ico", "crl.png", "crl-mac.png"}


@pytest.mark.parametrize("platform, name", [("darwin", "crl-mac.png"), ("win32", "crl.png")])
def test_janela_recebe_o_icone_do_sistema(monkeypatch, platform, name):
    calls = []

    class Root:
        def iconphoto(self, default, image):
            calls.append((default, Path(image)))

    monkeypatch.setattr(janelas.sys, "platform", platform)
    monkeypatch.setattr(tk, "PhotoImage", lambda *, master, file: file)
    assert janelas.set_icon(Root())
    (default, path), = calls
    assert default is True  # vale também para as janelas abertas depois
    assert path.name == name and path.is_file()


def test_falha_no_icone_nao_impede_a_aplicacao(monkeypatch):
    def fail(**_):
        raise tk.TclError("sem suporte para PNG")

    monkeypatch.setattr(tk, "PhotoImage", fail)
    assert janelas.set_icon(SimpleNamespace(iconphoto=None)) is False


def test_instalador_windows_usa_o_icone_nos_dois_atalhos():
    text = (ROOT / "packaging/windows/CRL.iss").read_text(encoding="utf-8")
    icon = r"python\Lib\site-packages\crl_markdown\icones\crl.ico"
    assert text.count(f'IconFilename: "{{app}}\\{icon}"') == len(re.findall(r'^Name: "\{user', text, re.M)) == 2
    assert f"SetupIconFile={{#Payload}}\\{icon}" in text

"""Ensaios Tk da janela de conferência para as correções da rc8 (spec #66).

Correm só com `CRL_TEST_TK=1`, numa sessão gráfica (no contentor, com `xvfb-run`).
"""
import os

import pytest

from crl_markdown.review_app import ReviewWindow
from tests.conftest import tk_root
from tests.test_desktop_distribution import (
    collect_destroyed_tk_windows_on_main_thread,  # noqa: F401
)
from tests.test_revisions import damaged_output  # noqa: F401
from tests.test_validation import reviewed_output  # noqa: F401

tk_explicito = pytest.mark.skipif(os.environ.get('CRL_TEST_TK') != '1',
                                  reason='Ensaio Tk explícito numa sessão gráfica')


@tk_explicito
def test_estado_mostra_o_perfil_e_a_sua_origem(damaged_output):  # noqa: F811
    root = tk_root()
    try:
        view = ReviewWindow(root, damaged_output)
        root.update()
        assert 'Não identificado (pelo nome do ficheiro)' in view.status.get()
    finally:
        root.destroy()

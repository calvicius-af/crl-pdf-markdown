import os

import pytest

from crl_markdown.caminhos import extended, longpath, plain

LONG_OUTPUT = r'C:\Users\CRL044628\eSocial\Centro de Relações Laborais - Negociação Coletiva\RNC_Dados_2026 - Cópia\2_processamento\texto'


def test_extended_path_is_idempotent_and_reversible():
    value = extended(LONG_OUTPUT)
    assert value == '\\\\?\\' + LONG_OUTPUT
    assert extended(value) == value
    assert plain(value) == LONG_OUTPUT


def test_unc_share_keeps_server_and_share():
    value = extended(r'\\servidor\partilha\texto')
    assert value == r'\\?\UNC\servidor\partilha\texto'
    assert plain(value) == r'\\servidor\partilha\texto'


@pytest.mark.skipif(os.name == 'nt', reason='fora do Windows o caminho fica inalterado')
def test_longpath_is_noop_outside_windows(tmp_path):
    assert longpath(tmp_path) == tmp_path

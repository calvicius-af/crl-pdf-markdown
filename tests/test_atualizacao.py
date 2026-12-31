import json
import plistlib
import zipfile

import pytest

from crl_markdown import __version__, macos_app
from crl_markdown.atualizacao import apply, build, history, read_package, revert
from crl_markdown.novidades import linhas


@pytest.fixture
def installed(tmp_path):
    root = tmp_path / 'CRL-PDF-Markdown' / '0.4.0rc3'
    site = root / 'python' / 'Lib' / 'site-packages'
    package = site / 'crl_markdown'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('__version__ = "0.4.0rc3"\n', encoding='utf-8')
    (package / 'antigo.py').write_text('x = 1\n', encoding='utf-8')
    (root / 'distribuicao.json').write_text(json.dumps({'version': '0.4.0rc3', 'files': {
        'python/Lib/site-packages/crl_markdown/__init__.py': 'a', 'recursos/smoke.pdf': 'b'}}), encoding='utf-8')
    return root, site


def test_update_replaces_code_keeps_previous_and_can_revert(installed, tmp_path):
    root, site = installed
    package = build(tmp_path / 'pacote')
    record = apply(package, site)
    assert record['from_version'] == '0.4.0rc3' and record['version'] == __version__
    assert (site / 'crl_markdown/ensaio_completo.py').is_file()
    assert not (site / 'crl_markdown/antigo.py').exists()
    data = json.loads((root / 'distribuicao.json').read_text(encoding='utf-8'))
    assert data['files']['recursos/smoke.pdf'] == 'b'
    assert 'python/Lib/site-packages/crl_markdown/atualizacao.py' in data['files']
    assert data['codigo_versao'] == __version__
    assert (root / 'distribuicao.original.json').is_file()
    assert revert(site)['version'] == '0.4.0rc3'
    assert (site / 'crl_markdown/antigo.py').is_file()


def test_tampered_package_or_other_folder_is_refused(installed, tmp_path):
    _root, site = installed
    package = build(tmp_path / 'pacote')
    tampered = tmp_path / 'alterado.zip'
    with zipfile.ZipFile(package) as source, zipfile.ZipFile(tampered, 'w') as target:
        for item in source.infolist():
            data = source.read(item)
            if item.filename == 'crl_markdown/pipeline.py':
                data += b'\n# alterado\n'
            target.writestr(item, data)
    with pytest.raises(ValueError, match='alterado'):
        read_package(tampered)
    with pytest.raises(ValueError, match='instalação da aplicação CRL'):
        apply(package, tmp_path / 'outra' / 'python' / 'Lib' / 'site-packages')
    assert (site / 'crl_markdown/antigo.py').is_file()


@pytest.fixture
def mac(tmp_path):
    """A aplicação única, com a organização do pacote .app."""
    app = tmp_path / 'CRL.app'
    root = app / 'Contents/Resources/python'
    package = root / 'lib/python3.13/site-packages/crl_markdown'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('__version__ = "0.4.0rc12"\n', encoding='utf-8')
    (root / 'distribuicao.json').write_text(json.dumps({'version': '0.4.0rc12', 'files': {}}), encoding='utf-8')
    macos_app.write(app, '0.4.0rc12')
    return app, package.parent


def _plist(app):
    return plistlib.loads((app / 'Contents/Info.plist').read_bytes())


def test_no_mac_a_app_fica_no_mesmo_sitio_com_o_mesmo_nome_e_a_versao_nova(mac, tmp_path):
    app, site = mac
    record = apply(build(tmp_path / 'pacote'), site)
    assert record['from_version'] == '0.4.0rc12'
    plist = _plist(app)
    assert (plist['CFBundleName'], plist['CFBundleShortVersionString']) == ('CRL', __version__)
    icone = (app / 'Contents/Resources' / plist['CFBundleIconFile']).read_bytes()
    assert icone.startswith(b'icns') and int.from_bytes(icone[4:8], 'big') == len(icone)
    assert plist['CFBundleIdentifier'] == 'pt.crl.pdf-markdown'
    assert [a['version'] for a in history(site)] == [__version__]
    assert [p.name for p in tmp_path.glob('*.app')] == ['CRL.app']


def test_se_a_versao_nova_nao_se_montar_fica_a_que_estava(mac, tmp_path):
    app, site = mac
    source = tmp_path / 'codigo'
    source.mkdir()
    (source / '__init__.py').write_text('__version__ = "0.5.0"\n', encoding='utf-8')
    (source / 'macos_app.py').write_text('raise SystemExit("avaria")\n', encoding='utf-8')
    package = build(tmp_path / 'pacote', source)
    with pytest.raises(ValueError, match='ficou a versão que estava'):
        apply(package, site)
    assert 'rc12' in (site / 'crl_markdown/__init__.py').read_text(encoding='utf-8')
    assert _plist(app)['CFBundleShortVersionString'] == '0.4.0rc12' and history(site) == []
    assert [p.name for p in site.iterdir()] == ['crl_markdown']


def test_pacote_que_o_safari_descompactou_tambem_serve(mac, tmp_path):
    _app, site = mac
    folder = tmp_path / 'descompactado'
    with zipfile.ZipFile(build(tmp_path / 'pacote')) as archive:
        archive.extractall(folder)
    (folder / 'crl_markdown/.DS_Store').write_bytes(b'Finder')
    assert apply(folder / 'atualizacao.json', site)['version'] == __version__


def test_ficheiro_que_nao_e_pacote_diz_o_que_escolher(installed, tmp_path):
    _root, site = installed
    instalador = tmp_path / 'CRL-macos.zip'
    with zipfile.ZipFile(instalador, 'w') as archive:
        archive.writestr('LEIA.md', 'x')
    texto = tmp_path / 'nota.zip'
    texto.write_text('x', encoding='utf-8')
    for ficheiro in (instalador, texto):
        with pytest.raises(ValueError, match='não é um pacote de atualização'):
            apply(ficheiro, site)


def test_ao_abrir_diz_a_versao_a_origem_e_as_novidades():
    record = {'version': __version__, 'from_version': '0.4.0rc12', 'applied_utc': '20261230T200000Z'}
    texto = linhas(__version__, [record])
    assert texto[0] == f'CRL {__version__}, atualizada da 0.4.0rc12 em 30/12/2026.'
    assert len(texto) > 1  # cada versão entregue tem de dizer o que traz
    assert linhas(__version__)[0] == f'CRL {__version__}.'

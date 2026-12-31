"""Atualização do código da aplicação sem reinstalar.

O instalador tem cerca de 1 GB porque leva o Python, o Docling e os modelos.
Entre versões candidatas muda quase sempre só o código da aplicação (a pasta
`crl_markdown`, cerca de 1 MB). Um pacote de atualização é um ZIP com essa
pasta, os hashes de cada ficheiro e as versões das bibliotecas com que foi
ensaiado. Aplica-se na pasta do utilizador, sem administrador:

1. Confirma que a pasta é uma instalação CRL e que as bibliotecas instaladas
   são as mesmas do ensaio; se não forem, recusa e pede o instalador completo.
2. Confirma os hashes de todos os ficheiros do pacote.
3. Prepara a pasta nova ao lado, guarda a atual como `crl_markdown.anterior-…`
   e troca as duas. Uma falha a meio repõe a anterior.

O mesmo ZIP serve no Windows e no macOS. Aplica-se na janela principal, em «Aplicar
atualização…», ou executando-o com o Python instalado (no Windows, o ficheiro
«Atualizar CRL.cmd» faz isso). No macOS, a `.app` conserva o nome e o sítio.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import sysconfig
import zipfile
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from . import macos_app

MANIFEST = 'atualizacao.json'
PACKAGE = 'crl_markdown'
# Bibliotecas de que o código depende diretamente; têm de coincidir com o ensaio.
DEPENDENCIES = ('docling', 'docling-core', 'pdfplumber', 'pypdfium2', 'rapidocr', 'lxml', 'openpyxl')

MAIN = '''import sys
from crl_markdown.atualizacao import main_zip
raise SystemExit(main_zip(sys.argv[0], sys.argv[1:]))
'''


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _installed(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def build(destination: Path, source: Path | None = None, versions: dict | None = None) -> Path:
    """Cria o pacote a partir do código em `source` (por omissão, este pacote).

    `versions`: bibliotecas do ensaio; por omissão, as instaladas neste Python.
    """
    source = Path(source) if source else Path(__file__).resolve().parent
    files = {}
    destination.mkdir(parents=True, exist_ok=True)
    code = _package_version(source)
    target = destination / f'CRL-atualizacao-{code}.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts or path.suffix in {'.pyc', '.pyo'}:
                continue
            name = f'{PACKAGE}/{path.relative_to(source).as_posix()}'
            data = path.read_bytes()
            files[name] = _digest(data)
            archive.writestr(name, data)
        archive.writestr('__main__.py', MAIN)
        archive.writestr(MANIFEST, json.dumps({
            'schema': 1, 'version': code,
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'dependencies': {name: versions[name] if versions else _installed(name) for name in DEPENDENCIES},
            'files': files}, ensure_ascii=False, indent=2))
    return target


class _Folder:
    """O ZIP já descompactado: o Safari fá-lo sozinho e deixa só a pasta."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def read(self, name):
        return (self.path / name).read_bytes()

    def namelist(self):
        # O Finder deixa .DS_Store nas pastas que mostra; não fazem parte do pacote.
        return [p.relative_to(self.path).as_posix() for p in self.path.rglob('*')
                if p.is_file() and not p.name.startswith('.')]


def _open(path: Path):
    path = Path(path)
    if path.name == MANIFEST:
        return _Folder(path.parent)
    try:
        return zipfile.ZipFile(path)
    except zipfile.BadZipFile as error:
        raise ValueError('O ficheiro escolhido não é um pacote de atualização CRL.') from error


def read_package(path: Path) -> dict:
    with _open(path) as archive:
        if MANIFEST not in archive.namelist():
            raise ValueError('O ficheiro escolhido não é um pacote de atualização CRL. '
                             'Escolha o ficheiro CRL-atualizacao-VERSAO.zip.')
        manifest = json.loads(archive.read(MANIFEST))
        names = {n for n in archive.namelist() if n.startswith(PACKAGE + '/') and not n.endswith('/')}
        if names != set(manifest['files']):
            raise ValueError('O pacote de atualização está incompleto ou foi alterado.')
        for name, digest in manifest['files'].items():
            if _digest(archive.read(name)) != digest:
                raise ValueError(f'O pacote de atualização foi alterado: {name}.')
    return manifest


def installation(site=None) -> tuple[Path, Path]:
    """Pasta da instalação e site-packages do Python que corre este código."""
    if site is None:
        site = Path(sys.prefix) / 'Lib' / 'site-packages' if sys.platform == 'win32' else sysconfig.get_path('purelib')
    site = Path(site)
    root = site.parents[2]
    if not (root / 'distribuicao.json').is_file() or not (site / PACKAGE).is_dir():
        raise ValueError('Esta pasta não é uma instalação da aplicação CRL. '
                         'Execute a atualização com o Python da aplicação instalada.')
    return root, site


def apply(package: Path, site=None, *, check_dependencies=True) -> dict:
    manifest = read_package(package)
    root, site = installation(site)
    if check_dependencies:
        different = {name: (expected, _installed(name)) for name, expected in manifest['dependencies'].items()
                     if expected and _installed(name) != expected}
        if different:
            listed = ', '.join(f'{n} {have or "ausente"} (esperado {want})' for n, (want, have) in different.items())
            raise ValueError('As bibliotecas instaladas não são as do ensaio desta atualização: '
                             f'{listed}. Use o instalador completo.')
    current = site / PACKAGE
    from_version = _package_version(current)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    staging = site / f'{PACKAGE}.novo-{stamp}'
    previous = site / f'{PACKAGE}.anterior-{from_version}-{stamp}'
    with _open(package) as archive:
        for name in manifest['files']:
            target = staging / name.removeprefix(PACKAGE + '/')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    try:
        current.rename(previous)
    except OSError as error:
        shutil.rmtree(staging, ignore_errors=True)
        raise ValueError('Feche a aplicação CRL antes de atualizar e tente de novo.') from error
    try:
        staging.rename(current)
        _refresh_bundle(root, current)
    except BaseException:
        if current.exists():
            current.rename(staging)
        previous.rename(current)
        shutil.rmtree(staging, ignore_errors=True)
        raise
    record = {'version': manifest['version'], 'from_version': from_version, 'applied_utc': stamp,
              'previous_folder': previous.name, 'package_sha256': _digest(Path(package).read_bytes())}
    _record_distribution(root, site, record)
    return record


def _refresh_bundle(root: Path, code: Path):
    """No macOS, a versão nova escreve o seu próprio arranque e o número que o Finder mostra."""
    app, script = macos_app.bundle(root), code / 'macos_app.py'
    if app and script.is_file():
        result = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', str(script), str(app)],
                                capture_output=True, text=True, encoding='utf-8')
        if result.returncode:
            raise ValueError('Não foi possível atualizar a aplicação; ficou a versão que estava. '
                             + result.stderr.strip()[-300:])


def history(site=None) -> list[dict]:
    """Atualizações já aplicadas a esta instalação; vazio se não houver registo."""
    try:
        root, _site = installation(site)
        return json.loads((root / 'distribuicao.json').read_text(encoding='utf-8')).get('atualizacoes', [])
    except (ValueError, OSError):
        return []


def reopen_when_closed() -> bool:
    """No macOS, volta a abrir a aplicação quando este processo terminar."""
    app = macos_app.bundle(Path(sys.prefix))
    if sys.platform != 'darwin' or app is None:
        return False
    subprocess.Popen(['/bin/sh', '-c', 'while kill -0 "$1" 2>/dev/null; do sleep 0.3; done; open "$2"',
                      'crl', str(os.getpid()), str(app)], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def revert(site=None) -> dict:
    """Repõe a versão anterior guardada pela última atualização."""
    root, site = installation(site)
    previous = sorted(site.glob(f'{PACKAGE}.anterior-*'), key=lambda p: p.name.rsplit('-', 1)[-1])
    if not previous:
        raise ValueError('Não há versão anterior guardada para repor.')
    current = site / PACKAGE
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    discarded = site / f'{PACKAGE}.revertida-{_package_version(current)}-{stamp}'
    current.rename(discarded)
    previous[-1].rename(current)
    _refresh_bundle(root, current)
    record = {'version': _package_version(current), 'reverted_utc': stamp, 'discarded_folder': discarded.name}
    _record_distribution(root, site, record)
    return record


def _package_version(folder: Path) -> str:
    for line in (folder / '__init__.py').read_text(encoding='utf-8').splitlines():
        if line.startswith('__version__'):
            return line.split('=', 1)[1].strip().strip('"\'')
    return 'desconhecida'


def _record_distribution(root: Path, site: Path, record: dict):
    """O ensaio da instalação passa a aceitar os ficheiros da versão aplicada."""
    path = root / 'distribuicao.json'
    original = root / 'distribuicao.original.json'
    if not original.exists():
        shutil.copy2(path, original)
    data = json.loads(path.read_text(encoding='utf-8'))
    prefix = site.relative_to(root).as_posix() + f'/{PACKAGE}/'
    files = {k: v for k, v in data['files'].items() if not k.startswith(prefix)}
    for file in sorted((site / PACKAGE).rglob('*')):
        if file.is_file() and '__pycache__' not in file.parts:
            files[file.relative_to(root).as_posix()] = _digest(file.read_bytes())
    data['files'] = files
    data.setdefault('atualizacoes', []).append(record)
    data['codigo_versao'] = _package_version(site / PACKAGE)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temporary, path)


def main_zip(package, argv):
    """Executado como `python CRL-atualizacao-….zip`, com o Python instalado."""
    try:
        record = apply(Path(package).resolve())
    except ValueError as error:
        print(f'A atualização não foi aplicada: {error}')
        return 1
    print(f"Atualização aplicada: {record['from_version']} -> {record['version']}. "
          'Pode abrir a aplicação CRL.')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--criar', type=Path, metavar='PASTA', help='Criar o pacote nesta pasta')
    action.add_argument('--aplicar', type=Path, metavar='ZIP', help='Aplicar um pacote a esta instalação')
    action.add_argument('--reverter', action='store_true', help='Repor a versão anterior')
    args = parser.parse_args(argv)
    try:
        if args.criar:
            print(build(args.criar))
        elif args.aplicar:
            print(json.dumps(apply(args.aplicar), ensure_ascii=False))
        else:
            print(json.dumps(revert(), ensure_ascii=False))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

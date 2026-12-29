"""Bloqueios locais libertados pelo sistema mesmo quando a aplicação termina."""

import os
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def exclusive(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as handle:
        # Bloquear o primeiro byte, mesmo num ficheiro vazio (o Windows permite-o).
        # Escrever antes de bloquear falha se outro processo já tiver o bloqueio.
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError(
                f'Esta pasta está a ser usada por outra operação: {path.parent}. '
                'Aguarde que termine ou feche a outra janela e tente novamente.'
            ) from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == 'nt':
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)

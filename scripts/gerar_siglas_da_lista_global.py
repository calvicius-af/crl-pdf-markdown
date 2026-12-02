"""Gera o siglas.csv da nomeação a partir da lista_siglas_global.

As regras estão em `crl_markdown.siglas_lista`, para a aplicação instalada as
usar sem a pasta scripts. O comando recusa substituir um ficheiro de saída
existente.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from crl_markdown.siglas_lista import (  # noqa: F401
    DESATIVADA,
    OBRIGATORIAS,
    ORIGEM,
    ORIGEM_ROTULO,
    PRIORIDADE,
    SAIDA,
    converter,
    escrever,
    escrever_manifesto,
    ler_lista,
    nivel,
    texto_relatorio,
)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("lista", type=Path, help="lista_siglas_global.csv (separador ;)")
    p.add_argument("--saida", type=Path, default=Path("siglas.proposta.csv"))
    p.add_argument("--manifesto", type=Path, help="escreve também o manifesto JSON")
    args = p.parse_args(argv)
    linhas, relatorio = converter(ler_lista(args.lista), args.lista.name)
    escrever(linhas, args.saida)
    if args.manifesto:
        escrever_manifesto(args.lista, args.saida, relatorio, args.manifesto)
    print(texto_relatorio(relatorio))
    print(f"Escrito: {args.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

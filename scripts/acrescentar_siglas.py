"""Acrescenta à lista_siglas_global as siglas novas e as decisões da equipa, e regera o siglas.csv.

Entradas (as duas escritas pela recolha, ao lado do registo):

1. `--novas siglas_novas.csv`: entidades fora da lista que receberam sigla por
   regra. Entram todas, sem revisão (decisão de 2026-11-27), com um
   `id_entidade` NOM-NNNN. Uma entidade que já esteja na lista não se repete.
2. `--decisoes siglas_pendentes.csv`: siglas que bloqueiam documentos. Só as
   linhas com `aprovar` na coluna `decisao` contam. A entidade é a do
   `id_entidade` da linha ou, sem ele, a de nome com a mesma grafia exata
   (Mosteiro e Mosteirô são diferentes), ou a que tem esse nome como rótulo
   CRL. A sigla aprovada passa a ser a dela, sem pendentes em `revisao`; outras
   entidades com a mesma grafia e outra sigla ficam `Desativada`. Se a sigla
   aprovada já pertence a outra entidade, o nome entra como rótulo dela e o
   registo genérico fica `Desativada` (a sigla nunca se duplica). Um nome fora
   da lista cuja sigla já pertence a uma só entidade entra como rótulo dela;
   senão, entra como entidade nova.
3. `--diario decisoes_siglas.csv`: o diário de decisões de uma pasta de
   trabalho RNC. As decisões aplicadas na estação passam para a semente pela
   ordem e com a data em que foram tomadas. Integrar o mesmo diário duas vezes
   não muda nada.

Por omissão, a lista é a semente que vai dentro da aplicação
(`src/crl_markdown/vocabularios/lista_siglas_global.csv`), a única no
repositório. A lista é reescrita no mesmo sítio, e cada `--siglas` indicado (com o manifesto
ao lado) é regerado a partir dela.

As regras estão em `crl_markdown.siglas_decisoes`, que a janela «Aprovar siglas
pendentes…» da aplicação também usa.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from crl_markdown.siglas_decisoes import (  # noqa: E402,F401
    APROVAR,
    _escrever_lista,
    _ler,
    aplicar,
    reaplicar_diario,
    regerar,
)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lista", type=Path, default=RAIZ / "src/crl_markdown/vocabularios/lista_siglas_global.csv")
    p.add_argument("--novas", type=Path, help="siglas_novas.csv escrito pela recolha")
    p.add_argument("--decisoes", type=Path, help="siglas_pendentes.csv com a coluna decisao preenchida")
    p.add_argument("--diario", type=Path,
                   help="decisoes_siglas.csv de uma pasta de trabalho, para integrar as decisões na semente")
    p.add_argument("--siglas", type=Path, action="append", default=[],
                   help="siglas.csv a regerar (repetir para vários)")
    args = p.parse_args(argv)
    if not args.novas and not args.decisoes and not args.diario:
        p.error("indicar --novas, --decisoes, --diario ou vários")
    campos, lista, fim = _ler(args.lista)
    novas = _ler(args.novas)[1] if args.novas else []
    decisoes = _ler(args.decisoes)[1] if args.decisoes else []
    do_diario = reaplicar_diario(lista, _ler(args.diario)[1]) if args.diario else None
    rel = aplicar(lista, novas, decisoes, date.today().isoformat())
    if do_diario:
        # As decisões do diário contam nos totais e no diagnóstico.
        for chave in ("aprovadas", "rotulos", "desativadas", "conflitos"):
            rel[chave] = do_diario[chave] + rel[chave]
    _escrever_lista(args.lista, campos, lista, fim)
    print(f"Entidades novas acrescentadas: {len(rel['acrescentadas'])}; já na lista: {len(rel['ja_na_lista'])}.")
    print(f"Decisões aprovadas: {len(rel['aprovadas'])}; nomes acrescentados como rótulo: {len(rel['rotulos'])}; "
          f"linhas desativadas: {len(rel['desativadas'])}; "
          f"linhas ignoradas (sem aprovar ou incompletas): {rel['ignoradas']}.")
    for sigla, nome, ids in rel["conflitos"]:
        print(f"  NÃO APLICADA: {sigla} para «{nome}» pertence a várias entidades ({', '.join(ids)})")
    for ident, sigla, nome in rel["acrescentadas"] + rel["aprovadas"] + rel["rotulos"]:
        print(f"  {ident}: {sigla} = {nome}")
    if args.siglas:
        print(regerar(args.lista, args.siglas))
    else:
        print("Nenhum --siglas indicado: o siglas.csv não foi regerado.")
    if do_diario is not None:
        if do_diario["nao_reaplicadas"]:
            print(f"Diário integrado com {len(do_diario['nao_reaplicadas'])} decisão(ões) por resolver:")
            for aberta in do_diario["nao_reaplicadas"]:
                print(f"  POR RESOLVER: {aberta['sigla']} para «{aberta['nome']}» "
                      f"(decidida a {aberta['data']}): {aberta['motivo']}")
            return 2
        print(f"Diário integrado sem decisões por resolver: {args.diario}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Escolhe uma amostra estratificada e reprodutível dos PDF da pasta irct.

Cria ligações simbólicas em amostra/<subpasta>/, sem copiar nem alterar os
originais. Uso: escolher_amostra.py <pasta irct> <pasta amostra> <número>
"""
import sys
from pathlib import Path

# Peso de cada subpasta na amostra (soma 1).
ESTRATOS = {
    "convencoes/PRI": 0.50,
    "convencoes/APU": 0.17,
    "convencoes/SPE": 0.08,
    "portarias_extensao": 0.17,
    "acordos_adesao": 0.08,
}


def espalhados(itens, n):
    """n itens igualmente espaçados na lista ordenada (sempre os mesmos)."""
    if n >= len(itens):
        return itens
    passo = len(itens) / n
    return [itens[int(i * passo)] for i in range(n)]


def main(origem, destino, total):
    origem, destino = Path(origem), Path(destino)
    if destino.exists():
        for ligacao in destino.rglob("*.pdf"):
            ligacao.unlink()
    escolhidos = 0
    for pasta, peso in ESTRATOS.items():
        pdfs = sorted((origem / pasta).glob("*.pdf"))
        n = max(1, round(total * peso)) if pdfs else 0
        for pdf in espalhados(pdfs, n):
            alvo = destino / pasta / pdf.name
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.symlink_to(pdf.resolve())
            escolhidos += 1
        print(f"{pasta}: {min(n, len(pdfs))} de {len(pdfs)}")
    print(f"Amostra: {escolhidos} PDF em {destino}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))

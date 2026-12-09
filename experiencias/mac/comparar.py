"""Resumo das variantes: tempo, estados e diferenças em relação a main_torch.

Escreve saidas/resultado.md. Uso: comparar.py <pasta saidas> <tempos.csv>
"""
import csv
import json
import sys
from pathlib import Path

REFERENCIA = "main_torch"


def documentos(saida):
    manifesto = saida / "_auditoria" / "manifest.json"
    if not manifesto.is_file():
        return None
    resultado = {}
    for d in json.loads(manifesto.read_text("utf-8"))["documents"]:
        chave = d.get("relative_source") or d.get("source")
        md = saida / Path(chave).with_suffix(".md") if d.get("relative_source") else None
        resultado[chave] = {
            "estado": d.get("quality_status") or d.get("state"),
            "falhou": d.get("state") == "falhou",
            "erros": sorted((f["rule"], f.get("message")) for f in d.get("findings", [])
                            if f.get("severity") == "error"),
            "achados": sorted((f["rule"], f.get("message"), f.get("severity"))
                              for f in d.get("findings", [])),
            "completude": (d.get("completeness") or {}).get("veredicto"),
            "md": md.read_text("utf-8") if md and md.is_file() else None,
        }
    return resultado


def main(saidas, tempos_csv):
    saidas = Path(saidas)
    tempos = {}
    with open(tempos_csv, encoding="utf-8") as f:
        for linha in csv.DictReader(f, delimiter=";"):
            tempos[linha["variante"]] = (int(linha["segundos"]), int(linha["pdf"]))  # o último conta
    ref = documentos(saidas / REFERENCIA)
    linhas = ["# Resultado do teste local", "",
              f"Referência para as diferenças: {REFERENCIA}.", "",
              "| Variante | Tempo | s/PDF | Sem alertas | A rever | Bloqueados | Falhas"
              " | Erros | MD igual à ref. | Achados iguais à ref. |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for nome, (segundos, pdfs) in tempos.items():
        docs = documentos(saidas / nome)
        if docs is None:
            linhas.append(f"| {nome} | {segundos} s | | sem manifesto | | | | | | |")
            continue
        estados = [d["estado"] for d in docs.values()]
        erros = sum(len(d["erros"]) for d in docs.values())
        md_igual = achados_iguais = "n/d"
        if ref is not None:
            comuns = [k for k in docs if k in ref]
            md_igual = f"{sum(docs[k]['md'] == ref[k]['md'] for k in comuns)}/{len(comuns)}"
            achados_iguais = f"{sum(docs[k]['achados'] == ref[k]['achados'] for k in comuns)}/{len(comuns)}"
        linhas.append(
            f"| {nome} | {segundos} s | {segundos / max(1, pdfs):.1f} | {estados.count('passed')}"
            f" | {estados.count('review')} | {estados.count('blocked')}"
            f" | {sum(d['falhou'] for d in docs.values())} | {erros} | {md_igual} | {achados_iguais} |")
    linhas += ["", "Sem alertas, a rever e bloqueados são os estados automáticos de cada documento.",
               "Erros: achados de gravidade erro (por exemplo, tabelas e montantes)."]
    destino = saidas / "resultado.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))
    print(f"\nGuardado em {destino}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

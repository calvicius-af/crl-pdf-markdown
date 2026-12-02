"""Janela «Aprovar siglas pendentes…»: decidir na aplicação as siglas que bloqueiam documentos.

A recolha escreve `0_gestao/catalogo/siglas_pendentes.csv`. Aqui a equipa vê
cada entidade pendente, confirma ou corrige a sigla e aplica as decisões com
`siglas_decisoes.aplicar_na_pasta`, sem a pasta scripts nem o Excel. A
organização dos PDFs corre a seguir, pela janela principal.
"""

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import settings, siglas_decisoes

APROVAR = "aprovar"
EXPLICACAO = (
    "Estas entidades bloqueiam documentos porque a sigla está por confirmar. Seleccione uma linha, "
    "confirme ou corrija a sigla e carregue em «Aprovar com esta sigla». No fim, carregue em «Aplicar "
    "decisões e organizar»: as decisões ficam no diário da pasta de trabalho, as siglas da pasta "
    "são geradas de novo, a versão anterior fica guardada e os PDFs são organizados de novo.")


def resumo_documentos(documentos: str) -> str:
    chaves = documentos.split()
    if not chaves:
        return "nenhum documento indicado"
    return "1 documento" if len(chaves) == 1 else f"{len(chaves)} documentos"


def texto_resultado(rel: dict) -> str:
    """Mensagem final, em linguagem simples, a partir do relatório de `aplicar_na_pasta`."""
    linhas = [f"Siglas aprovadas: {len(rel['aprovadas'])}."]
    if rel["rotulos"]:
        linhas.append(f"Nomes associados a uma entidade que já tinha essa sigla: {len(rel['rotulos'])}.")
    if rel["desativadas"]:
        linhas.append(f"Registos antigos substituídos: {len(rel['desativadas'])}.")
    for sigla, nome, ids in rel["conflitos"]:
        linhas.append(f"Não aplicada: a sigla {sigla} para «{nome}» já pertence a várias entidades "
                      f"({', '.join(ids)}). Escolha outra sigla.")
    if rel.get("nao_reaplicadas"):
        linhas.append(siglas_decisoes.texto_por_resolver(
            [{"data": d, "nome": n, "sigla": s, "motivo": m} for d, n, s, m in rel["nao_reaplicadas"]]))
    if rel.get("pasta_anteriores"):
        linhas.append(f"Versão anterior guardada em:\n{rel['pasta_anteriores']}")
    return "\n".join(linhas)


class SiglasWindow:
    def __init__(self, parent, workspace: Path, on_applied=None):
        self.workspace = Path(workspace)
        self.on_applied = on_applied
        self.linhas = siglas_decisoes.ler_pendentes(self.workspace)
        for linha in self.linhas:
            # Uma decisão escrita no Excel conta como ponto de partida.
            linha["decisao"] = APROVAR if linha["decisao"].casefold() in siglas_decisoes.APROVAR else ""
        self.window = window = tk.Toplevel(parent)
        window.title("Aprovar siglas pendentes")
        window.geometry("980x560")
        window.minsize(760, 420)
        window.transient(parent)
        ttk.Label(window, text=EXPLICACAO, wraplength=940, justify="left").pack(fill="x", padx=12, pady=(12, 6))

        tabela = ttk.Frame(window)
        tabela.pack(fill="both", expand=True, padx=12)
        colunas = ("decisao", "nome", "sigla", "documentos", "atencao")
        self.tree = ttk.Treeview(tabela, columns=colunas, show="headings", selectmode="browse")
        for coluna, titulo, largura, esticar in (
                ("decisao", "Decisão", 90, False), ("nome", "Entidade", 360, True),
                ("sigla", "Sigla", 170, False), ("documentos", "Documentos", 110, False),
                ("atencao", "Atenção", 220, True)):
            self.tree.heading(coluna, text=titulo)
            self.tree.column(coluna, width=largura, stretch=esticar)
        barra = ttk.Scrollbar(tabela, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=barra.set)
        self.tree.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _event: self._mostrar())

        editar = ttk.Frame(window, padding=(12, 8))
        editar.pack(fill="x")
        ttk.Label(editar, text="Sigla:").pack(side="left")
        self.sigla = tk.StringVar()
        entrada = ttk.Entry(editar, textvariable=self.sigla, width=30)
        entrada.pack(side="left", padx=(6, 8))
        entrada.bind("<Return>", lambda _event: self._aprovar())
        ttk.Button(editar, text="Aprovar com esta sigla", command=self._aprovar).pack(side="left")
        ttk.Button(editar, text="Deixar pendente", command=self._retirar).pack(side="left", padx=(8, 0))
        self.detalhe = ttk.Label(window, text="", wraplength=940, justify="left", padding=(12, 0))
        self.detalhe.pack(fill="x")

        fundo = ttk.Frame(window, padding=12)
        fundo.pack(fill="x")
        ttk.Label(fundo, text="Responsável:").pack(side="left")
        self.responsavel = tk.StringVar(value=settings.reviewer())
        ttk.Entry(fundo, textvariable=self.responsavel, width=28).pack(side="left", padx=(6, 0))
        ttk.Button(fundo, text="Fechar", command=window.destroy).pack(side="right")
        self.aplicar_botao = ttk.Button(fundo, text="Aplicar decisões e organizar", command=self._aplicar)
        self.aplicar_botao.pack(side="right", padx=(0, 8))

        for indice, linha in enumerate(self.linhas):
            self.tree.insert("", "end", iid=str(indice), values=self._valores(linha))
        if self.linhas:
            self.tree.selection_set("0")
            self.tree.focus("0")
        entrada.focus_set()

    def _valores(self, linha):
        return ("Aprovar" if linha["decisao"] == APROVAR else "Pendente", linha["nome"], linha["sigla"],
                resumo_documentos(linha["documentos"]), linha["atencao"])

    def _atual(self):
        selecao = self.tree.selection()
        return (int(selecao[0]), self.linhas[int(selecao[0])]) if selecao else (None, None)

    def _mostrar(self):
        _indice, linha = self._atual()
        if linha is None:
            return
        self.sigla.set(linha["sigla"])
        documentos = linha["documentos"].split()
        texto = "Documentos bloqueados: " + (", ".join(documentos) if documentos else "não indicados")
        if linha["id_entidade"]:
            texto += f"\nEntidade na lista de siglas: {linha['id_entidade']}"
        if linha["atencao"]:
            texto += f"\nAtenção: {linha['atencao']}"
        self.detalhe.configure(text=texto)

    def _atualizar(self, indice, linha):
        self.tree.item(str(indice), values=self._valores(linha))
        seguinte = indice + 1
        if seguinte < len(self.linhas):
            self.tree.selection_set(str(seguinte))
            self.tree.see(str(seguinte))

    def _aprovar(self):
        indice, linha = self._atual()
        if linha is None:
            return
        sigla = self.sigla.get().strip()
        erro = siglas_decisoes.validar_sigla(sigla)
        if erro:
            messagebox.showwarning("Sigla por corrigir", erro, parent=self.window)
            return
        linha.update(sigla=sigla, decisao=APROVAR)
        self._atualizar(indice, linha)

    def _retirar(self):
        indice, linha = self._atual()
        if linha is not None:
            linha["decisao"] = ""
            self._atualizar(indice, linha)

    def _aplicar(self):
        aprovadas = [linha for linha in self.linhas if linha["decisao"] == APROVAR]
        if not aprovadas:
            messagebox.showinfo("Nada a aplicar", "Aprove pelo menos uma sigla.", parent=self.window)
            return
        responsavel = self.responsavel.get().strip()
        if not responsavel:
            messagebox.showwarning("Falta o responsável", "Escreva quem toma estas decisões.", parent=self.window)
            return
        if not messagebox.askyesno(
                "Aplicar decisões",
                f"Aprovar {len(aprovadas)} sigla(s) e organizar de novo os PDFs?\n\n"
                "As decisões ficam no diário da pasta de trabalho e as siglas são geradas de novo; "
                "a versão anterior fica guardada.",
                parent=self.window):
            return
        try:
            rel = siglas_decisoes.aplicar_na_pasta(self.workspace, self.linhas, responsavel=responsavel)
        except (ValueError, OSError) as error:
            messagebox.showerror("Decisões não aplicadas", str(error), parent=self.window)
            return
        settings.remember_reviewer(responsavel)
        messagebox.showinfo("Decisões aplicadas", texto_resultado(rel), parent=self.window)
        self.window.destroy()
        if self.on_applied and rel["aplicadas"]:
            self.on_applied(rel)


def open_siglas_window(parent, workspace: Path, on_applied=None):
    """Abre a janela, ou explica porque não há nada a decidir."""
    if not siglas_decisoes.ler_pendentes(workspace):
        messagebox.showinfo(
            "Sem siglas pendentes",
            "Não há siglas por confirmar nesta pasta de trabalho.\n\nAs pendências aparecem depois de "
            "«Recolher PDFs», no ficheiro 0_gestao\\catalogo\\siglas_pendentes.csv.", parent=parent)
        return None
    return SiglasWindow(parent, workspace, on_applied)

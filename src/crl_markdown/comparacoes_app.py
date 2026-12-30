"""Janela «Comparar versões»: o percurso completo, com as funções dos comandos.

Mostra uma linha por revisão global e o passo em que está. O trabalho demorado corre na
operação da janela principal, que mostra o progresso, o registo e as falhas.
"""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import comparacoes
from .extracoes import AREA

EXPLICACAO = (
    "Cada linha é uma revisão global do ano. Percurso: preparar as pastas, pôr em cada uma a versão completa "
    "anterior, converter o que falta, conferir, confirmar que os dois textos são integrais e comparar. "
    "Sem linhas selecionadas, converter, comparar e marcar aplicam-se a todas.")
COLUNAS = (("pasta", "Convenção", 280, True), ("estado", "Situação", 330, True),
           ("ficheiros_anteriores", "Versão anterior na pasta", 190, True),
           ("versao_anterior_indice", "Documento a procurar (índice)", 220, True),
           ("textos_integrais", "Textos integrais", 110, False))


class ComparacoesWindow:
    """`correr(titulo, trabalho, depois)` executa `trabalho(registar, evento)` fora da janela
    e chama `depois(resultado)` nela, só se tudo tiver corrido bem."""

    def __init__(self, parent, workspace: Path, correr, *, opcoes, textos=(), abrir=None, conferir=None):
        self.workspace, self._executar, self.opcoes = Path(workspace), correr, opcoes
        self.textos, self.abrir, self.conferir = textos, abrir, conferir
        self.linhas = []
        self.window = window = tk.Toplevel(parent)
        window.title("Comparar versões")
        window.geometry("1200x600")
        window.minsize(940, 440)
        window.columnconfigure(0, weight=1)
        window.rowconfigure(1, weight=1)
        explicacao = ttk.Label(window, text=EXPLICACAO, wraplength=1080, justify="left")
        explicacao.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        tabela = ttk.Frame(window)
        tabela.grid(row=1, column=0, sticky="nsew", padx=12)
        tabela.columnconfigure(0, weight=1)
        tabela.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(tabela, columns=[c[0] for c in COLUNAS], show="headings", selectmode="extended")
        for coluna, titulo, largura, esticar in COLUNAS:
            self.tree.heading(coluna, text=titulo)
            self.tree.column(coluna, width=largura, stretch=esticar)
        barra = ttk.Scrollbar(tabela, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=barra.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")
        self.resumo = tk.StringVar(value="A ler as pastas…")
        ttk.Label(window, textvariable=self.resumo, wraplength=1080, justify="left").grid(
            row=2, column=0, sticky="ew", padx=12, pady=6)
        botoes = ttk.Frame(window, padding=(8, 0, 8, 12))
        botoes.grid(row=3, column=0, sticky="ew")
        self.botoes = {}
        for indice, (texto, comando) in enumerate((
                ("1. Preparar pastas…", self.preparar), ("2. Escolher versão anterior…", self.escolher),
                ("3. Converter o que falta", self.converter), ("4. Conferir as conversões…", self.abrir_conferencia),
                ("5. Confirmar textos integrais…", self.confirmar), ("6. Comparar", self.comparar),
                ("7. Marcar no MAXQDA…", self.marcar), ("Abrir pasta", self.abrir_pasta))):
            linha, coluna = divmod(indice, 4)
            botoes.columnconfigure(coluna, weight=1, uniform="botoes")
            self.botoes[texto] = ttk.Button(botoes, text=texto, command=comando)
            self.botoes[texto].grid(row=linha, column=coluna, sticky="ew", padx=4, pady=3)
        window.bind("<Configure>", lambda e: explicacao.configure(wraplength=max(400, e.width - 40))
                    if e.widget is window else None)
        self.atualizar()

    def correr(self, titulo, trabalho, depois):
        # Se a janela foi fechada entretanto, o trabalho fica feito mas não há onde o mostrar.
        self._executar(titulo, trabalho, lambda resultado: self.window.winfo_exists() and depois(resultado))

    # Leitura ---------------------------------------------------------------------

    def atualizar(self, _resultado=None):
        self.correr("A ler as pastas de comparação",
                    lambda registar, evento: comparacoes.preparar(self.workspace, textos=self.textos), self._mostrar)

    def _mostrar(self, linhas):
        self.linhas = linhas
        escolhidas = set(self.tree.selection())
        self.tree.delete(*self.tree.get_children())
        for numero, linha in enumerate(linhas):
            identificador = linha["pasta"] or f"por_nomear_{numero}"
            valores = {**linha, "pasta": linha["pasta"] or linha["titulo"],
                       "estado": comparacoes.ESTADOS[linha["estado"]]}
            if linha.get("aviso_indice"):
                valores["versao_anterior_indice"] = "; ".join(
                    filter(None, (linha["versao_anterior_indice"], linha["aviso_indice"])))
            self.tree.insert("", "end", iid=identificador, values=[valores.get(c[0]) or "" for c in COLUNAS])
        self.tree.selection_set([i for i in escolhidas if self.tree.exists(i)])
        self.resumo.set("  ".join(comparacoes.texto_resumo(linhas, aplicar=True).splitlines()[:8]))

    def _selecionadas(self, uma=False) -> list[str]:
        nomes = [i for i in self.tree.selection() if not i.startswith("por_nomear_")
                 and (self.workspace / comparacoes.PASTA / i).is_dir()]
        if uma and len(nomes) != 1:
            messagebox.showinfo("Escolha uma convenção", "Selecione uma só linha, com a pasta já preparada.",
                                parent=self.window)
            return []
        if not uma and self.tree.selection() and not nomes:
            messagebox.showinfo("Pastas por preparar", "As linhas selecionadas ainda não têm pasta. "
                                "Use primeiro «Preparar pastas…».", parent=self.window)
            raise _Cancelado
        return nomes

    # Percurso --------------------------------------------------------------------

    def preparar(self):
        def perguntar(linhas):
            self._mostrar(linhas)
            texto = comparacoes.texto_resumo(linhas, aplicar=True).splitlines()
            if len(texto) > 25:
                texto = [*texto[:25], "…"]
            if messagebox.askyesno("Preparar pastas", "\n".join(texto) + "\n\nNada é apagado, movido nem substituído. "
                                   "Criar as pastas em falta e copiar as versões anteriores que a equipa já tem?",
                                   parent=self.window):
                self.correr("A preparar as pastas de comparação", aplicar, self._mostrar)

        def aplicar(registar, evento):
            linhas = comparacoes.preparar(self.workspace, aplicar=True, textos=self.textos)
            registar(comparacoes.texto_resumo(linhas, aplicar=True))
            return linhas
        self.correr("A simular a preparação das pastas",
                    lambda registar, evento: comparacoes.preparar(self.workspace, textos=self.textos), perguntar)

    def escolher(self):
        nomes = self._selecionadas(uma=True)
        if not nomes:
            return
        pasta = self.workspace / comparacoes.PASTA / nomes[0]
        ficheiro = filedialog.askopenfilename(parent=self.window, title="PDF da versão completa anterior",
                                              initialdir=pasta, filetypes=[("PDF", "*.pdf")])
        if not ficheiro:
            return
        ficheiro = Path(ficheiro)

        def trabalho(registar, evento):
            alvo = ficheiro
            if ficheiro.resolve().parent != pasta.resolve():
                from .naming import _copy_verified
                from .recolha import sha256_ficheiro
                alvo = pasta / ficheiro.name
                _copy_verified(ficheiro, alvo, sha256_ficheiro(ficheiro))
                registar(f"{ficheiro.name} copiado para {pasta.name}.")
            comparacoes.escolher(pasta, alvo)
            registar(f"{pasta.name}: a versão anterior é {alvo.name}.")
        self.correr("A registar a versão anterior", trabalho, self.atualizar)

    def converter(self):
        nomes = self._pedir()
        if nomes is not None:
            self.correr("A converter as versões a comparar", lambda registar, evento: comparacoes.converter(
                self.workspace, self.opcoes(), pastas=nomes, textos=self.textos, progresso=evento), self.atualizar)

    def abrir_conferencia(self):
        area = self.workspace / AREA
        if not (area / "_auditoria/manifest.json").is_file():
            messagebox.showinfo("Conferir", "Ainda não há versões convertidas para comparação. "
                                "As convenções do ano conferem-se em «Conferir / aprovar…».", parent=self.window)
        else:
            self.conferir(area)

    def confirmar(self):
        nomes = self._pedir()
        if nomes is None:
            return
        if not nomes:
            messagebox.showinfo("Confirmar textos integrais", "Selecione as convenções que confirmou.", parent=self.window)
            return
        if messagebox.askyesno("Confirmar textos integrais", "\n".join(nomes[:15]) + ("\n…" if len(nomes) > 15 else "")
                               + "\n\nConfirma que, em cada uma, os dois PDF são textos integrais da mesma convenção? "
                               "Só com esta confirmação uma cláusula sem par é dada como nova ou eliminada.",
                               parent=self.window):
            def trabalho(registar, evento):
                for nome in nomes:
                    comparacoes.escolher(self.workspace / comparacoes.PASTA / nome, integrais=True)
                    registar(f"{nome}: textos integrais confirmados.")
            self.correr("A registar a confirmação", trabalho, self.atualizar)

    def comparar(self):
        nomes = self._pedir()
        if nomes is None:
            return
        feitas = [linha["pasta"] for linha in self.linhas if linha["estado"] in ("comparada", "desatualizada")
                  and (not nomes or linha["pasta"] in nomes)]
        substituir = False
        if feitas:
            substituir = messagebox.askyesnocancel(
                "Comparações já feitas", f"{len(feitas)} já têm resultado. Refazer e substituir os ficheiros dessas "
                "comparações? Com «Não», só se comparam as que faltam.", parent=self.window)
            if substituir is None:
                return

        def trabalho(registar, evento):
            resultados = comparacoes.comparar_tudo(self.workspace, pastas=nomes, substituir=substituir,
                                                   textos=self.textos, progresso=registar, evento=evento.event)
            comparacoes.preparar(self.workspace, aplicar=True, copiar=False, textos=self.textos)
            return resultados

        def fim(resultados):
            falhas = [r for r in resultados if r["estado"] == "falhou"]
            feitas = sum(bool(r.get("resumo")) for r in resultados)
            texto = f"Comparações feitas: {feitas}. Por fazer: {len(resultados) - feitas - len(falhas)}. Falhas: {len(falhas)}."
            texto += "".join(f"\n{r['pasta']}: {comparacoes.frase_resultado(r)}" for r in falhas[:8])
            self.atualizar()
            messagebox.showinfo("Comparar", texto + "\n\nO que falta em cada uma está na atividade da janela principal.",
                                parent=self.window)
        self.correr("A comparar versões", trabalho, fim)

    def marcar(self):
        nomes = self._pedir()
        if nomes is None:
            return
        com_exportacao = messagebox.askyesnocancel(
            "Marcar no MAXQDA", "Tem uma exportação REFI-QDA (.qdpx) do projeto principal? Com ela, a aplicação "
            "confirma que o texto no MAXQDA é igual ao Markdown. Sem ela, o relatório diz que o texto não foi "
            "confirmado.", parent=self.window)
        if com_exportacao is None:
            return
        exportacao = None
        if com_exportacao:
            exportacao = filedialog.askopenfilename(parent=self.window, title="Exportação REFI-QDA do projeto",
                                                    filetypes=[("REFI-QDA", "*.qdpx")])
            if not exportacao:
                return

        def trabalho(registar, evento):
            from .marcacao import marcar
            resultado = marcar(self.workspace, pastas=nomes, textos=self.textos,
                               exportacao=Path(exportacao) if exportacao else None)
            registar(resultado["texto"])
            return resultado

        def fim(resultado):
            linhas = resultado["texto"].splitlines()
            messagebox.showinfo("Marcar no MAXQDA", "\n".join([*linhas[:12], *(["…"] if len(linhas) > 12 else [])])
                                + "\n\nOs passos no MAXQDA estão no guia de comparações.", parent=self.window)
            if self.abrir:
                self.abrir(resultado["verificacao"])
        self.correr("A gerar as marcas para o MAXQDA", trabalho, fim)

    def abrir_pasta(self):
        nomes = self._selecionadas(uma=True)
        if nomes and self.abrir:
            self.abrir(self.workspace / comparacoes.PASTA / nomes[0])

    def _pedir(self):
        try:
            return self._selecionadas()
        except _Cancelado:
            return None


class _Cancelado(Exception):
    pass

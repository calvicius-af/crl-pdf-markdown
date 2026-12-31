"""Janela «Responder aos alertas»: uma resposta e uma nota por alerta (ADR-0040).

Um alerta que continua depois de uma correção não é um falso alarme: o Markdown passou a
diferir do que a aplicação lê no PDF porque uma pessoa o corrigiu. As duas situações
ficam registadas com nomes diferentes.
"""

import tkinter as tk
from tkinter import messagebox, ttk

from .ui_labels import RESPONSES, rule_label

FALSE_ALARM, CORRECTED = 'falso_alarme', 'corrigido_manual'
NOTES = {FALSE_ALARM: 'Conferido no PDF: o Markdown está correto; o alerta automático não corresponde a um erro.',
         CORRECTED: 'Corrigido à mão e conferido no PDF; o alerta mantém-se porque a leitura automática do PDF não mudou.'}


def open_alerts(report):
    return [f for f in report['findings'] if f.get('severity') != 'info']


class AlertResponses:
    """`send(respostas, aprovar)` recebe `{id: (ação, nota)}`, só do que mudou."""

    def __init__(self, parent, report, *, edited, send, note='', selected=None):
        self.edited, self.send = edited, send
        self.findings = {f['id']: f for f in report['findings'] if f.get('severity') != 'info' or f.get('resolution')}
        self.answers = {key: (f['resolution']['action'], f['resolution'].get('notes', ''))
                        for key, f in self.findings.items() if f.get('resolution')}
        self.before = dict(self.answers)
        self.window = window = tk.Toplevel(parent)
        window.title('Responder aos alertas')
        window.geometry('1000x620')
        window.minsize(760, 520)
        if parent.winfo_viewable():
            window.transient(parent)
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        self.intro = ttk.Label(frame, justify='left', wraplength=960, text=(
            'Selecione um ou mais alertas, escolha a resposta e escreva a nota, se fizer falta.\n'
            'Cada resposta fica gravada em seu nome, com a página e a nota.'))
        self.intro.grid(row=0, column=0, sticky='ew', pady=(0, 8))
        table = ttk.Frame(frame)
        table.grid(row=1, column=0, sticky='nsew')
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=('rule', 'page', 'answer', 'message'), show='headings', height=6,
                                 selectmode='extended')
        for key, label, width in (('rule', 'Problema', 190), ('page', 'Página', 60), ('answer', 'Resposta', 190),
                                  ('message', 'O que foi detetado', 480)):
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, stretch=key == 'message')
        bar = ttk.Scrollbar(table, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.grid(row=0, column=0, sticky='nsew')
        bar.grid(row=0, column=1, sticky='ns')
        for key, finding in self.findings.items():
            self.tree.insert('', 'end', iid=key, values=(rule_label(finding['rule']), finding.get('page') or '—', '',
                                                         finding.get('message', '')))
        self.detail = tk.Text(frame, height=4, wrap='word', state='disabled')
        self.detail.grid(row=2, column=0, sticky='ew', pady=8)
        form = ttk.LabelFrame(frame, text='Resposta aos alertas selecionados', padding=8)
        form.grid(row=3, column=0, sticky='ew')
        form.columnconfigure(0, weight=1)
        self.action = tk.StringVar(value=CORRECTED if edited else FALSE_ALARM)
        self.corrected = ttk.Radiobutton(form, variable=self.action, value=CORRECTED,
                                         text='Corrigi ou refiz esta parte; o alerta continua porque o texto já não é o da leitura automática')
        self.corrected.grid(row=0, column=0, sticky='w')
        ttk.Radiobutton(form, variable=self.action, value=FALSE_ALARM,
                        text='O Markdown já estava certo (falso alarme)').grid(row=1, column=0, sticky='w')
        if not edited:
            self.corrected.configure(state='disabled')
            ttk.Label(form, text='«Corrigi» fica disponível depois de alterar o texto e usar «Guardar e verificar».').grid(
                row=2, column=0, sticky='w')
        ttk.Label(form, text='Nota (o que corrigiu ou conferiu)').grid(row=3, column=0, sticky='w', pady=(6, 0))
        self.note = tk.Text(form, height=3, wrap='word')
        self.note.grid(row=4, column=0, sticky='ew')
        self.note.insert('1.0', note)
        ttk.Button(form, text='Aplicar aos selecionados', command=self.apply).grid(row=5, column=0, sticky='w', pady=(6, 0))
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, sticky='ew', pady=(10, 0))
        self.count = tk.StringVar()
        ttk.Label(buttons, textvariable=self.count).pack(side='left')
        ttk.Button(buttons, text='Gravar e aprovar', command=lambda: self.finish(True)).pack(side='right')
        ttk.Button(buttons, text='Gravar respostas', command=self.finish).pack(side='right', padx=6)
        ttk.Button(buttons, text='Cancelar', command=window.destroy).pack(side='right')
        window.bind('<Configure>', lambda e: self.intro.configure(wraplength=max(400, e.width - 40))
                    if e.widget is window else None)
        self.tree.bind('<<TreeviewSelect>>', self.show)
        pending = [key for key in self.findings if key not in self.answers]
        self.tree.selection_set([selected] if selected in self.findings else pending or list(self.findings)[:1])
        self.show()
        self.refresh()

    def refresh(self):
        for key in self.findings:
            self.tree.set(key, 'answer', RESPONSES.get(self.answers.get(key, ('',))[0], 'Por responder'))
        missing = len(self.findings) - len(self.answers)
        self.count.set(f'{missing} por responder.' if missing else 'Todos respondidos.')

    def show(self, _event=None):
        chosen = self.tree.selection()
        if len(chosen) == 1:
            finding = self.findings[chosen[0]]
            text = finding.get('message', '')
            if chosen[0] in self.answers:
                action, note = self.answers[chosen[0]]
                text += f"\nResposta: {RESPONSES.get(action, action)}. {note}"
        else:
            text = f'{len(chosen)} alertas selecionados: a mesma resposta e a mesma nota aplicam-se a todos.'
        self.detail.configure(state='normal')
        self.detail.delete('1.0', 'end')
        self.detail.insert('1.0', text)
        self.detail.configure(state='disabled')

    def apply(self):
        chosen = self.tree.selection()
        if not chosen:
            messagebox.showinfo('Responder aos alertas', 'Selecione pelo menos um alerta.', parent=self.window)
            return
        action = self.action.get()
        note = self.note.get('1.0', 'end').strip() or NOTES[action]
        for key in chosen:
            self.answers[key] = (action, note)
        self.note.delete('1.0', 'end')
        self.refresh()
        # Segue para o primeiro sem resposta, para responder a um de cada vez.
        pending = [key for key in self.findings if key not in self.answers]
        if pending:
            self.tree.selection_set(pending[0])
            self.tree.see(pending[0])
        self.show()

    def finish(self, approve=False):
        if self.note.get('1.0', 'end').strip():
            messagebox.showinfo('Responder aos alertas', 'Há uma nota escrita que ainda não aplicou.\n\n'
                                'Use «Aplicar aos selecionados» ou apague-a.', parent=self.window)
            return
        missing = len(self.findings) - len(self.answers)
        if approve and missing:
            messagebox.showinfo('Responder aos alertas', f'Falta responder a {missing} alerta(s) antes de aprovar.',
                                parent=self.window)
            return
        changed = {key: answer for key, answer in self.answers.items() if self.before.get(key) != answer}
        self.window.destroy()
        self.send(changed, approve)

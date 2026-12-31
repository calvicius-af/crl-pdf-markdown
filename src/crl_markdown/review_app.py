"""Conferência por ocorrência e editor de correções, com Tk na thread principal."""

import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from .alertas_app import FALSE_ALARM, NOTES, AlertResponses, open_alerts
from .caminhos import longpath, open_with_system
from .models import _sha256
from .pipeline import atomic_write
from .pre_visualizacao import preview_lines
from .report import STATUS
from .ui_labels import (
    CATEGORIES,
    FAMILIES,
    PROFILE_ORIGINS,
    PROFILES,
    RESPONSES,
    category,
    family,
    rule_label,
)
from .validation import _load, _verified, decide, decision_state, review_head

# Decisão humana sobre a versão atual, separada do estado de qualidade (issue #74).
DECISIONS = {'por_decidir': 'Por decidir', 'aprovado': 'Aprovado', 'rejeitado': 'Rejeitado'}
DECISION_FILTER = ['Por decidir', 'Aprovado', 'Rejeitado', 'Todas']
BATCH_NOTE = 'Aprovação em lote: documento sem alertas automáticos.'
APPROVAL_NOTE = 'Avisos conferidos no PDF; o Markdown está correto.'


def load_document(output, document):
    target, report_path, report = _verified(Path(output), document)
    expected = {k: report[k] for k in ('source_sha256', 'markdown_sha256')}
    expected['report_sha256'] = _sha256(report_path)
    return target, report_path, report, expected


def current_inventory(output):
    """Atualiza filtros pelas publicações ativas sem alterar o manifesto de execução."""
    from .revisions import current_pointer
    output = Path(output)
    manifest = _load(output)
    for document in manifest['documents']:
        pointer = current_pointer(output, document['relative_source'])
        if not pointer.exists():
            continue
        data = json.loads(pointer.read_text(encoding='utf-8'))
        publication = (output / data['publication']).resolve()
        if not publication.is_relative_to((output / '_auditoria/correcoes').resolve()):
            raise ValueError('Publicação ativa fora da pasta de correções.')
        from .revisions import publication_files
        path = publication_files(publication)[1] / 'doc.qualidade.json'
        if _sha256(path) != data['identity']['report_sha256']:
            raise ValueError('O relatório da versão ativa perdeu integridade.')
        report = json.loads(path.read_text(encoding='utf-8'))
        document.update(quality_status=report['quality_status'], findings=report.get('findings', []),
                        document_profile=report.get('document_profile'),
                        markdown_sha256=report.get('markdown_sha256'),
                        source_sha256=report.get('source_sha256'))
    for document in manifest['documents']:
        document['decision'], document['decision_record'] = decision_state(output, document)
    return manifest


def profile_code(document):
    """Código do tipo de documento no filtro; o prefixo evita confusão com o nome de uma pasta."""
    return 'tipo:' + str(document.get('document_profile') or 'desconhecido')


def family_choices(documents):
    """Opções do filtro «Família»: as pastas e, dentro delas, os tipos de documento.

    As deliberações, as retificações e as alterações ficam na pasta das convenções;
    só pelo tipo se conseguem isolar. Um tipo que ocupa sozinho uma pasta não se repete.
    """
    folders = {}
    for d in documents:
        folders.setdefault(family(d), set()).add(profile_code(d))
    choices = {}
    for code in sorted(folders):
        label = FAMILIES.get(code, code.replace('_', ' ').capitalize())
        choices[label] = code
        if len(folders[code]) > 1:
            for kind in sorted(folders[code]):
                name = PROFILES.get(kind.removeprefix('tipo:'), 'Não identificado')
                choices.setdefault(f'Só: {name}', kind)
    return choices


class ReviewWindow:
    def __init__(self, root, output):
        # Prefixo de caminho estendido no Windows: as correções ficam em
        # subpastas profundas que ultrapassam os 260 caracteres.
        self.output = longpath(output)
        self.manifest = current_inventory(self.output)
        self.documents = self.manifest['documents']
        self.current = None
        self.revision = None
        self.busy = False
        self.events = queue.Queue()
        self.editors = {}
        self.shown_document = ''
        self.saved_notes = ''
        self.decision_head = None
        self.responses = None
        self.pairs = None  # versões anteriores e a convenção com que se comparam
        self.discard_active = False
        self.window = tk.Toplevel(root)
        self.window.title('Rever documentos')
        self.window.geometry('1150x780')
        self.window.minsize(950, 640)
        # Ligada a uma janela escondida, esta também fica invisível e, no Mac, o Tk 8.6 tenta
        # desenhá-la sem fim: `update()` nunca devolve o controlo.
        if root.winfo_viewable():
            self.window.transient(root)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        guards = getattr(root, 'review_close_guards', [])
        guards.append(self.can_close)
        root.review_close_guards = guards
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill='both', expand=True)
        identity = ttk.Frame(frame)
        identity.pack(fill='x', pady=(0, 6))
        ttk.Label(identity, text='Quem está a rever').pack(side='left')
        from . import settings
        self.reviewer = tk.StringVar(value=settings.reviewer())
        ttk.Entry(identity, textvariable=self.reviewer, width=36).pack(side='left', padx=8)
        filters = ttk.Frame(frame)
        filters.pack(fill='x')
        self.state = tk.StringVar(value='Todos')
        self.decision = tk.StringVar(value='Por decidir')
        self.family = tk.StringVar(value='Todas')
        self.rule = tk.StringVar(value='Todas')
        self.family_values = family_choices(self.documents)
        self.rule_values = {label: code for code, label in CATEGORIES.items()}
        self.filter_boxes = {}
        for label, variable, choices in [
            ('Decisão', self.decision, DECISION_FILTER),
            ('Estado', self.state, ['Todos', *(STATUS[k] for k in ('blocked', 'review', 'passed', 'falhou', 'nao_processado'))]),
            ('Família', self.family, ['Todas', *self.family_values]),
            ('Problema', self.rule, ['Todas', *self.rule_values]),
        ]:
            ttk.Label(filters, text=label).pack(side='left', padx=(0, 4))
            box = ttk.Combobox(filters, textvariable=variable, values=choices, state='readonly',
                               width={'Decisão': 14, 'Família': 34}.get(label, 20))
            box.pack(side='left', padx=(0, 12))
            self.filter_boxes[label] = box
            box.bind('<<ComboboxSelected>>', self.filter_documents)
        navigation = ttk.Frame(frame)
        navigation.pack(fill='x', pady=8)
        ttk.Button(navigation, text='Anterior', command=lambda: self.step(-1)).pack(side='left')
        self.selected = tk.StringVar()
        self.choices = ttk.Combobox(navigation, textvariable=self.selected, state='readonly')
        self.choices.pack(side='left', fill='x', expand=True, padx=6)
        self.choices.bind('<<ComboboxSelected>>', self.refresh)
        ttk.Button(navigation, text='Seguinte', command=lambda: self.step(1)).pack(side='left')
        self.position = tk.StringVar()
        ttk.Label(navigation, textvariable=self.position, width=12, anchor='e').pack(side='left')
        self.status = tk.StringVar()
        status = ttk.Label(frame, textvariable=self.status, wraplength=1080, justify='left')
        status.pack(anchor='w')
        self.window.bind('<Configure>', lambda e: status.configure(wraplength=max(400, e.width - 40))
                         if e.widget is self.window else None)
        self.findings = ttk.Treeview(frame, columns=('severity', 'rule', 'page', 'message'),
                                     show='headings', height=10, selectmode='browse')
        for key, label, width in [('severity', 'Gravidade', 85), ('rule', 'Problema', 190),
                                  ('page', 'Página', 55), ('message', 'O que foi detetado', 700)]:
            self.findings.heading(key, text=label)
            self.findings.column(key, width=width, stretch=key == 'message')
        self.findings.pack(fill='both', expand=True, pady=(6, 0))
        self.findings.bind('<<TreeviewSelect>>', self.show_finding)
        self.findings.bind('<Double-1>', lambda _event: self.edit_revision())
        self.evidence = tk.Text(frame, height=5, wrap='word', state='disabled')
        self.evidence.pack(fill='x', pady=6)
        ttk.Label(frame, text='Nota (opcional)').pack(anchor='w')
        self.notes = tk.Text(frame, height=2, wrap='word')
        self.notes.pack(fill='x')
        # Campos internos conservados para o OCR e para decisões antigas; não
        # aparecem na janela principal.
        self.integral = tk.BooleanVar()
        self.page = tk.StringVar()
        actions = ttk.Frame(frame)
        actions.pack(fill='x', pady=(8, 0))
        ttk.Button(actions, text='Corrigir (PDF e Markdown lado a lado)',
                   command=self.edit_revision).pack(side='left')
        ttk.Button(actions, text='Responder aos alertas…', command=self.answer_alerts).pack(side='left', padx=6)
        self.approve = ttk.Button(actions, text='Aprovar', command=lambda: self.record('aprovado'))
        self.approve.pack(side='left', padx=(18, 6))
        ttk.Button(actions, text='Rejeitar', command=lambda: self.record('rejeitado')).pack(side='left')
        more = ttk.Menubutton(actions, text='Mais opções')
        menu = tk.Menu(more, tearoff=False)
        for label, action in [('Abrir PDF no leitor do sistema', self.open_pdf),
                              ('Abrir Markdown no editor do sistema', self.open_markdown),
                              ('Relatório deste documento', self.open_evidence),
                              ('Marcar todos os alertas como falso alarme…', self.resolve_all),
                              ('Aprovar todos os documentos sem alertas desta lista…', self.approve_clean),
                              ('Reler páginas com OCR…', self.ocr_pages),
                              ('Rodar páginas e reextrair (tabela deitada)…', self.rotate_pages),
                              ('Histórico de ocorrências…', self.open_history),
                              (None, None),
                              ('Preparar cópia para outra pessoa…', self.export_copy),
                              ('Importar revisão recebida…', self.import_copy),
                              ('Reconciliar decisões…', self.reconcile)]:
            if label is None:
                menu.add_separator()
            else:
                menu.add_command(label=label, command=action)
        more['menu'] = menu
        more.pack(side='right')
        self.filter_documents()
        self.window.after(100, self.poll)

    def close(self):
        if self.can_close():
            self.window.destroy()

    def can_close(self):
        if not self.window.winfo_exists():
            return True
        if self.busy:
            messagebox.showinfo('Auditoria em curso', 'Aguarde a conclusão antes de fechar.', parent=self.window)
            return False
        return all(guard() for window, guard in list(self.editors.values())
                   if window.winfo_exists()) and self.check_notes()

    def save_notes(self):
        import json
        from datetime import datetime, timezone
        from uuid import uuid4

        from .validation import _key
        if not self.shown_document or not self.current:
            return True
        if not self.reviewer.get().strip():
            messagebox.showerror('Responsável pelas notas',
                                 'Indique quem está a rever antes de guardar as notas.', parent=self.window)
            return False
        text = self.notes.get('1.0', 'end-1c')
        data = {'document': self.shown_document, 'identity': self.current[3],
                'reviewer': self.reviewer.get(), 'notes': text,
                'integral': self.integral.get(), 'at_utc': datetime.now(timezone.utc).isoformat(),
                'kind': 'rascunho_notas_nao_e_aprovacao'}
        target = self.output / '_auditoria/notas' / _key(self.shown_document) / (uuid4().hex[:12] + '.json')
        try:
            from .locking import exclusive
            with exclusive(self.output / '_auditoria/.operacao.lock'):
                atomic_write(target, json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        except (OSError, RuntimeError) as error:
            messagebox.showerror('Não foi possível guardar as notas', str(error), parent=self.window)
            return False
        self.saved_notes = text
        return True

    def check_notes(self):
        from .drafts import confirm_discard_or_save
        return confirm_discard_or_save(self.window,
                                       self.notes.get('1.0', 'end-1c') != self.saved_notes,
                                       self.save_notes)

    def filter_documents(self, _event=None):
        if self.busy or not self.check_notes():
            return
        try:
            self.manifest = current_inventory(self.output)
        except (ValueError, OSError) as error:
            messagebox.showerror('Não foi possível atualizar a conferência', str(error), parent=self.window)
            return
        self.documents = self.manifest['documents']
        self.family_values = family_choices(self.documents)
        for label, variable, values in [('Família', self.family, self.family_values),
                                         ('Problema', self.rule, self.rule_values)]:
            self.filter_boxes[label]['values'] = ['Todas', *values]
            if variable.get() != 'Todas' and variable.get() not in values:
                variable.set('Todas')
        choices = []
        for d in self.documents:
            if (self.family.get() != 'Todas'
                    and self.family_values.get(self.family.get()) not in (family(d), profile_code(d))):
                continue
            if (self.decision.get() != 'Todas'
                    and DECISIONS.get(d.get('decision'), 'Por decidir') != self.decision.get()):
                continue
            if (self.state.get() != 'Todos'
                    and STATUS.get(d.get('quality_status', d.get('state', 'review'))) != self.state.get()):
                continue
            if (self.rule.get() != 'Todas' and not any(
                    category(f['rule']) == self.rule_values.get(self.rule.get()) and f.get('severity') != 'info'
                    for f in d.get('findings', []))):
                continue
            choices.append(d['relative_source'])
        self.choices['values'] = choices
        self.selected.set(self.selected.get() if self.selected.get() in choices else choices[0] if choices else '')
        self.saved_notes = self.notes.get('1.0', 'end-1c')
        self.refresh()

    def step(self, delta):
        values = list(self.choices['values'])
        if self.busy or not values:
            return
        index = values.index(self.selected.get()) if self.selected.get() in values else -1
        index = min(max(index + delta, 0), len(values) - 1)
        if values[index] != self.selected.get():
            self.selected.set(values[index])
            self.refresh()

    def refresh(self, _event=None):
        if self.busy:
            return
        if not self.check_notes():
            self.selected.set(self.shown_document)
            return
        self.current = None
        self.revision = None
        self.integral.set(False)
        self.page.set('')
        self.notes.delete('1.0', 'end')
        self.saved_notes = ''
        self.shown_document = self.selected.get()
        values = list(self.choices['values'])
        self.position.set(f'{values.index(self.selected.get()) + 1} de {len(values)}'
                          if self.selected.get() in values else '')
        self.findings.delete(*self.findings.get_children())
        self.show_evidence('')
        self.approve.configure(state='disabled')
        if not self.selected.get():
            self.status.set('Sem documentos para os filtros escolhidos.')
            return
        document = next(d for d in self.documents if d['relative_source'] == self.selected.get())
        if 'quality_status' not in document and document.get('state') in {'falhou', 'nao_processado'}:
            from .report import pending_reason
            self.status.set(f"{STATUS[document['state']]}: sem Markdown. {pending_reason(document)} "
                            'Volte a converter a mesma pasta, sem substituir as saídas existentes.')
            return
        try:
            self.current = load_document(self.output, document)
            self.decision_head = review_head(self.output, document['relative_source'])
        except (ValueError, OSError) as error:
            self.status.set(str(error))
            return
        target, report_path, report, _ = self.current
        document.update({k: report[k] for k in ('quality_status', 'findings')})
        if report.get('revision'):
            # <revisão>/pub-<8>/doc.md (ADR-0026)
            self.revision = target.parent.parent
        state = report['quality_status']
        profile = 'Tipo de documento: ' + PROFILES.get(report.get('document_profile'), 'Não identificado')
        origin = PROFILE_ORIGINS.get(report.get('profile_origin'))
        if origin:
            profile += f' ({origin})'
        profile += self.pair_label(report)
        self.status.set(f'{STATUS.get(state, state)} · {profile} · {self.decision_label(document)}\n'
                        + (self.unblock_steps(report) if state == 'blocked'
                           else 'Confira e aprove ou rejeite.'))
        if document.get('latest_attempt'):
            self.status.set(self.status.get() + '\nA última tentativa não terminou; '
                            'está a conferir a versão anterior verificada.')
        # Sempre ativo: um botão apagado não explicava porquê. Com erros por resolver,
        # `record` diz quais são e pede a confirmação que falta (ADR-0036).
        self.approve.configure(state='normal')
        for i, finding in enumerate(report.get('findings', [])):
            if finding['severity'] == 'info':
                continue  # Informação e alertas já resolvidos não pedem ação.
            severity = {'error': 'Erro', 'warning': 'Aviso'}
            self.findings.insert('', 'end', iid=str(i), values=(severity.get(finding['severity'], finding['severity']), rule_label(finding['rule']),
                                 finding.get('page', '—'), finding.get('message', '')))
        if self.findings.get_children():
            # O primeiro aviso fica selecionado e a descrição aparece logo (issue #73).
            first = self.findings.get_children()[0]
            self.findings.selection_set(first)
            self.findings.focus(first)
            self.show_finding()
        from .validation import _key
        drafts = []
        for path in (self.output / '_auditoria/notas' / _key(self.shown_document)).glob('*.json'):
            data = json.loads(path.read_text(encoding='utf-8'))
            if data.get('identity') == self.current[3]:
                drafts.append(data)
        if drafts:
            draft = max(drafts, key=lambda d: d['at_utc'])
            self.notes.insert('1.0', draft['notes'])
            self.saved_notes = draft['notes']
            # Uma nota recuperada nunca equivale a uma nova conferência integral.
            self.status.set(self.status.get() + f"\nNotas de {draft['reviewer']} recuperadas (não é aprovação). "
                            'Indique quem está a rever.')

    def pair_label(self, report):
        """Na área das comparações, a convenção atual com que esta versão se compara."""
        from .comparacoes import pares
        from .extracoes import AREA
        output = Path(self.output)
        if '/'.join(output.parts[-2:]) != AREA:
            return ''
        if self.pairs is None:
            try:
                self.pairs = pares(output.parents[1])
            except (ValueError, OSError):
                self.pairs = {}
        names = self.pairs.get(report.get('source_sha256'))
        return f" · Versão anterior de {', '.join(names)}" if names else ''

    @staticmethod
    def unblock_steps(report):
        """O que desbloqueia um documento com erros (issue #79)."""
        errors = sum(f.get('severity') == 'error' for f in report.get('findings', []))
        return (f'Para desbloquear os {errors} erro(s):\n'
                '1. Se o Markdown está mal, use «Corrigir (PDF e Markdown lado a lado)» e «Guardar e verificar».\n'
                '2. Se o alerta continuar depois da correção, ou se o Markdown já estava certo, use '
                '«Responder aos alertas…» e diga o que fez em cada um.\n'
                '3. No fim, «Aprovar».')

    @staticmethod
    def decision_label(document):
        record = document.get('decision_record')
        if document.get('decision') == 'concorrente':
            return 'Decisões concorrentes (use «Reconciliar decisões…»)'
        if not record:
            return 'Por decidir'
        return (f"{DECISIONS[record['decision']]} por {record['reviewer']} "
                f"em {record['date_utc'][:10]}")

    def open_file(self, path):
        try:
            open_with_system(path)
        except (ValueError, OSError) as error:
            messagebox.showerror('Não foi possível abrir o ficheiro', str(error), parent=self.window)

    def open_pdf(self):
        if self.current:
            from .review_sources import resolve_source
            document = next(d for d in self.documents if d['relative_source'] == self.selected.get())
            try:
                source = resolve_source(self.output, document)
            except (ValueError, OSError) as error:
                messagebox.showerror('PDF indisponível', str(error), parent=self.window)
                return
            self.open_file(source)

    def open_markdown(self):
        if self.current:
            self.open_file(self.current[0])

    def open_evidence(self):
        if not self.current:
            return
        from .report import diagnostic
        from .validation import _key
        manifest = {**self.manifest, 'documents': [{**self.current[2], 'relative_source': self.selected.get()}]}
        path = self.output / '_auditoria/consulta' / (_key(self.selected.get()) + '.md')
        atomic_write(path, diagnostic(manifest, path.parent))
        self.open_file(path)

    def open_history(self):
        if not self.selected.get() or self.busy:
            return
        from tkinter import simpledialog

        from .occurrences import confirm_absence, history
        relative = self.selected.get()
        window = tk.Toplevel(self.window)
        window.title('Histórico de ocorrências — ' + relative)
        window.geometry('1050x650')
        frame = ttk.Frame(window, padding=12)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='Uma ocorrência ausente após reauditoria mantém-se por confirmar. '
                  'A confirmação histórica não dispensa erros atuais.', wraplength=950).pack(anchor='w')
        set_aside = tk.StringVar()
        ttk.Label(frame, textvariable=set_aside, wraplength=950).pack(anchor='w')
        tree = ttk.Treeview(frame, columns=('status', 'rule', 'message'), show='headings', height=12)
        for key, label, width in [('status', 'Situação', 330), ('rule', 'Regra', 160),
                                  ('message', 'Ocorrência', 450)]:
            tree.heading(key, text=label)
            tree.column(key, width=width)
        tree.pack(fill='both', expand=True, pady=8)
        detail = tk.Text(frame, height=12, wrap='word', state='disabled')
        detail.pack(fill='both', expand=True)
        data = {}

        def refresh():
            nonlocal data
            try:
                data = history(self.output, relative)
            except (ValueError, OSError, RuntimeError) as error:
                messagebox.showerror('Histórico indisponível', str(error), parent=window)
                return
            tree.delete(*tree.get_children())
            set_aside.set('\n'.join(
                f"Correção posta de lado por {r['reviewer']} em {r['at_utc'][:16].replace('T', ' ')} "
                f"(revisão {r.get('revision_id')}), para reextrair páginas; a pasta da revisão "
                'conserva o texto corrigido.' for r in data.get('set_aside', [])))
            for row in data['occurrences']:
                finding = row['finding']
                tree.insert('', 'end', iid=row['occurrence_id'], values=(row['status_label'],
                            rule_label(finding['rule']), finding.get('message', '')))

        def selected(_event=None):
            if not tree.selection():
                return
            row = next(r for r in data['occurrences'] if r['occurrence_id'] == tree.selection()[0])
            detail.configure(state='normal')
            detail.delete('1.0', 'end')
            finding = row['finding']
            lines = [row['status_label'], '', finding.get('message', ''),
                     f"Página: {finding.get('page') or 'não indicada'}", '', 'Observações conservadas:']
            for observation in row['observations']:
                f = observation['finding']
                lines.append(f"• {observation['recorded_at_utc']} — {f.get('message', '')}")
                if f.get('resolution'):
                    resolution = f['resolution']
                    action = RESPONSES.get(resolution.get('action'), 'Conferência')
                    lines.append(f"  {action}, por {resolution.get('reviewer', 'não indicado')}: "
                                 + resolution.get('notes', ''))
            for confirmation in row['confirmations']:
                lines.append(f"• Confirmação por {confirmation['reviewer']} em {confirmation['at_utc']}: "
                             + confirmation['notes'])
            detail.insert('1.0', '\n'.join(lines))
            detail.configure(state='disabled')

        def confirm():
            if not tree.selection():
                return
            notes = simpledialog.askstring('Confirmar ocorrência histórica',
                'Descreva o que conferiu na versão atual e a evidência da resolução:', parent=window)
            if notes is None:
                return
            try:
                confirm_absence(self.output, relative, tree.selection()[0], reviewer=self.reviewer.get(),
                                notes=notes, expected_version=data['current_version_id'])
            except (ValueError, OSError, RuntimeError) as error:
                messagebox.showerror('Confirmação não registada', str(error), parent=window)
                return
            refresh()

        tree.bind('<<TreeviewSelect>>', selected)
        ttk.Button(frame, text='Confirmar resolução histórica…', command=confirm).pack(anchor='w', pady=8)
        refresh()

    def export_copy(self):
        if not self.can_close():
            return
        parent = filedialog.askdirectory(parent=self.window, title='Onde guardar a nova cópia de revisão?')
        if not parent:
            return
        from uuid import uuid4

        from .review_exchange import export_review
        destination = Path(parent) / ('revisao_' + uuid4().hex[:12])
        reviewer = self.reviewer.get()
        self.task(lambda: export_review(self.output, destination, reviewer=reviewer),
                  lambda path: messagebox.showinfo('Cópia preparada',
                    f'Entregue esta pasta completa à pessoa que vai rever:\n{path}\n\n'
                    'Inclui PDFs, auditorias e revisões. Peça a devolução da cópia completa.', parent=self.window))

    def import_copy(self):
        if not self.can_close():
            return
        branch = filedialog.askdirectory(parent=self.window, title='Pasta completa de revisão recebida')
        if not branch:
            return
        from .review_exchange import merge_review
        reviewer = self.reviewer.get()

        def done(result):
            self.filter_documents()
            messagebox.showinfo('Revisão importada', f"Ficheiros incorporados: {result['imported']}. "
                                'O histórico e a origem da importação foram conservados.', parent=self.window)
        self.task(lambda: merge_review(self.output, Path(branch), reviewer=reviewer), done)

    def reconcile(self):
        if not self.current or self.busy:
            return
        from tkinter import simpledialog

        from .validation import decision_branches
        try:
            branches = decision_branches(self.output, self.selected.get())
            if len(branches) < 2:
                raise ValueError('Não há decisões concorrentes para reconciliar neste documento.')
            summary = '\n'.join(f"{r['reviewer']}: {r['decision']} ({r['date_utc']}) — {r.get('notes', '')}"
                                for r in branches.values())
            choice = simpledialog.askstring('Reconciliar decisões concorrentes', summary + '\n\n'
                'Depois de conferir esta versão, escreva aprovado ou rejeitado. '
                'O responsável e as notas da nova conferência são os indicados na janela principal.',
                parent=self.window)
            if choice is None:
                return
            decide(self.output, self.selected.get(), reviewer=self.reviewer.get(),
                   decision=choice.strip().lower(), scope='integral' if self.integral.get() else 'amostra',
                   notes=self.notes.get('1.0', 'end').strip(), expected=self.current[3],
                   reconcile_heads=list(branches))
            self.saved_notes = self.notes.get('1.0', 'end-1c')
            self.refresh()
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror('Reconciliação não registada', str(error), parent=self.window)

    def show_finding(self, _event=None):
        selected = self.findings.selection()
        if not selected or not self.current:
            return
        finding = self.current[2]['findings'][int(selected[0])]
        if finding.get('page'):
            self.page.set(str(finding['page']))
        details = [finding.get('message', ''), f"ID: {finding.get('id', 'requer reauditoria')} · Linha: {finding.get('line', 0)}"]
        if finding.get('bbox'):
            details.append('Região PDF: ' + str(finding['bbox']))
        if finding.get('evidence'):
            details.append('Célula na fonte: ' + finding['evidence'].get('source_cell', ''))
            details.append('Célula na saída: ' + finding['evidence'].get('rendered_cell', ''))
        if finding['rule'] in {'AMOUNTS', 'CRITICAL_SYMBOLS'}:
            for e in self.current[2].get('completeness', {}).get('numeric_evidence', []):
                details.append(f"Página {e['page']}: {e['source_text']}")
        lines = self.current[0].read_text(encoding='utf-8').splitlines()
        line = finding.get('line', 0)
        if line:
            details.extend(lines[max(0, line-2):line+2])
        self.show_evidence('\n'.join(details))

    def show_evidence(self, text):
        self.evidence.configure(state='normal')
        self.evidence.delete('1.0', 'end')
        self.evidence.insert('1.0', text)
        self.evidence.configure(state='disabled')

    def task(self, work, done, on_error=None):
        if self.busy:
            return
        self.busy = True
        self.on_error = on_error
        self.approve.configure(state='disabled')
        self.status.set('A auditar a correção; o original é conservado…')
        # Widgets Tk destruídos só podem ser recolhidos na thread principal: no Windows,
        # uma recolha na thread de trabalho aborta o processo (Tcl, código 0x80000003).
        # Recolhe-se agora e a recolha automática fica suspensa até ao fim do trabalho.
        import gc
        gc.collect()
        self.gc_was_enabled = gc.isenabled()
        gc.disable()
        def worker():
            try:
                result = work()
                self.events.put((done, result, None))
            except Exception as error:
                self.events.put((None, None, error))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        while not self.events.empty():
            callback, result, error = self.events.get_nowait()
            self.busy = False
            if getattr(self, 'gc_was_enabled', False):
                import gc
                gc.enable()
                self.gc_was_enabled = False
            on_error, self.on_error = getattr(self, 'on_error', None), None
            if error and on_error:
                on_error(error)
            elif error:
                self.refresh()
                messagebox.showerror('Ação não concluída', str(error), parent=self.window)
            elif callback:
                callback(result)
        if self.window.winfo_exists():
            self.window.after(100, self.poll)

    def edit_revision(self, focus=None):
        if not self.current or self.busy:
            return
        from .revisions import create_revision
        try:
            self.check_revision_author()
            if self.revision is None:
                from .revisions import pending_revisions
                drafts = pending_revisions(self.output, self.selected.get(), self.reviewer.get(), self.current[3])
                if drafts:
                    answer = messagebox.askyesnocancel(
                        'Correção guardada por concluir',
                        'Existe um rascunho seu para esta versão. Quer retomá-lo?\n\n'
                        'Sim: retomar o mais recente. Não: criar uma correção separada.',
                        parent=self.window)
                    if answer is None:
                        return
                    if answer:
                        self.revision = drafts[-1]
                if self.revision is None:
                    self.revision = create_revision(self.output, self.selected.get(), self.reviewer.get())
        except (ValueError, OSError) as error:
            messagebox.showerror('Correção', str(error), parent=self.window)
            return
        revision = self.revision
        if revision in self.editors and self.editors[revision][0].winfo_exists():
            self.editors[revision][0].lift()
            return
        finding = None
        if self.findings.selection():
            finding = self.current[2]['findings'][int(self.findings.selection()[0])]
        CorrectionEditor(self, revision, focus or finding)

    def pdf_panel(self, parent, first_page):
        """Página do PDF desenhada na própria janela, para comparar sem trocar de aplicação."""
        from .review_sources import resolve_source
        document = next(d for d in self.documents if d['relative_source'] == self.selected.get())
        state = {'page': max(1, first_page), 'width': 760, 'image': None, 'total': None}
        bar = ttk.Frame(parent)
        bar.pack(fill='x', padx=4, pady=4)
        label = tk.StringVar()
        canvas = tk.Canvas(parent, background='#808080', highlightthickness=0)
        vertical = ttk.Scrollbar(parent, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=vertical.set)
        vertical.pack(side='right', fill='y')
        canvas.pack(fill='both', expand=True)
        try:
            from .pdf_view import page_count
            source = resolve_source(self.output, document)
            state['total'] = page_count(source)
        except Exception as error:  # Sem PDF ou sem PDFium: a correção continua possível.
            ttk.Label(parent, text=f'Não foi possível mostrar o PDF: {error}', wraplength=600).pack()
            return None
        import tempfile
        folder = Path(tempfile.mkdtemp(prefix='crl-paginas-'))

        def show():
            from .pdf_view import render_page
            state['page'] = min(max(state['page'], 1), state['total'])
            try:
                png = render_page(source, state['page'], state['width'], folder)
                # Os bytes vão diretamente para o Tk: o Tcl do Windows falha por vezes
                # a abrir ficheiros (TclError sem mensagem) e não lê caminhos estendidos.
                import base64
                state['image'] = tk.PhotoImage(data=base64.b64encode(png.read_bytes()))
            except Exception as error:
                label.set(f'Página {state["page"]} não desenhada ({type(error).__name__}): {error}')
                return
            canvas.delete('all')
            canvas.create_image(0, 0, anchor='nw', image=state['image'])
            canvas.configure(scrollregion=(0, 0, state['image'].width(), state['image'].height()))
            canvas.yview_moveto(0)
            label.set(f'Página {state["page"]} de {state["total"]}')

        def move(delta):
            state['page'] += delta
            show()

        def zoom(factor):
            state['width'] = int(min(max(state['width'] * factor, 400), 2000))
            show()

        ttk.Button(bar, text='Anterior', command=lambda: move(-1)).pack(side='left')
        ttk.Label(bar, textvariable=label, width=15, anchor='center').pack(side='left', padx=6)
        ttk.Button(bar, text='Seguinte', command=lambda: move(1)).pack(side='left')
        wanted = tk.StringVar()

        def go_to(value):
            """Saltar para uma página escrita pela pessoa (issue #76)."""
            try:
                page = int(str(value).strip())
            except ValueError:
                page = 0
            if not 1 <= page <= state['total']:
                label.set(f'Escreva uma página entre 1 e {state["total"]}.')
                return False
            state['page'] = page
            show()
            return True

        ttk.Label(bar, text='Ir para').pack(side='left', padx=(6, 2))
        entry = ttk.Entry(bar, textvariable=wanted, width=4)
        entry.pack(side='left')
        entry.bind('<Return>', lambda _e: go_to(wanted.get()))
        ttk.Button(bar, text='Ir', width=2, command=lambda: go_to(wanted.get())).pack(side='left', padx=4)
        ttk.Button(bar, text='−', width=2, command=lambda: zoom(.8)).pack(side='right')
        ttk.Button(bar, text='+', width=2, command=lambda: zoom(1.25)).pack(side='right', padx=4)
        canvas.bind('<MouseWheel>', lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, 'units'))
        show()
        from types import SimpleNamespace
        return SimpleNamespace(go_to=go_to, label=label)

    def check_revision_author(self):
        reviewer = self.reviewer.get().strip()
        if not reviewer:
            raise ValueError('Indique quem está a rever, no campo do topo da janela.')
        from . import settings
        settings.remember_reviewer(reviewer)
        if self.revision is not None:
            meta = json.loads((self.revision / 'revision.json').read_text(encoding='utf-8'))
            if meta.get('reviewer') != reviewer:
                # Uma versão ativa de A é a base de B, não o rascunho de B.
                self.revision = None

    def resolve_all(self):
        """Marcar como falso alarme, com confirmação, todos os alertas pendentes (issue #73)."""
        if not self.current or self.busy:
            return
        chosen = open_alerts(self.current[2])
        if chosen and messagebox.askyesno(
                'Está correto', f'Confirma que conferiu no PDF os {len(chosen)} alertas deste documento '
                'e que o Markdown já estava correto?\n\nSe corrigiu o texto, use antes «Responder aos alertas…».',
                parent=self.window):
            notes = self.notes.get('1.0', 'end').strip() or NOTES[FALSE_ALARM]
            self.resolve({f.get('id'): (FALSE_ALARM, notes) for f in chosen})

    def answer_alerts(self):
        """Uma resposta e uma nota por alerta: corrigido à mão ou falso alarme (ADR-0040)."""
        if not self.current or self.busy:
            return
        report = self.current[2]
        if not any(f['severity'] != 'info' or f.get('resolution') for f in report['findings']):
            messagebox.showinfo('Responder aos alertas', 'Este documento não tem alertas.', parent=self.window)
            return
        try:
            self.check_revision_author()
            if not all(f.get('id') for f in open_alerts(report)):
                raise ValueError('Esta auditoria é antiga. Use Reauditar lote antes de responder aos alertas.')
        except (ValueError, OSError) as error:
            messagebox.showerror('Responder aos alertas', str(error), parent=self.window)
            return
        from .revisions import has_text_edits
        if self.responses is not None and self.responses.window.winfo_exists():
            self.responses.window.destroy()
        shown = self.current

        def send(answers, approve):
            if self.current is not shown:
                messagebox.showinfo('Responder aos alertas', 'O documento mudou entretanto. Abra de novo as respostas.',
                                    parent=self.window)
                return
            then = self.approve_answered if approve else None
            if answers:
                self.resolve(answers, then)
            elif then:
                then()
        self.responses = AlertResponses(self.window, report, edited=has_text_edits(report), send=send,
                                        note=self.notes.get('1.0', 'end').strip())

    def approve_answered(self):
        """Aprova depois de respondidos os alertas; a nota da decisão resume as respostas."""
        from collections import Counter
        if not self.notes.get('1.0', 'end').strip():
            count = Counter(RESPONSES.get(f['resolution']['action'], f['resolution']['action'])
                            for f in self.current[2]['findings'] if f.get('resolution'))
            self.notes.delete('1.0', 'end')
            self.notes.insert('1.0', 'Alertas respondidos: ' + '; '.join(f'{k} ({n})' for k, n in count.items()) + '.')
        self.record('aprovado')

    def resolve(self, answers, then=None):
        """Grava as respostas `{id do alerta: (ação, nota)}`; `then` corre se já não houver erros."""
        from .revisions import audit_revision, create_revision
        findings = {f.get('id'): f for f in self.current[2]['findings']}
        try:
            self.check_revision_author()
            if None in answers:
                raise ValueError('Esta auditoria é antiga. Use Reauditar lote antes de responder aos alertas.')
            pages = self.current[2].get('pages') or 1
            if self.revision is None:
                self.revision = create_revision(self.output, self.selected.get(), self.reviewer.get())
        except (ValueError, OSError) as error:
            messagebox.showerror('Responder aos alertas', str(error), parent=self.window)
            return
        resolutions = [{'finding_id': key, 'page': min(max(int(findings[key].get('page') or 1), 1), pages),
                        'notes': note, 'action': action} for key, (action, note) in answers.items()]
        revision = self.revision

        def done(_result):
            self.saved_notes = self.notes.get('1.0', 'end-1c')  # já seguiram com a resolução
            self.refresh()
            if then and self.current and self.current[2].get('quality_status') != 'blocked':
                then()
        self.task(lambda: audit_revision(revision, resolutions=resolutions), done)

    def ocr_pages(self):
        self.reextract_dialog(rotate=False)

    def rotate_pages(self):
        self.reextract_dialog(rotate=True)

    def reextract_dialog(self, *, rotate):
        """OCR dirigido ou rotação: o OCR troca o texto, a rotação endireita a página para o layout."""
        if not self.current or self.busy:
            return
        from .page_ocr import parse_pages, reextract_pages, suggest_rotation
        title = 'Rodar páginas e reextrair' if rotate else 'OCR local nas páginas selecionadas'
        if not self.reviewer.get().strip():
            messagebox.showinfo('Responsável', 'Indique o responsável pela nova extração.', parent=self.window)
            return
        self.discard_active = False
        if any(not guard() for window, guard in list(self.editors.values()) if window.winfo_exists()):
            return
        from .revisions import has_text_edits
        if has_text_edits(self.current[2]):
            from .page_ocr import MENSAGEM_CORRECAO_ATIVA
            if not messagebox.askyesno('Correção ativa', MENSAGEM_CORRECAO_ATIVA + '\n\nContinuar?',
                                       parent=self.window):
                return
            self.discard_active = True  # ADR-0031: na mesma pasta, a partir da extração original
        dialog = tk.Toplevel(self.window)
        dialog.title(title)
        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill='both', expand=True)
        if rotate:
            ttk.Label(frame, wraplength=460, justify='left', text=(
                'Para tabelas impressas deitadas. A página é lida já direita, numa cópia temporária '
                'do PDF; o PDF original não muda.')).pack(anchor='w', pady=(0, 8))
        else:
            ttk.Label(frame, wraplength=460, justify='left', text=(
                'Para tabelas ou texto que no PDF são uma imagem (não se consegue selecionar o texto). '
                'As páginas são lidas de novo e entram no Markdown desta conferência; pode indicar '
                'várias, e as que já releu mantêm-se. Não endireita tabelas deitadas: para essas, '
                'use «Rodar páginas e reextrair».')).pack(anchor='w', pady=(0, 8))
        ttk.Label(frame, text='Páginas a reler (exemplo: 2,5-7)').pack(anchor='w')
        # Sem rotação, propor todas as páginas com figura ou tabela por ler, e não só a do aviso.
        unread = sorted({f['page'] for f in self.current[2].get('findings', [])
                         if f.get('rule') in {'IMAGE', 'TABLE_EMPTY'} and f.get('page')
                         and f.get('severity') == 'error'})
        pages = tk.StringVar(value=self.page.get() if rotate or not unread else ','.join(map(str, unread)))
        ttk.Entry(frame, textvariable=pages, width=60).pack(fill='x', pady=6)
        angles = {'90 graus, sentido horário': 90, '270 graus (90 no sentido anti-horário)': 270,
                  '180 graus': 180}
        angle = tk.StringVar(value=next(iter(angles)))
        use_ocr = tk.BooleanVar(value=not rotate)
        if rotate:
            ttk.Label(frame, text='Rodar a página').pack(anchor='w')
            ttk.Combobox(frame, textvariable=angle, values=list(angles), state='readonly',
                         width=40).pack(anchor='w', pady=6)
            hint = tk.StringVar()
            ttk.Label(frame, textvariable=hint, wraplength=460).pack(anchor='w')

            def suggest(_event=None):
                try:
                    from .review_sources import resolve_source
                    document = next(d for d in self.documents if d['relative_source'] == self.selected.get())
                    first = parse_pages(pages.get(), self.current[2]['pages'])[0]
                    value = suggest_rotation(resolve_source(self.output, document), first)
                except Exception:
                    hint.set('')
                    return
                label = next((k for k, v in angles.items() if v == value), None)
                if label:
                    angle.set(label)
                    hint.set(f'Sugestão pela direção do texto da página {first}: {label}.')
                else:
                    hint.set(f'O texto da página {first} parece direito; confirme no PDF.')
            suggest()
            pages.trace_add('write', lambda *_: suggest())
            ttk.Checkbutton(frame, text='Também com OCR (só se o texto do PDF estiver mal)',
                            variable=use_ocr).pack(anchor='w', pady=6)
        models = tk.StringVar(value=self.current[2].get('options', {}).get('models') or '')
        ttk.Label(frame, text='Pasta de modelos locais').pack(anchor='w')
        ttk.Entry(frame, textvariable=models, width=60).pack(fill='x', pady=6)
        def choose():
            path = filedialog.askdirectory(parent=dialog, title='Modelos locais')
            if path:
                models.set(path)
        ttk.Button(frame, text='Escolher modelos…', command=choose).pack(anchor='w')
        def start():
            try:
                selected = parse_pages(pages.get(), self.current[2]['pages'])
                if not models.get().strip():
                    raise ValueError('Selecione a pasta de modelos.')
            except ValueError as error:
                messagebox.showerror(title, str(error), parent=dialog)
                return
            folder, relative, reviewer, model_folder = self.output, self.selected.get(), self.reviewer.get(), Path(models.get())
            rotation, ocr = (angles[angle.get()] if rotate else 0), use_ocr.get()
            discard = self.discard_active
            dialog.destroy()

            def finished(result):
                # Uma janela «Corrigir» aberta mostrava ainda o texto anterior à leitura.
                for window, _guard in list(self.editors.values()):
                    if window.winfo_exists():
                        window.destroy()
                self.refresh()
                _publication, report = result
                listed = ', '.join(map(str, selected))
                found = '\n'.join(f'Página {page}: ' + (f'{count} tabela(s) com conteúdo' if count
                                                        else 'nenhuma tabela reconhecida')
                                  for page, count in report.get('tables_on_pages', {}).items())
                if report.get('markdown_changed'):
                    if messagebox.askyesno(title, (
                            f'Leitura terminada.\n\n{found}\n\nO resultado já está no Markdown desta '
                            'conferência e será o entregue depois de aprovar. O ficheiro na pasta de '
                            'saída conserva a extração original.\n\n'
                            'Abrir agora o PDF e o Markdown lado a lado, nessa página?'), parent=self.window):
                        self.edit_revision(focus={'page': selected[0], 'line': report.get('first_line', 0)})
                    return
                else:
                    text = (f'Páginas {listed} reextraídas, mas o Markdown ficou igual ao anterior. '
                            + ('Experimente o outro sentido de rotação ou corrija a tabela à mão.' if rotation
                               else 'Se a tabela está deitada, use «Rodar páginas e reextrair».'))
                messagebox.showinfo(title, text, parent=self.window)
            self.task(lambda: reextract_pages(folder, relative, reviewer, model_folder, selected,
                                              rotation=rotation, ocr=ocr, discard_active=discard),
                      finished)
        ttk.Button(frame, text='Rodar e reextrair sem rede' if rotate else 'Executar OCR sem rede',
                   command=start).pack(pady=10)

    def approve_clean(self):
        """Aprovação em lote, com o nome de quem revê, só para documentos sem alertas."""
        if self.busy or not self.check_notes():
            return
        try:
            self.check_revision_author()
        except ValueError as error:
            messagebox.showerror('Aprovar em lote', str(error), parent=self.window)
            return
        listed = set(self.choices['values'])
        clean = [d['relative_source'] for d in self.documents
                 if d['relative_source'] in listed and d.get('quality_status') == 'passed']
        if not clean:
            messagebox.showinfo('Aprovar em lote', 'Não há documentos sem alertas nesta lista.', parent=self.window)
            return
        if not messagebox.askyesno('Aprovar em lote',
                                   f'Aprovar em seu nome os {len(clean)} documentos sem alertas automáticos '
                                   'desta lista? Os que já têm decisão atual ficam como estão.', parent=self.window):
            return
        output, reviewer = self.output, self.reviewer.get()

        def work():
            done = 0
            for relative in clean:
                if review_head(output, relative) is not None:
                    continue
                decide(output, relative, reviewer=reviewer, decision='aprovado', scope='integral',
                       notes=BATCH_NOTE)
                done += 1
            return done

        def finished(count):
            self.refresh()
            messagebox.showinfo('Aprovar em lote', f'Documentos aprovados: {count}.', parent=self.window)
        self.task(work, finished)

    def record(self, decision):
        if not self.current or self.busy:
            return
        notes = self.notes.get('1.0', 'end').strip()
        if decision == 'aprovado' and not notes and self.current[2].get('quality_status') == 'review':
            notes = APPROVAL_NOTE
        if decision == 'aprovado' and self.current[2].get('quality_status') == 'blocked':
            self.answer_alerts()  # sem respostas não há aprovação
            return
        try:
            self.check_revision_author()
            # Aprovar declara a conferência do documento; é a decisão que a entrega aceita.
            scope = 'integral' if decision == 'aprovado' or self.integral.get() else 'amostra'
            decide(self.output, self.selected.get(), reviewer=self.reviewer.get(), decision=decision,
                   scope=scope, notes=notes, expected=self.current[3],
                   expected_decision=self.decision_head)
            self.decision_head = review_head(self.output, self.selected.get())
            self.saved_notes = self.notes.get('1.0', 'end-1c')
        except (ValueError, OSError) as error:
            messagebox.showerror('Decisão não registada', str(error), parent=self.window)
            return
        label = 'Aprovado' if decision == 'aprovado' else 'Rejeitado'
        self.notes.delete('1.0', 'end')
        self.saved_notes = ''
        before = self.selected.get()
        values = list(self.choices['values'])
        following = values[values.index(before) + 1:] if before in values else []
        if following:
            self.selected.set(following[0])
        self.filter_documents()  # com o filtro «Por decidir», o documento decidido sai da lista
        saved = (f'{label} e gravado: {before}.\n'
                 + ('A aprovação já está gravada; «Entregar aprovados…», na janela principal, '
                    'cria a entrega quando quiser.\n' if decision == 'aprovado' else ''))
        if not following:
            self.status.set(saved + 'Era o último documento desta lista.')
        else:
            self.status.set(saved + '\nDocumento seguinte: ' + self.status.get())


def _fold(text):
    """Minúsculas sem acentos, carácter a carácter, para as posições coincidirem com o Tk."""
    import unicodedata
    return ''.join((unicodedata.normalize('NFD', c)[:1] or c).lower()[:1] or c for c in text)


class CorrectionEditor:
    """Janela «Corrigir (PDF e Markdown lado a lado)»: PDF à esquerda, Markdown à direita."""

    def __init__(self, view, revision, finding):
        from .drafts import DraftSession
        self.view = view
        self.revision = revision
        self.session = DraftSession(revision / 'correcao.md')
        self.window = editor = tk.Toplevel(view.window)
        editor.correction = self
        editor.title('Corrigir: ' + view.selected.get())
        editor.geometry('1400x860')
        panes = ttk.PanedWindow(editor, orient='horizontal')
        panes.pack(fill='both', expand=True)
        pdf_side = ttk.Frame(panes)
        edit_body = ttk.Frame(panes)
        panes.add(pdf_side, weight=1)
        panes.add(edit_body, weight=1)
        self.pdf = view.pdf_panel(pdf_side, int((finding or {}).get('page') or 1))
        header = ttk.Frame(edit_body)
        header.grid(row=0, column=0, columnspan=2, sticky='ew', padx=4, pady=4)
        ttk.Label(header, text='Markdown (cópia de trabalho; o original é conservado)').pack(side='left')
        self.toggle = ttk.Button(header, command=self.toggle_view)
        self.toggle.pack(side='right')
        edit_body.rowconfigure(1, weight=1)
        edit_body.columnconfigure(0, weight=1)
        # Quebra por palavra (issue #72): só visual; os avisos apontam para linhas lógicas.
        self.text = tk.Text(edit_body, wrap='word', undo=True)
        # Letras do próprio sistema: «Segoe UI» e «Consolas» só existem no Windows e, no
        # Mac, as tabelas saíam desalinhadas por falta de letra de largura fixa.
        base = tkfont.nametofont('TkDefaultFont', root=editor).actual()
        fixed = tkfont.nametofont('TkFixedFont', root=editor).actual()
        family_name, size = base['family'], max(10, abs(base['size']))
        installed = set(tkfont.families(editor))
        table_family = next((f for f in ('Menlo', 'Consolas') if f in installed), fixed['family'])
        self.table_font = tkfont.Font(root=editor, family=table_family, size=size - 1)
        self.preview = tk.Text(edit_body, wrap='word', font=(family_name, size), padx=8, pady=6)
        self.vertical = ttk.Scrollbar(edit_body, orient='vertical')
        self.vertical.grid(row=1, column=1, sticky='ns')
        self.text.insert('1.0', self.session.text)
        for widget in (self.text, self.preview):
            widget.tag_configure('ocorrencia', background='#fff2a8')
            widget.tag_configure('procura', background='#c9e7ff')
            widget.tag_configure('procura_atual', background='#6fb7ff')
        for name, extra in (('titulo1', 5), ('titulo2', 3), ('titulo3', 1)):
            self.preview.tag_configure(name, font=(family_name, size + extra, 'bold'), spacing1=6)
        self.preview.tag_configure('negrito', font=(family_name, size, 'bold'))
        # As linhas de uma tabela não quebram: se não couber, desliza-se na horizontal.
        for name, options in (('tabela', {}), ('tabela_par', {'background': '#eef3f8'}),
                              ('tabela_titulo', {'background': '#dde6ef'})):
            self.preview.tag_configure(name, font=self.table_font, wrap='none', **options)
        self.preview.tag_configure('discreto', foreground='#777777')
        for name in ('ocorrencia', 'procura', 'procura_atual'):
            self.preview.tag_raise(name)
        self.horizontal = ttk.Scrollbar(edit_body, orient='horizontal', command=self.preview.xview)
        self.preview.configure(xscrollcommand=self.horizontal.set)
        self.preview_width = 0
        self.widest_table_line = 0
        self.preview_lines = {}
        self._resize_job = None
        self.preview.bind('<Configure>', self._preview_resized)
        from . import settings
        self.mode = None
        self.show_code() if settings.markdown_view() == 'codigo' else self.show_preview()
        # Procurar no Markdown (issue #76), também por Ctrl+F.
        finder = ttk.Frame(edit_body)
        finder.grid(row=3, column=0, columnspan=2, sticky='ew', pady=(4, 0))
        self.search_term = tk.StringVar()
        self.search_count = tk.StringVar()
        self._match = -1
        ttk.Label(finder, text='Procurar').pack(side='left', padx=(4, 4))
        search_entry = ttk.Entry(finder, textvariable=self.search_term, width=30)
        search_entry.pack(side='left')
        search_entry.bind('<Return>', lambda _e: self.find(1))
        ttk.Button(finder, text='Anterior', command=lambda: self.find(-1)).pack(side='left', padx=4)
        ttk.Button(finder, text='Seguinte', command=lambda: self.find(1)).pack(side='left')
        ttk.Label(finder, textvariable=self.search_count).pack(side='left', padx=8)
        self.search_term.trace_add('write', lambda *_: setattr(self, '_match', -1))
        editor.bind('<Control-f>', lambda _e: search_entry.focus_set())
        editor.bind('<Control-F>', lambda _e: search_entry.focus_set())
        if editor.tk.call('tk', 'windowingsystem') == 'aqua':
            editor.bind('<Command-f>', lambda _e: search_entry.focus_set())
        line = int((finding or {}).get('line') or 0)
        if line:
            self.mark_line(line)
        view.editors[revision] = (editor, self.can_close)
        editor.protocol('WM_DELETE_WINDOW', self.close)
        editor.bind('<Destroy>', self._forget, add='+')
        controls = ttk.Frame(edit_body)
        controls.grid(row=4, column=0, columnspan=2, sticky='ew', pady=8)
        self.buttons = [
            ttk.Button(controls, text='Guardar e verificar', command=self.audit),
            ttk.Button(controls, text='Guardar sem verificar', command=self.save),
        ]
        for button in self.buttons:
            button.pack(side='left', padx=4)
        self.hint = ttk.Label(controls, text='Depois, aprove ou rejeite em Rever documentos.')
        self.hint.pack(side='left', padx=8)
        # Indicação de trabalho em curso na própria janela (issue #75).
        self.working = False
        self.progress_text = tk.StringVar()
        self.progress = ttk.Progressbar(controls, mode='indeterminate', length=160)
        self.progress_label = ttk.Label(controls, textvariable=self.progress_text)

    def visible(self):
        return self.text if self.mode == 'codigo' else self.preview

    def _show(self, mode):
        from . import settings
        self.mode = mode
        hidden = self.preview if mode == 'codigo' else self.text
        shown = self.visible()
        hidden.grid_remove()
        shown.grid(row=1, column=0, sticky='nsew')
        self.vertical.configure(command=shown.yview)
        shown.configure(yscrollcommand=self.vertical.set)
        self.toggle.configure(text='Ver formatado' if mode == 'codigo' else 'Editar Markdown')
        settings.remember_markdown_view(mode)
        self._fit_horizontal()

    def show_code(self):
        """Mostra o código Markdown, onde se fazem as correções (botão «Editar Markdown»)."""
        self._show('codigo')

    def show_preview(self):
        """Vista formatada só de leitura, refeita a partir do texto atual (ADR-0032)."""
        self._show('formatado')
        self.window.update_idletasks()
        self._render_preview()

    def _render_preview(self):
        widget = self.preview
        self.preview_width = self._table_width()
        widget.configure(state='normal')
        widget.delete('1.0', 'end')
        self.preview_lines = {}
        lines = preview_lines(self.text.get('1.0', 'end-1c'), self.preview_width)
        longest = max((line for line, tags, _ in lines if any(t[0].startswith('tabela') for t in tags)),
                      key=len, default='')
        self.widest_table_line = self.table_font.measure(longest)
        for number, (line, tags, source) in enumerate(lines, 1):
            widget.insert('end', ('\n' if number > 1 else '') + line)
            for tag, start, end in tags:
                # Numa tabela, o fundo vai até ao fim da linha, sem falhas entre linhas.
                widget.tag_add(tag, f'{number}.{start}', f'{number}.{end}')
            first, _last = self.preview_lines.get(source, (number, number))
            self.preview_lines[source] = (first, number)
        for start, _end in zip(*[iter(self.text.tag_ranges('ocorrencia'))] * 2):
            self._mark_preview(int(start.string.split('.')[0]))
        widget.configure(state='disabled')
        self._fit_horizontal()

    def _table_width(self):
        """Caracteres da letra das tabelas que cabem na largura do painel."""
        pixels = self.preview.winfo_width() - 24
        return max(60, pixels // max(1, self.table_font.measure('0'))) if pixels > 100 else 100

    def _preview_resized(self, _event=None):
        if self._resize_job is not None:
            self.preview.after_cancel(self._resize_job)
        self._resize_job = self.preview.after(200, self._refit_tables)

    def _refit_tables(self):
        """Refazer as tabelas para a nova largura, sem perder o sítio onde se estava a ler."""
        self._resize_job = None
        self._fit_horizontal()
        if self.mode != 'formatado' or self._table_width() == self.preview_width:
            return
        top = int(self.preview.index('@0,0').split('.')[0])
        source = next((s for s, (a, b) in self.preview_lines.items() if a <= top <= b), None)
        self._render_preview()
        self._match = -1
        if source in self.preview_lines:
            self.preview.yview(f'{self.preview_lines[source][0]}.0')

    def _fit_horizontal(self):
        """Barra horizontal só quando uma tabela do documento não cabe na largura.

        Não pode depender das linhas à vista, que é o que o Tk comunica: com uma tabela larga
        no fundo do painel, a barra tapava-a, deixava de ser precisa, desaparecia, a tabela
        voltava a ver-se e a janela ficava presa nesse ciclo."""
        if self.mode == 'formatado' and self.widest_table_line > self.preview.winfo_width() - 24:
            self.horizontal.grid(row=2, column=0, sticky='ew')
        else:
            self.horizontal.grid_remove()

    def _mark_preview(self, line):
        first, last = self.preview_lines.get(line, (line, line))
        self.preview.tag_add('ocorrencia', f'{first}.0', f'{last}.end')
        return first

    def toggle_view(self):
        self.show_preview() if self.mode == 'codigo' else self.show_code()

    def find(self, delta):
        """Ocorrências do termo, sem distinguir maiúsculas nem acentos; salta para a seguinte."""
        widget = self.visible()
        widget.tag_remove('procura', '1.0', 'end')
        widget.tag_remove('procura_atual', '1.0', 'end')
        term = _fold(self.search_term.get().strip())
        if not term:
            self.search_count.set('')
            return
        content = _fold(widget.get('1.0', 'end-1c'))
        matches, at = [], content.find(term)
        while at >= 0:
            matches.append((at, at + len(term)))
            at = content.find(term, at + 1)
        if widget is self.preview:
            matches = self._add_wrapped_cells(matches, content, term)
        if not matches:
            self._match = -1
            self.search_count.set('sem ocorrências')
            return
        for start, end in matches:
            widget.tag_add('procura', f'1.0+{start}c', f'1.0+{end}c')
        self._match = (0 if self._match < 0 and delta > 0 else
                       len(matches) - 1 if self._match < 0 else (self._match + delta) % len(matches))
        start, end = matches[self._match]
        widget.tag_add('procura_atual', f'1.0+{start}c', f'1.0+{end}c')
        widget.mark_set('insert', f'1.0+{start}c')
        widget.see('insert')
        self.search_count.set(f'{self._match + 1} de {len(matches)}')

    def _add_wrapped_cells(self, matches, content, term):
        """Uma expressão partida em duas linhas da mesma célula: destacar a linha da tabela."""
        offsets, position = [0], 0
        for line in content.split('\n'):
            position += len(line) + 1
            offsets.append(position)
        for number, raw in enumerate(self.text.get('1.0', 'end-1c').split('\n'), 1):
            if not raw.lstrip().startswith('|') or term not in _fold(raw):
                continue
            first, last = self.preview_lines.get(number, (1, 1))
            start, end = offsets[first - 1], offsets[last] - 1
            if not any(start <= a < end for a, _ in matches):
                matches.append((start, end))
        return sorted(matches)

    def mark_line(self, line):
        self.text.tag_remove('ocorrencia', '1.0', 'end')
        self.preview.tag_remove('ocorrencia', '1.0', 'end')
        self.text.tag_add('ocorrencia', f'{line}.0', f'{line}.end')
        shown = self._mark_preview(line)
        for widget, target in ((self.text, line), (self.preview, shown)):
            widget.see(f'{target}.0')
            widget.mark_set('insert', f'{target}.0')

    def save(self):
        try:
            self.session.save(self.text.get('1.0', 'end-1c'))
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror('Não foi possível guardar a correção', str(error), parent=self.window)
            return False
        return True

    def can_close(self):
        from .drafts import confirm_discard_or_save
        if self.working:
            messagebox.showinfo('Verificação em curso', 'Aguarde o fim da verificação; a janela '
                                'fecha sozinha quando terminar.', parent=self.window)
            return False
        return confirm_discard_or_save(self.window,
                                       self.text.get('1.0', 'end-1c') != self.session.text, self.save)

    def close(self):
        if self.can_close():
            self.window.destroy()

    def _forget(self, event):
        """Desfazer os ciclos com a janela destruída, para a recolha não esperar por uma
        thread de trabalho: aí, o Tcl do Windows aborta o processo."""
        if event.widget is not self.window:
            return
        entry = self.view.editors.get(self.revision)
        if entry and entry[0] is self.window:
            del self.view.editors[self.revision]
        self.window.__dict__.pop('correction', None)

    def set_working(self, working):
        self.working = working
        for button in self.buttons:
            button.configure(state='disabled' if working else 'normal')
        if working:
            self.hint.pack_forget()
            self.progress_text.set('A verificar a correção…')
            self.progress.pack(side='left', padx=8)
            self.progress_label.pack(side='left')
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()
            self.progress_label.pack_forget()
            self.progress_text.set('')
            self.hint.pack(side='left', padx=8)

    def audit(self):
        from . import revisions
        view, revision = self.view, self.revision
        if view.busy or self.working or not self.save():
            return

        def done(_result):
            self.working = False
            if self.window.winfo_exists():
                self.window.destroy()
            view.refresh()

        def failed(error):
            view.refresh()
            if self.window.winfo_exists():
                self.set_working(False)
                messagebox.showerror('Verificação não concluída', str(error), parent=self.window)

        self.set_working(True)
        view.task(lambda: revisions.audit_revision(revision), done, failed)

"""Ícone das janelas e comportamento no macOS (ADR-0036)."""

import sys
from pathlib import Path

ICONS = Path(__file__).resolve().parent / 'icones'


def set_icon(root):
    """Logótipo CRL nas janelas e, no macOS, na Dock.

    O ícone do pacote .app não chega: quem corre é o Python embutido, e o Tk põe na Dock
    o seu próprio ícone. No Windows acontece o mesmo com o pythonw.exe.
    """
    import tkinter as tk
    name = 'crl-mac.png' if sys.platform == 'darwin' else 'crl.png'
    try:
        root.iconphoto(True, tk.PhotoImage(master=root, file=str(ICONS / name)))
        return True
    except tk.TclError:
        return False  # Sem o ícone a aplicação funciona na mesma.


def separate_windows():
    """Impedir que o macOS junte as janelas em separadores. Chamar antes de criar a primeira.

    Com «Preferir separadores: sempre» nas Definições do Sistema, a janela «Corrigir» abria
    como separador da principal, e o botão vermelho fechava a principal e toda a aplicação.
    O Tk 8.6 não tem opção para isto: usa-se a propriedade do próprio AppKit.
    """
    if sys.platform != 'darwin':
        return False
    import ctypes
    try:
        ctypes.CDLL('/System/Library/Frameworks/AppKit.framework/AppKit')
        objc = ctypes.CDLL('/usr/lib/libobjc.A.dylib')
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        send = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool)(
            ('objc_msgSend', objc))
        send(objc.objc_getClass(b'NSWindow'),
             objc.sel_registerName(b'setAllowsAutomaticWindowTabbing:'), False)
        return True
    except (OSError, AttributeError, ValueError):
        return False  # Sem isto a aplicação funciona; só os separadores ficam como o sistema quiser.


def close_front_window(event):
    """Cmd+W: o mesmo que o botão vermelho da janela ativa; a principal não se fecha assim."""
    try:
        window = event.widget.winfo_toplevel()
    except AttributeError:  # caixa de diálogo do sistema
        return None
    if window.master is None:
        return None
    command = window.tk.call('wm', 'protocol', window._w, 'WM_DELETE_WINDOW')
    window.tk.eval(str(command)) if command else window.destroy()
    return 'break'


def _send_to_focus(root, event):
    widget = root.focus_get()
    if widget is not None:
        widget.event_generate(event)


def bind_system_commands(root, close, *, aqua=None):
    """Cmd+Q passa pelas mesmas perguntas que fechar a janela principal; Cmd+W fecha só a ativa."""
    if aqua is None:
        aqua = root.tk.call('tk', 'windowingsystem') == 'aqua'
    if not aqua:
        return
    # Sem barra de menus própria, o Tk cria «File > Close» e o Cmd+W fechava a principal.
    import tkinter as tk
    bar = tk.Menu(root)
    edit = tk.Menu(bar, tearoff=False)
    for label, event in (('Cortar', '<<Cut>>'), ('Copiar', '<<Copy>>'), ('Colar', '<<Paste>>'),
                         ('Selecionar tudo', '<<SelectAll>>')):
        edit.add_command(label=label, command=lambda name=event: _send_to_focus(root, name))
    bar.add_cascade(label='Editar', menu=edit)
    root.configure(menu=bar)
    root.createcommand('::tk::mac::Quit', close)
    root.bind_all('<Command-w>', close_front_window)

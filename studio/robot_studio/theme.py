"""Explicit dark styles, including hover, focus, pressed and disabled states."""

def configure_style(style):
    style.configure('.', background='#182536', foreground='#e4edf7', fieldbackground='#22334a', font=('DejaVu Sans', 10))
    style.configure('TEntry', fieldbackground='#22334a', foreground='#f5f7fb', selectbackground='#245e70', selectforeground='#ffffff')
    style.configure('TButton', padding=8, background='#29445f', foreground='#f5f7fb', bordercolor='#45627d', lightcolor='#29445f', darkcolor='#29445f')
    style.map('TButton', background=[('disabled', '#253342'), ('pressed', '#13565f'), ('active', '#38637f'), ('!disabled', '#29445f')], foreground=[('disabled', '#96a6b6'), ('!disabled', '#f5f7fb')], lightcolor=[('!disabled', '#29445f')], darkcolor=[('!disabled', '#29445f')])
    style.configure('TNotebook.Tab', padding=(15, 9), background='#223449', foreground='#f5f7fb')
    style.map('TNotebook.Tab', background=[('selected', '#245e70'), ('active', '#31506c')], foreground=[('!disabled', '#f5f7fb')])
    style.configure('Treeview', background='#142337', fieldbackground='#142337', foreground='#e4edf7', rowheight=28)
    style.map('Treeview', background=[('selected', '#28677b')], foreground=[('selected', '#ffffff')])
    style.configure('Treeview.Heading', background='#29445f', foreground='#f5f7fb')
    style.map('Treeview.Heading', background=[('pressed', '#13565f'), ('active', '#38637f'), ('!disabled', '#29445f')], foreground=[('!disabled', '#f5f7fb')])

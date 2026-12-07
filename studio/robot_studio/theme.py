"""Light desktop controls with explicit focus, selection and pressed colours."""
def configure_style(style):
    paper, ink, blue = '#f3f4f6', '#202933', '#164f83'
    style.configure('.', background=paper, foreground=ink, font=('DejaVu Sans',10))
    style.configure('TNotebook', borderwidth=0, tabmargins=(0,0,0,8))
    style.configure('TEntry', fieldbackground='#ffffff', foreground=ink, padding=5)
    style.configure('TButton', padding=(12,7), bordercolor='#b7bfc7', lightcolor='#ffffff', darkcolor='#d6dbe0')
    style.configure('TNotebook.Tab', padding=(18,10))
    style.configure('Treeview', background='#ffffff', fieldbackground='#ffffff', foreground=ink, rowheight=31)
    style.map('Treeview', background=[('selected',blue)], foreground=[('selected','#ffffff')])
    for name in ('TButton','TNotebook.Tab','Treeview.Heading'):
        style.configure(name, background='#ffffff', foreground=ink)
        style.map(name, background=[('selected',blue),('pressed','#c3d6e7'),('active','#e2edf6'),('!disabled','#ffffff')],
                  foreground=[('selected','#ffffff'),('!disabled',ink)])

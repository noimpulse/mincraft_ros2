"""Searchable, sectioned offline Robot API reference."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

class HelpView(ttk.Frame):

    def __init__(self, parent, path: Path):
        super().__init__(parent)
        toolbar = ttk.Frame(self)
        toolbar.pack(fill='x', pady=(0, 8))
        ttk.Label(toolbar, text='Поиск по справке').pack(side='left', padx=(0, 8))
        self.query = tk.StringVar()
        entry = ttk.Entry(toolbar, textvariable=self.query)
        entry.pack(side='left', fill='x', expand=True)
        ttk.Button(toolbar, text='Найти', command=self.search).pack(side='left', padx=6)
        self.count = ttk.Label(toolbar, text='')
        self.count.pack(side='left')
        entry.bind('<Return>', lambda event: self.search())
        body = ttk.Panedwindow(self, orient='horizontal')
        body.pack(fill='both', expand=True)
        self.toc = ttk.Treeview(body, show='tree', selectmode='browse', height=18)
        self.toc.column('#0', width=260, minwidth=180)
        body.add(self.toc, weight=1)
        frame = ttk.Frame(body)
        body.add(frame, weight=4)
        self.text = tk.Text(frame, wrap='word', bg='#111d2b', fg='#dce9f5', font=('DejaVu Sans', 11), padx=20, pady=14, selectbackground='#245e70', selectforeground='#ffffff')
        scroll = ttk.Scrollbar(frame, command=self.text.yview)
        scroll.pack(side='right', fill='y')
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(fill='both', expand=True)
        self.text.tag_configure('title', font=('DejaVu Sans', 19, 'bold'), foreground='#5ee8d1', spacing1=12, spacing3=12)
        self.text.tag_configure('heading', font=('DejaVu Sans', 14, 'bold'), foreground='#7cddf1', spacing1=18, spacing3=10)
        self.text.tag_configure('subheading', font=('DejaVu Sans', 12, 'bold'), foreground='#e4edf7', spacing1=12, spacing3=6)
        self.text.tag_configure('code', font=('DejaVu Sans Mono', 10), background='#0c1724', lmargin1=12, lmargin2=12)
        self.text.tag_configure('match', background='#8a6416', foreground='#ffffff')
        content = path.read_text(encoding='utf-8') if path.is_file() else 'Справочник API отсутствует. Переустановите приложение.'
        lab = path.with_name('lab.md')
        if lab.is_file():
            content = lab.read_text(encoding='utf-8') + '\n\n' + content
        code = False
        section = 0
        for line in content.splitlines():
            if line.startswith('```'):
                code = not code
                continue
            tag = 'code' if code else ''
            if not code and line.startswith('## '):
                mark = 'section_' + str(section)
                section += 1
                self.text.mark_set(mark, 'end-1c')
                self.text.mark_gravity(mark, 'left')
                self.toc.insert('', 'end', iid=mark, text=line[3:])
                line = line[3:]
                tag = 'heading'
            elif not code and line.startswith('### '):
                line = line[4:]
                tag = 'subheading'
            elif not code and line.startswith('# '):
                line = line[2:]
                tag = 'title'
            self.text.insert('end', line + '\n', tag)
        self.text.configure(state='disabled')
        self.toc.bind('<<TreeviewSelect>>', self.select_section)

    def select_section(self, event=None):
        selection = self.toc.selection()
        if selection:
            self.text.see(selection[0])

    def search(self):
        self.text.tag_remove('match', '1.0', 'end')
        query = self.query.get().strip()
        count = 0
        start = '1.0'
        first = None
        if query:
            while True:
                found = self.text.search(query, start, stopindex='end', nocase=True)
                if not found:
                    break
                end = f'{found}+{len(query)}c'
                self.text.tag_add('match', found, end)
                first = first or found
                count += 1
                start = end
        self.count.configure(text=f'Найдено: {count}' if query else '')
        if first:
            self.text.see(first)

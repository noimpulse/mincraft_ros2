import tkinter as tk
from tkinter import ttk

from .core import Jobs, load_settings
from .theme import configure_style


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Minecraft Robot Studio · 2.0.0')
        self.geometry('1320x900')
        self.configure(bg='#111925')
        self.settings = load_settings()
        self.jobs = Jobs(lambda kind, data: None)
        style = ttk.Style(self)
        style.theme_use('clam')
        configure_style(style)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True, padx=12, pady=8)
        self.installation = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(self.installation, text='Установка и диагностика')
        self.host = tk.StringVar(value=self.settings['host'])
        self.port = tk.IntVar(value=self.settings['port'])
        self.ws = tk.StringVar(value=self.settings['workspace'])
        for title, variable in [('Адрес Minecraft', self.host), ('TCP порт', self.port), ('Рабочая папка ROS', self.ws)]:
            ttk.Label(self.installation, text=title).pack(anchor='w', pady=(6, 0))
            ttk.Entry(self.installation, textvariable=variable).pack(fill='x')


def main():
    App().mainloop()


if __name__ == '__main__':
    main()

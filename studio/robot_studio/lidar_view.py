import math
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw


class LidarView(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        controls = ttk.Frame(self)
        controls.pack(fill='x')
        self.canvas = tk.Canvas(self, bg='#0b1420', highlightthickness=0, width=540, height=350)
        self.canvas.pack(fill='both', expand=True)
        self.cloud, self.scan = [], []
        self.canvas.bind('<Configure>', lambda event: self.draw())

    def set_samples(self, cloud, scan):
        if self.cloud != cloud or self.scan != scan:
            self.cloud, self.scan = cloud, scan
            self.draw()

    def draw(self):
        c = self.canvas
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if min(w, h) < 3:
            return
        cx, cy = w / 2, h / 2
        scale = min(w, h) / 34
        for r in (4, 8, 12, 16):
            c.create_oval(cx-r*scale, cy-r*scale, cx+r*scale, cy+r*scale, outline='#304253')
        for i, d in enumerate(self.scan):
            if d is None:
                continue
            a = -math.pi + math.tau*i/len(self.scan)
            u, v = cx-math.sin(a)*d*scale, cy-math.cos(a)*d*scale
            c.create_oval(u-2, v-2, u+2, v+2, fill='#ffa44b', outline='')
        c.create_polygon(cx,cy-7,cx-5,cy+5,cx+5,cy+5, fill='#4de2ca')
        label = 'Горизонтальный срез · вперёд ↑'
        c.create_text(12,12,text=label,anchor='nw',fill='#c5dbe7')

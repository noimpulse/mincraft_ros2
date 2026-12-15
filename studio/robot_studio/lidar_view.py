import math
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw


class LidarView(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        controls = ttk.Frame(self)
        controls.pack(fill='x')
        self.mode = tk.StringVar(value='3D')
        for label, mode in [('Облако 3D', '3D'), ('Срез сверху', '2D')]:
            ttk.Radiobutton(controls, text=label, value=mode, variable=self.mode,
                            command=self.draw).pack(side='left', padx=4)
        self.canvas = tk.Canvas(self, bg='#0b1420', highlightthickness=0, width=540, height=350)
        self.canvas.pack(fill='both', expand=True)
        self.cloud, self.scan = [], []
        self.azimuth, self.elevation = .65, .42
        self.drag = None
        self.photo = None
        self.canvas.bind('<Configure>', lambda event: self.draw())
        self.canvas.bind('<ButtonPress-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.rotate)

    def press(self, event):
        self.drag = event.x, event.y

    def rotate(self, event):
        if self.mode.get() == '3D' and self.drag:
            self.azimuth += (event.x - self.drag[0]) * .012
            self.elevation = max(-1.5, min(1.5, self.elevation + (event.y - self.drag[1]) * .012))
            self.draw()
        self.drag = event.x, event.y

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
        if self.mode.get() == '2D':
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
        else:
            ca, sa = math.cos(self.azimuth), math.sin(self.azimuth)
            ce, se = math.cos(self.elevation), math.sin(self.elevation)

            def project(x, y, z):
                return (round(cx + (sa*x - ca*y)*scale),
                        round(cy + (se*(ca*x+sa*y) - ce*z)*scale))

            image = Image.new('RGB', (w, h), '#0b1420')
            draw = ImageDraw.Draw(image)
            for i in range(-12, 13, 4):
                draw.line([project(i,-12,-.84), project(i,12,-.84)], fill='#223444')
                draw.line([project(-12,i,-.84), project(12,i,-.84)], fill='#223444')
            for x, y, z in self.cloud:
                u, v = project(x, y, z)
                t = max(0., min(1., (z+1)/4))
                color = (int(62+193*t), int(198-45*t), int(223-166*t))
                draw.rectangle((u-1,v-1,u+1,v+1),fill=color)
            ppm = f'P6\n{w} {h}\n255\n'.encode() + image.tobytes()
            self.photo = tk.PhotoImage(master=c, data=ppm, format='PPM')
            c.create_image(0,0,anchor='nw',image=self.photo)
            c.create_line(*project(0,0,0), *project(1.2,0,0), arrow='last', fill='#ffffff', width=2)
            label = '3D · вид вращается мышью' if self.cloud else '3D · нет точек в текущем кадре'
        c.create_text(12,12,text=label,anchor='nw',fill='#c5dbe7')

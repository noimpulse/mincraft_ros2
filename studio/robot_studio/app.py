import json
import math
import os
from pathlib import Path
import queue
import shlex
import shutil
import socket
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import urllib.request
import zipfile
from .core import ROOT, PROGRAMS, CACHE, Jobs, load_settings, save_settings, ros_command
from .theme import configure_style
from .help_view import HelpView
bridge_source = ROOT / 'payload/ros2_ws/src/minecraft_robot_bridge'
if not bridge_source.is_dir():
    bridge_source = ROOT.parent / 'ros2_ws/src/minecraft_robot_bridge'
sys.path.insert(0, str(bridge_source))
from minecraft_robot_bridge.network import candidate_hosts

class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title('Minecraft Robot Studio · 2.2.0')
        self.geometry('1320x900')
        self.minsize(1000, 720)
        self.configure(bg='#111925')
        self.settings = load_settings()
        self.events = queue.Queue(maxsize=2000)
        self.jobs = Jobs(lambda kind, data: self.post((kind, data)))
        PROGRAMS.mkdir(parents=True, exist_ok=True)
        self.path = None
        self.dirty = False
        self.host = tk.StringVar(value=self.settings['host'])
        self.port = tk.IntVar(value=self.settings['port'])
        self.ws = tk.StringVar(value=self.settings['workspace'])
        self.banner = tk.StringVar(value='Установите зависимости или запустите мост. Адрес: auto')
        self.imu_text = tk.StringVar(value='IMU: ожидание данных')
        self.metrics = tk.StringVar(value='Ожидание телеметрии')
        self.darkness_text = tk.StringVar(value='Темнота: — / 4095')
        style = ttk.Style(self)
        style.theme_use('clam')
        configure_style(style)
        ttk.Label(self, text='◈  MINECRAFT ROBOT STUDIO  ·  2.2', font=('DejaVu Sans', 17, 'bold')).pack(anchor='w', padx=18, pady=(13, 5))
        ttk.Label(self, textvariable=self.banner, wraplength=1180).pack(anchor='w', padx=18, pady=4)
        self.main_panes = ttk.Panedwindow(self, orient='vertical')
        self.main_panes.pack(fill='both', expand=True, padx=12, pady=8)
        self.tabs = ttk.Notebook(self.main_panes)
        self.main_panes.add(self.tabs, weight=3)
        self.dashboard = self.tab('Робот')
        self.installation = self.tab('Установка и диагностика')
        self.examples = self.tab('Библиотека примеров')
        self.editor = self.tab('Редактор')
        self.lab = self.tab('ROS 2')
        self.help = self.tab('Справка')
        self.build_dashboard()
        self.build_installation()
        self.build_examples()
        self.build_editor()
        self.build_lab()
        manual = ROOT / 'docs/help.md'
        if not manual.is_file():
            manual = ROOT.parent / 'docs/help.md'
        HelpView(self.help, manual).pack(fill='both', expand=True)
        terminal = ttk.Frame(self.main_panes)
        self.main_panes.add(terminal, weight=2)
        logbar = ttk.Frame(terminal)
        logbar.pack(fill='x')
        ttk.Label(logbar, text='Журнал процессов — высоту можно менять разделителем').pack(side='left')
        ttk.Button(logbar, text='Открыть большим окном', command=self.open_log_window).pack(side='right')
        output = ttk.Frame(terminal)
        output.pack(fill='both', expand=True)
        self.log = tk.Text(output, height=16, bg='#0c131d', fg='#dce9f5', insertbackground='#ffffff', font=('DejaVu Sans Mono', 11), wrap='word')
        scroll = ttk.Scrollbar(output, orient='vertical', command=self.log.yview)
        scroll.pack(side='right', fill='y')
        self.log.configure(yscrollcommand=scroll.set, state='disabled')
        self.log.pack(side='left', fill='both', expand=True)
        self.after(100, lambda: self.main_panes.sashpos(0, max(300, self.main_panes.winfo_height() - 300)))
        self.bind_all('<Control-s>', lambda e: self.save_file())
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(50, self.tick)

    def tab(self, name):
        f = ttk.Frame(self.tabs, padding=12)
        self.tabs.add(f, text=name)
        return f

    def post(self, event):
        try:
            self.events.put_nowait(event)
        except queue.Full:
            try:
                self.events.get_nowait()
            except queue.Empty:
                pass
            try:
                self.events.put_nowait(event)
            except queue.Full:
                pass

    def button(self, parent, text, fn):
        b = ttk.Button(parent, text=text, command=fn)
        b.pack(side='left', padx=3, pady=3)
        return b

    def row(self, parent):
        f = ttk.Frame(parent)
        f.pack(fill='x', pady=4)
        return f

    def build_dashboard(self):
        bar = self.row(self.dashboard)
        for text, fn in [('Запустить мост', self.start_bridge), ('Подключить панель', self.start_worker), ('RViz · 3D и камера', self.rviz), ('Остановить всё', self.stop_all)]:
            self.button(bar, text, fn)
        body = ttk.Panedwindow(self.dashboard, orient='horizontal')
        body.pack(fill='both', expand=True)
        scan_panel = ttk.Frame(body)
        body.add(scan_panel, weight=3)
        self.canvas = tk.Canvas(scan_panel, bg='#0b1420', highlightthickness=0, width=650, height=350)
        self.canvas.pack(fill='both', expand=True)
        card = ttk.Frame(body, padding=16)
        body.add(card, weight=2)
        ttk.Label(card, text='ДАТЧИКИ РОБОТА', font=('DejaVu Sans', 12, 'bold')).pack(anchor='w')
        ttk.Label(card, textvariable=self.darkness_text, font=('DejaVu Sans Mono', 17, 'bold'), wraplength=410).pack(anchor='w', pady=(16, 10))
        ttk.Label(card, text='0 — светлее     ·     4095 — темнее').pack(anchor='w')
        self.wheel_table = ttk.Treeview(card, columns=('motor', 'count', 'speed'), show='headings', height=4, selectmode='none')
        for key, title, width in [('motor', 'Мотор', 150), ('count', 'Энкодер', 100), ('speed', 'рад/с', 90)]:
            self.wheel_table.heading(key, text=title)
            self.wheel_table.column(key, width=width, anchor='center')
        for index, name in enumerate(['Левый передний', 'Правый передний', 'Левый задний', 'Правый задний']):
            self.wheel_table.insert('', 'end', iid=str(index), values=(name, '—', '—'))
        self.wheel_table.pack(fill='x', pady=16)
        ttk.Label(card, textvariable=self.metrics, wraplength=420).pack(anchor='w', pady=8)
        ttk.Label(card, textvariable=self.imu_text, wraplength=420).pack(anchor='w', pady=8)
        ttk.Label(card, text='Управление — из вашей программы.\nЭнкодер измеряет вращение колеса, а не путь корпуса.', wraplength=420).pack(anchor='w', pady=(14, 0))

    def build_installation(self):
        for title, var in [('Адрес Minecraft (auto — определить)', self.host), ('TCP порт', self.port), ('Рабочая папка ROS', self.ws)]:
            f = self.row(self.installation)
            ttk.Label(f, text=title, width=35).pack(side='left')
            ttk.Entry(f, textvariable=var).pack(side='left', fill='x', expand=True)
        bar = self.row(self.installation)
        self.button(bar, 'Сохранить', self.persist)
        self.button(bar, 'Диагностика', self.diagnose)
        self.button(bar, 'Автоадрес', lambda: (self.host.set('auto'), self.persist(), self.diagnose()))
        self.button(bar, 'Установить и настроить всё', lambda: self.setup(False))
        self.button(bar, 'Восстановить apt и ROS', lambda: self.setup(True))
        bar = self.row(self.installation)
        self.button(bar, 'Пересобрать ROS-пакет', self.workspace)
        self.button(bar, 'Установить мод в Minecraft', self.install_mod)
        self.diagnostic = tk.Text(self.installation, bg='#111d2b', fg='#cbdfea', wrap='word', padx=12, pady=12)
        self.diagnostic.pack(fill='both', expand=True, pady=10)
        self.diagnostic.insert('1.0', 'Целевая система: Ubuntu 24.04, обычный Linux или WSL2.\nauto: сначала 127.0.0.1, затем Windows-шлюз WSL.\nНа вкладке «API робота» описаны методы Python, аргументы и датчики.\nУстановка потребует Интернет и пароль администратора через системное окно.\n')

    def build_examples(self):
        bar = self.row(self.examples)
        for title, topic in [('Лидар', 'scan'), ('Энкодеры', 'joint_states'), ('Бампер', 'bumper'), ('Одометрия', 'odom'), ('Темнота', 'line_sensor'), ('Фары', 'headlights/state'), ('Состояние', 'status')]:
            self.button(bar, title, lambda t=topic: self.topic(t))
        self.button(bar, 'Остановить просмотр', lambda: self.jobs.stop('topic'))
        ttk.Label(self.examples, text='Примеры открываются в редакторе. Перед запуском нужен работающий мост.').pack(anchor='w', pady=14)
        listing = ttk.Treeview(self.examples, columns=('file',), show='headings', height=12)
        listing.heading('file', text='Выберите пример и откройте двойным щелчком')
        listing.column('file', width=800)
        listing.pack(fill='both', expand=True, pady=8)
        paths = {}
        for path in sorted((ROOT / 'examples').glob('*.py')):
            item = listing.insert('', 'end', values=(path.stem,))
            paths[item] = path

        def selected(event=None):
            item = listing.focus()
            if item in paths:
                self.open_example(paths[item])
        listing.bind('<Double-1>', selected)
        self.button(self.row(self.examples), 'Открыть пример', selected)
        ttk.Label(self.examples, text='Открыть → при необходимости изменить код → Запустить код.\nПримеры ожидают мост и проверяют выполнение. Стоп код — завершить скрипт.\nПри обновлении пересоберите ROS-пакет и установите новый мод, затем полностью перезапустите Minecraft.', wraplength=1000).pack(anchor='w', pady=8)

    def build_editor(self):
        bar = self.row(self.editor)
        for title, fn in [('Новая программа', self.new_file), ('Открыть файл', self.open_file), ('Открыть папку', self.open_folder), ('Сохранить', self.save_file), ('Сохранить как', lambda: self.save_file(True)), ('Запустить код', self.run_code), ('Стоп код', lambda: self.jobs.stop('code'))]:
            self.button(bar, title, fn)
        tools = self.row(self.editor)
        self.button(tools, 'Добавить src', self.open_sources)
        self.button(tools, 'Новая папка', lambda: self.create_entry(True))
        self.button(tools, 'Новый файл', lambda: self.create_entry(False))
        self.button(tools, 'Обновить дерево', self.refresh_tree)
        self.button(tools, 'Открыть в системе', self.external_editor)
        pane = ttk.Panedwindow(self.editor, orient='horizontal')
        pane.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(pane, show='tree')
        pane.add(self.tree, weight=1)
        self.tree.bind('<<TreeviewOpen>>', self.expand_folder)
        self.tree.bind('<Double-1>', self.tree_open)
        frame = ttk.Frame(pane)
        pane.add(frame, weight=5)
        self.filename = tk.StringVar(value='Новый файл')
        ttk.Label(frame, textvariable=self.filename).pack(anchor='w')
        self.code = tk.Text(frame, bg='#101c2a', fg='#dae8f5', insertbackground='#5ee8d1', undo=True, font=('DejaVu Sans Mono', 11), wrap='none')
        self.code.pack(fill='both', expand=True)
        self.code.bind('<<Modified>>', self.modified)
        self.add_folder('', PROGRAMS)

    def modified(self, event):
        if self.code.edit_modified():
            self.dirty = True
            self.code.edit_modified(False)

    def confirm_editor(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel('Изменения', 'Сохранить изменения файла?')
        return False if answer is None else self.save_file() if answer else True

    def new_file(self):
        if not self.confirm_editor():
            return
        self.code.delete('1.0', 'end')
        self.code.insert('1.0', (ROOT / 'templates/program.py').read_text(encoding='utf-8'))
        self.path = None
        self.filename.set('Новая программа.py')
        self.dirty = False
        self.code.edit_modified(False)
        self.tabs.select(self.editor)

    def open_file(self, path=None):
        if not self.confirm_editor():
            return
        path = path or filedialog.askopenfilename(initialdir=str(PROGRAMS))
        if not path:
            return
        try:
            content = Path(path).read_text(encoding='utf-8')
            self.code.delete('1.0', 'end')
            self.code.insert('1.0', content)
            self.path = Path(path)
            self.filename.set(str(path))
            self.code.edit_modified(False)
            self.dirty = False
            self.tabs.select(self.editor)
        except (OSError, UnicodeError) as ex:
            messagebox.showerror('Открытие файла', str(ex))

    def save_file(self, save_as=False):
        path = self.path
        if save_as or path is None:
            name = filedialog.asksaveasfilename(initialdir=str(PROGRAMS), defaultextension='.py', initialfile=path.name if path else 'robot_code.py')
            if not name:
                return False
            path = Path(name)
        try:
            path.write_text(self.code.get('1.0', 'end-1c'), encoding='utf-8')
        except OSError as ex:
            messagebox.showerror('Сохранение', str(ex))
            return False
        self.path = path
        self.filename.set(str(path))
        self.dirty = False
        return True

    def open_folder(self):
        name = filedialog.askdirectory(initialdir=str(PROGRAMS))
        if name:
            self.add_root(Path(name))

    def workspace_path(self):
        return Path(self.ws.get()).expanduser().absolute()

    def add_root(self, path):
        for item in self.tree.get_children():
            if Path(self.tree.item(item, 'values')[0]) == path:
                self.tree.focus(item)
                self.tree.selection_set(item)
                self.tree.see(item)
                return
        self.add_folder('', path)
        self.add_root(path)

    def open_sources(self):
        path = self.workspace_path() / 'src'
        path.mkdir(parents=True, exist_ok=True)
        self.add_root(path)
        self.tabs.select(self.editor)

    def selected_directory(self):
        item = self.tree.focus()
        values = self.tree.item(item, 'values') if item else ()
        path = Path(values[0]) if values else PROGRAMS
        return path if path.is_dir() else path.parent

    def refresh_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(*self.tree.get_children(item))
            self.tree.insert(item, 'end', text='…')
            self.tree.item(item, open=False)

    def create_entry(self, directory):
        parent = self.selected_directory()
        name = simpledialog.askstring('Создание', f'Имя в {parent} (можно вложенный путь)')
        if not name:
            return
        try:
            path = (parent / name).resolve()
            if not path.is_relative_to(parent.resolve()) or path == parent.resolve():
                raise ValueError('Выберите путь внутри текущей папки')
            if directory:
                path.mkdir(parents=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch(exist_ok=False)
                self.open_file(path)
            self.refresh_tree()
            self.add_root(path if directory else path.parent)
        except (OSError, ValueError) as ex:
            messagebox.showerror('Создание', str(ex))

    def external_editor(self):
        path = str(self.selected_directory())
        argv = ['code', path] if shutil.which('code') else ['xdg-open', path]
        self.jobs.start('external', argv)

    def build_lab(self):
        ttk.Label(self.lab, text='Рабочая область colcon', font=('DejaVu Sans', 14, 'bold')).pack(anchor='w')
        ttk.Label(self.lab, textvariable=self.ws).pack(anchor='w')
        bar = self.row(self.lab)
        self.button(bar, 'Открыть src', self.open_sources)
        self.button(bar, 'Пример узла', lambda: self.open_file(self.workspace_path() / 'src/robot_lab/robot_lab/encoder_trial.py'))
        self.button(bar, 'Создать Python-пакет', lambda: self.create_package('ament_python'))
        self.button(bar, 'Создать C++ пакет', lambda: self.create_package('ament_cmake'))
        self.button(bar, 'Собрать пакеты', self.build_packages)
        bar = self.row(self.lab)
        self.button(bar, 'Код лабиринтов', lambda: self.open_lesson('navigator.py'))
        self.button(bar, 'Код датчиков', lambda: self.open_lesson('sensors.py'))
        self.button(bar, 'Терминал ROS', lambda: self.launch_lab(['xterm','-e','bash','-i'], self.workspace_path()))
        ttk.Label(self.lab, text='Каждая команда запускается отдельным процессом. Выберите строку в списке для остановки.').pack(anchor='w')
        row = self.row(self.lab)
        self.lab_cmd = ttk.Combobox(row, width=70, values=[
            'ros2 launch robot_lab lab.launch.py',
            'ros2 param set /minecraft_robot/bridge camera_lossless true',
            'ros2 param set /minecraft_robot/bridge camera_lossless false',
            'ros2 node list', 'ros2 topic list -t', 'ros2 node info /minecraft_robot/bridge',
            'ros2 topic hz /minecraft_robot/points', 'ros2 topic hz /minecraft_robot/camera/image_raw',
            'ros2 run rqt_graph rqt_graph',
            'ros2 run robot_lab encoder_trial --ros-args -r __ns:=/minecraft_robot'])
        self.lab_cmd.current(0)
        self.lab_cmd.pack(side='left', fill='x', expand=True)
        self.button(row, 'Запустить', self.run_lab)
        self.button(row, 'Остановить выбранное', self.stop_lab)
        self.lab_jobs = ttk.Treeview(self.lab, show='tree', height=7)
        self.lab_jobs.pack(fill='both', expand=True)
        self.lab_id = 0

    def create_package(self, kind):
        name = simpledialog.askstring('ROS 2', 'Имя пакета, например my_robot')
        if not name:
            return
        if not name.isascii() or not name[0].islower() or not name.replace('_','').isalnum() or name != name.lower():
            messagebox.showerror('ROS 2', 'Используйте строчные латинские буквы, цифры и подчёркивания. Начните с буквы.')
            return
        src = self.workspace_path() / 'src'
        src.mkdir(parents=True, exist_ok=True)
        if (src/name).exists():
            messagebox.showerror('ROS 2', 'Такая папка уже есть')
            return
        deps = ['rclpy'] if kind == 'ament_python' else ['rclcpp']
        self.launch_lab(['ros2','pkg','create','--build-type',kind,'--node-name','controller',name,
                         '--dependencies',*deps,'sensor_msgs','std_msgs','geometry_msgs'], src)

    def build_packages(self):
        if self.jobs.running('workspace') or self.jobs.running('colcon'):
            return
        if self.dirty and not self.save_file():
            return
        self.launch_lab(['colcon','build','--symlink-install'], self.workspace_path(), 'colcon')

    def open_lesson(self, filename):
        folder = self.workspace_path() / 'src/maze_school/maze_school'
        if not (folder / filename).is_file():
            messagebox.showinfo('ROS 2', 'Сначала запустите мост для установки учебного пакета.')
            return
        self.add_root(folder)
        item = self.tree.focus()
        self.expand_folder()
        self.tree.item(item, open=True)
        self.open_file(folder / filename)

    def run_lab(self):
        try:
            argv = shlex.split(self.lab_cmd.get())
            if not argv or argv[0] != 'ros2':
                raise ValueError('Введите команду ros2, например ros2 node list')
            self.launch_lab(argv, self.workspace_path())
        except ValueError as ex:
            messagebox.showerror('ROS 2', str(ex))

    def launch_lab(self, argv, cwd, name=None):
        self.lab_id += 1
        name = name or f'ros-{self.lab_id}'
        if self.jobs.start(name, ros_command(argv, self.workspace_path()), cwd=cwd):
            self.lab_jobs.insert('', 'end', iid=name, text=name+'   '+shlex.join(argv))

    def stop_lab(self):
        for name in self.lab_jobs.selection():
            self.jobs.stop(name)

    def add_folder(self, parent, path):
        item = self.tree.insert(parent, 'end', text=path.name or str(path), values=(str(path),))
        if path.is_dir():
            self.tree.insert(item, 'end', text='…')

    def expand_folder(self, event=None):
        item = self.tree.focus()
        values = self.tree.item(item, 'values')
        if not values:
            return
        p = Path(values[0])
        if not p.is_dir():
            return
        self.tree.delete(*self.tree.get_children(item))
        try:
            for child in sorted(p.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                self.add_folder(item, child)
        except OSError as ex:
            self.write_log(str(ex))

    def tree_open(self, event):
        values = self.tree.item(self.tree.focus(), 'values')
        if values and Path(values[0]).is_file():
            self.open_file(values[0])

    def run_code(self):
        if not self.save_file():
            return
        argv = ['env', 'PYTHONUNBUFFERED=1', '/usr/bin/python3', str(self.path)]
        self.jobs.start('code', ros_command(argv, self.ws.get()), cwd=self.path.parent)

    def open_example(self, path):
        target = PROGRAMS / 'examples' / '2.1.0' / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(path, target)
        self.open_file(target)

    def persist(self):
        try:
            self.settings.update(host=self.host.get().strip() or 'auto', port=self.port.get(), workspace=self.ws.get())
            if not 1 <= self.settings['port'] <= 65535:
                raise ValueError('Порт должен быть 1…65535')
            self.settings['workspace'] = str(Path(self.settings['workspace']).expanduser().absolute())
            self.host.set(self.settings['host'])
            self.ws.set(self.settings['workspace'])
            save_settings(self.settings)
            return True
        except (ValueError, tk.TclError) as ex:
            messagebox.showerror('Настройки', str(ex))
            return False

    def start_bridge(self):
        if self.jobs.running('install'):
            self.banner.set('Идёт установка ROS. Дождитесь завершения установки.')
            return
        if self.jobs.running('workspace'):
            self.launch_after_build = True
            self.banner.set('ROS-пакет собирается. После успешной сборки мост запустится автоматически.')
            return
        if not self.persist():
            return
        stamp = Path(self.ws.get()) / '.studio-version'
        if not stamp.exists() or stamp.read_text().strip() != '2.2.0':
            self.write_log('Обновление ROS-пакета до 2.2.0 перед запуском моста…')
            self.launch_after_build = True
            self.workspace()
            return
        p = self.jobs.start('bridge', ros_command(['ros2', 'launch', 'minecraft_robot_bridge', 'robot.launch.py', 'host:=' + self.host.get(), 'port:=' + str(self.port.get())], self.ws.get()))
        if p:
            self.after(1200, self.start_worker)

    def start_worker(self):
        if self.jobs.running('workspace'):
            self.banner.set('Сначала дождитесь завершения сборки ROS-пакета.')
            return
        if not self.jobs.running('bridge'):
            self.banner.set('Сначала запустите мост. При ошибке сборки смотрите журнал.')
            return
        if self.jobs.running('worker'):
            return

        def incoming(line):
            try:
                self.post(('state', json.loads(line)))
            except ValueError:
                self.post(('log', line.rstrip()))
        self.jobs.start('worker', ros_command(['/usr/bin/python3', str(ROOT / 'robot_studio/ros_worker.py')], self.ws.get()), on_line=incoming)

    def rviz(self):
        self.jobs.start('rviz', ros_command(['ros2', 'run', 'rviz2', 'rviz2', '-d', str(ROOT / 'payload/robot.rviz'), '--ros-args', '-p', 'use_sim_time:=true'], self.ws.get()))

    def topic(self, name):
        self.jobs.stop('topic')
        self.after(500, lambda: self.jobs.start('topic', ros_command(['ros2', 'topic', 'echo', '/minecraft_robot/' + name] + (['--qos-reliability', 'best_effort'] if name == 'scan' else []), self.ws.get())))

    def stop_all(self):
        self.launch_after_build = False
        for name in list(self.jobs.processes):
            if not (name.startswith('ros-') or name == 'colcon'):
                continue
            self.jobs.stop(name)
        self.jobs.send('worker', {'op': 'quit'})
        for name in ('code', 'topic', 'worker', 'bridge', 'rviz', 'workspace'):
            self.jobs.stop(name)

    def setup(self, repair):
        if self.jobs.running('install'):
            self.banner.set('Установка ROS уже выполняется.')
            return
        self.stop_all()
        self.persist()

        def run():
            CACHE.mkdir(parents=True, exist_ok=True)
            log = CACHE / 'installation.log'
            root_command = ['sudo', '/bin/bash', str(ROOT / 'scripts/install_ros.sh')] + (['repair'] if repair else [])
            script = 'set -o pipefail; ' + shlex.join(root_command) + ' 2>&1 | tee ' + shlex.quote(str(log)) + '; result=${PIPESTATUS[0]}; if ((result!=0)); then echo "Ошибка установки. Нажмите Enter, чтобы закрыть окно"; read -r; fi; exit "$result"'
            p = self.jobs.start('install', ['xterm', '-geometry', '140x38', '-bg', '#0c131d', '-fg', '#dce9f5', '-fa', 'DejaVu Sans Mono', '-fs', '12', '-T', 'Robot Studio · установка ROS', '-e', 'bash', '-c', script])
            if p:
                code = p.wait()
                if log.exists():
                    self.post(('log', log.read_text(errors='replace')[-20000:]))
                if code == 0:
                    self.post(('workspace', None))
        threading.Thread(target=run, daemon=True).start()

    def workspace(self):
        if self.jobs.running('install'):
            self.banner.set('Дождитесь завершения установки ROS перед сборкой.')
            return
        if self.jobs.running('workspace'):
            self.banner.set('Сборка ROS-пакета уже выполняется. Подождите её завершения.')
            return
        launch = getattr(self, 'launch_after_build', False)
        self.stop_all()
        self.launch_after_build = launch
        p = self.jobs.start('workspace', ['bash', str(ROOT / 'scripts/setup_workspace.sh'), self.ws.get()])
        if p:
            self.banner.set('Сборка ROS-пакета… Ход выполнения — в журнале.')
        else:
            self.launch_after_build = False

    def workspace_finished(self, code):
        if self.jobs.running('workspace'):
            return
        launch = getattr(self, 'launch_after_build', False)
        self.launch_after_build = False
        if code == 0:
            self.banner.set('ROS-пакет собран.')
            if launch:
                self.start_bridge()
        else:
            self.banner.set('Сборка ROS-пакета завершилась с ошибкой. Мост не запущен; подробности в журнале.')

    def install_mod(self):
        jar = ROOT / 'payload/rosrobot-studio.jar'
        if not jar.exists():
            messagebox.showerror('Мод', 'В установщике отсутствует мод. Повторно установите официальный релиз Studio.')
            return
        folder = filedialog.askdirectory(title='Выберите папку mods нужного игрового профиля')
        if not folder:
            return
        port = self.port.get()

        def run():
            try:
                import datetime
                directory = Path(folder)
                backup = directory / 'studio-backups' / datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
                artifacts = CACHE / 'artifacts'
                artifacts.mkdir(parents=True, exist_ok=True)
                api = artifacts / 'fabric-api-0.92.2+1.20.1.jar'
                if not api.exists():
                    temp = api.with_suffix('.download')
                    urllib.request.urlretrieve('https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/0.92.2+1.20.1/fabric-api-0.92.2+1.20.1.jar', temp)
                    with zipfile.ZipFile(temp) as z:
                        if json.loads(z.read('fabric.mod.json')).get('id') != 'fabric-api' or z.testzip() is not None:
                            raise ValueError('Повреждён Fabric API')
                    temp.replace(api)
                for old in directory.glob('*.jar'):
                    try:
                        with zipfile.ZipFile(old) as z:
                            meta = json.loads(z.read('fabric.mod.json'))
                        if meta.get('id') in ('rosrobot', 'fabric-api'):
                            backup.mkdir(parents=True, exist_ok=True)
                            shutil.move(str(old), str(backup / old.name))
                    except (KeyError, ValueError, zipfile.BadZipFile):
                        continue
                shutil.copy2(jar, directory / 'rosrobot-studio.jar')
                shutil.copy2(api, directory / api.name)
                config = directory.parent / 'config/rosrobot.json'
                config.parent.mkdir(exist_ok=True)
                if config.exists():
                    shutil.copy2(config, config.with_suffix('.json.studio-backup'))
                config.write_text(json.dumps(dict(bind='0.0.0.0', port=port)))
                self.post(('log', 'Мод и Fabric API установлены. Перезапустите Minecraft. Старый мод сохранён в studio-backups.'))
            except Exception as ex:
                self.post(('log', 'Установка мода: ' + str(ex)))
        threading.Thread(target=run, daemon=True).start()

    def diagnose(self):
        if not self.persist():
            return
        host = self.host.get()
        port = self.port.get()
        ws = self.ws.get()

        def run():
            lines = ['Ubuntu 24.04 требуется для автоматической установки.', 'ROS Jazzy: ' + ('OK' if Path('/opt/ros/jazzy/setup.bash').exists() else 'НЕ УСТАНОВЛЕН → Установить всё'), 'ROS пакет: ' + ('OK' if (Path(ws) / 'install/setup.bash').exists() else 'НЕ СОБРАН → Пересобрать ROS-пакет'), 'Графический сеанс: ' + ('OK' if os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY') else 'НЕТ DISPLAY / WAYLAND_DISPLAY'), 'Кандидаты адреса: ' + ', '.join(candidate_hosts(host))]
            bridge = self.jobs.processes.get('bridge')
            if bridge and bridge.poll() is None:
                lines.append('Мост уже запущен: TCP-пробу пропускаем, мод принимает одного клиента.')
            else:
                for address in candidate_hosts(host):
                    try:
                        with socket.create_connection((address, port), timeout=0.8):
                            lines.append(f'TCP {address}:{port}: OK')
                    except OSError as ex:
                        lines.append(f'TCP {address}:{port}: {ex}')
            lines += ['Если порт недоступен: откройте мир, уберите паузу, проверьте bind=0.0.0.0 и Windows Firewall.', 'Исправление front_range включено. Не устанавливайте старые копии ROS-пакета поверх новой.']
            self.post(('diagnostic', '\n'.join(lines)))
        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def append_log(view, text):
        view.configure(state='normal')
        view.insert('end', text + '\n')
        view.see('end')
        if int(view.index('end-1c').split('.')[0]) > 2500:
            view.delete('1.0', '300.0')
        view.configure(state='disabled')

    def write_log(self, text):
        self.append_log(self.log, text)
        view = getattr(self, 'large_log', None)
        if view is not None and view.winfo_exists():
            self.append_log(view, text)

    def open_log_window(self):
        view = getattr(self, 'large_log', None)
        if view is not None and view.winfo_exists():
            view.winfo_toplevel().lift()
            return
        window = tk.Toplevel(self)
        window.title('Журнал Minecraft Robot Studio')
        window.geometry('1150x650')
        self.large_log = tk.Text(window, bg='#0c131d', fg='#dce9f5', insertbackground='#ffffff', font=('DejaVu Sans Mono', 12), wrap='word')
        scroll = ttk.Scrollbar(window, orient='vertical', command=self.large_log.yview)
        scroll.pack(side='right', fill='y')
        self.large_log.configure(yscrollcommand=scroll.set)
        self.large_log.pack(fill='both', expand=True)
        self.large_log.insert('1.0', self.log.get('1.0', 'end-1c'))
        self.large_log.configure(state='disabled')

    def on_state(self, d):
        state = d.get('telemetry')
        if not state:
            return
        status = state.get('status', 'Ожидание робота')
        self.banner.set('Робот подключён · измерения поступают · управление из программы' if status.startswith('connected:') else status)
        if state.get('telemetry_fresh') is False:
            for index in range(4):
                values = list(self.wheel_table.item(str(index), 'values'))
                self.wheel_table.item(str(index), values=(values[0], '—', '—'))
            self.darkness_text.set('Нет свежих измерений')
            self.metrics.set('Бампер и фары: нет свежих данных')
            self.imu_text.set('IMU: нет свежих данных')
            self.draw_scan([])
            return
        if status.startswith('connected:'):
            camera = {'minecraft':'рендер Minecraft', 'server_fallback':'резервный вид сервера'}.get(state.get('camera_source'), 'откройте RViz')
            level = state.get('course_level', 0)
            finish = f' · Уровень {level}/3' if level else ''
            if state.get('course_complete'):
                finish += ' · Финиш!'
            self.banner.set('Робот подключён · Камера — '+camera+finish)
        counts = state.get('encoder_ticks', [])
        speeds = state.get('wheel_velocity', [])
        for index, (count, speed) in enumerate(zip(counts, speeds)):
            values = list(self.wheel_table.item(str(index), 'values'))
            self.wheel_table.item(str(index), values=(values[0], count, f'{speed:.2f}'))
        raw = state.get('line_darkness')
        self.darkness_text.set('Нет поверхности под датчиком' if raw is None else f'Темнота: {raw} / 4095')
        self.metrics.set(f"Бампер: {('СТОЛКНОВЕНИЕ' if state.get('bumper') else 'свободно')}\nФары: {('включены' if state.get('lights') else 'выключены')} · Мод: {state.get('mod_version', '—')}")
        acceleration = ' / '.join((f'{value:.2f}' for value in state.get('accel', [])))
        gyro = state.get('angular_velocity', [0.0, 0.0, 0.0])
        self.imu_text.set(f'Ускорение XYZ, м/с²: {acceleration}\nГироскоп Z: {gyro[2]:.3f} рад/с')
        self.draw_scan(state.get('scan', []))

    def draw_scan(self, ranges):
        c = self.canvas
        c.delete('all')
        w = max(c.winfo_width(), 300)
        h = max(c.winfo_height(), 200)
        cx = w / 2
        cy = h / 2
        scale = min(w, h) / 35
        for r in (4, 8, 12, 16):
            c.create_oval(cx - r * scale, cy - r * scale, cx + r * scale, cy + r * scale, outline='#24394d')
            c.create_text(cx + 8, cy - r * scale + 10, text=str(r) + ' м', fill='#7692a4', anchor='w')
        for i, d in enumerate(ranges):
            if d is None:
                continue
            a = -math.pi + i * 2 * math.pi / max(1, len(ranges))
            x = cx - math.sin(a) * d * scale
            y = cy - math.cos(a) * d * scale
            c.create_oval(x - 2, y - 2, x + 2, y + 2, fill='#ffa44b', outline='')
        c.create_polygon(cx, cy - 12, cx - 8, cy + 9, cx + 8, cy + 9, fill='#4de2ca')
        c.create_text(12, 12, text='ЛИДАР · горизонтальный срез · 3D и камера в RViz · вперёд ↑', anchor='nw', fill='#b7cdda')

    def tick(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == 'log':
                    self.write_log(data)
                elif kind == 'state':
                    self.on_state(data)
                elif kind == 'diagnostic':
                    self.diagnostic.delete('1.0', 'end')
                    self.diagnostic.insert('1.0', data)
                elif kind == 'workspace':
                    self.workspace()
                elif kind == 'exit' and self.lab_jobs.exists(data[0]):
                    self.lab_jobs.delete(data[0])
                    self.refresh_tree()
                elif kind == 'exit' and data[0] == 'workspace':
                    self.workspace_finished(data[1])
        except queue.Empty:
            pass
        self.after(50, self.tick)

    def close(self):
        if not self.confirm_editor():
            return
        self.persist()
        self.stop_all()
        self.jobs.close()
        self.destroy()

def main():
    App().mainloop()
if __name__ == '__main__':
    main()

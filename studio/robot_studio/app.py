import json
import math
import os
from pathlib import Path
import queue
import shlex
import shutil
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import urllib.request
import zipfile
from .core import ROOT, PROGRAMS, CACHE, Jobs, load_settings, save_settings, ros_command, namespace_name, bridge_command, terminal_env
from .theme import configure_style
from .help_view import HelpView
bridge_source = ROOT / 'payload/ros2_ws/src/minecraft_robot_bridge'
if not bridge_source.is_dir():
    bridge_source = ROOT.parent / 'ros2_ws/src/minecraft_robot_bridge'
sys.path.insert(0, str(bridge_source))
from minecraft_robot_bridge.network import candidate_hosts
from minecraft_robot_bridge.monitor import Snapshot

class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title('Minecraft Robot Studio · 2.3.0')
        self.geometry('1140x760')
        self.minsize(990, 650)
        self.configure(bg='#f3f4f6')
        self.settings = load_settings()
        self.events = queue.Queue(maxsize=2000)
        self.jobs = Jobs(lambda kind, data: self.post((kind, data)))
        PROGRAMS.mkdir(parents=True, exist_ok=True)
        self.path = None
        self.dirty = False
        self.host = tk.StringVar(value=self.settings['host'])
        self.port = tk.IntVar(value=self.settings['port'])
        self.ws = tk.StringVar(value=self.settings['workspace'])
        self.namespace = tk.StringVar(value=self.settings['namespace'])
        self.monitor = Snapshot(self.namespace.get())
        self.banner = tk.StringVar(value='Ожидание моста')
        self.imu_text = tk.StringVar(value='IMU: ожидание данных')
        self.metrics = tk.StringVar(value='Ожидание телеметрии')
        self.darkness_text = tk.StringVar(value='Темнота: — / 4095')
        style = ttk.Style(self)
        style.theme_use('clam')
        configure_style(style)
        header = self.row(self)
        ttk.Label(header, text='Robot Studio', font=('DejaVu Sans',16,'bold')).pack(side='left',padx=16,pady=9)
        ttk.Label(header, textvariable=self.banner).pack(side='left',padx=12)
        self.button(header,'Открыть RViz',self.rviz)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True, padx=14, pady=8)
        self.dashboard = self.tab('Телеметрия')
        self.installation = self.tab('Подключение')
        self.editor = self.tab('Файлы')
        self.help = self.tab('API ROS 2')
        self.build_dashboard()
        self.build_installation()
        self.build_editor()
        manual = ROOT / 'docs/help.md'
        if not manual.is_file():
            manual = ROOT.parent / 'docs/help.md'
        HelpView(self.help, manual).pack(fill='both', expand=True)
        if not (self.workspace_path() / 'install/setup.bash').exists():
            self.tabs.select(self.installation)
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
        body = ttk.Panedwindow(self.dashboard, orient='horizontal')
        body.pack(fill='both', expand=True)
        scan_panel = ttk.Frame(body)
        body.add(scan_panel, weight=3)
        self.canvas = tk.Canvas(scan_panel, bg='#0b1420', highlightthickness=0, width=650, height=350)
        self.canvas.pack(fill='both', expand=True)
        card = ttk.Frame(body, padding=16)
        body.add(card, weight=2)
        ttk.Label(card, text='Колёса и датчики', font=('DejaVu Sans', 12, 'bold')).pack(anchor='w')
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
        ttk.Label(card, text='Уровень и состояние моста отображаются в верхней строке.').pack(anchor='w',pady=12)

    def build_installation(self):
        panel = self.installation
        self.connection_fields = []
        for title, var in [('Адрес игры',self.host), ('Порт TCP',self.port),
                           ('Пространство имён',self.namespace), ('Рабочая папка моста',self.ws)]:
            row = self.row(panel)
            ttk.Label(row,text=title,width=25).pack(side='left')
            field = ttk.Entry(row,textvariable=var)
            field.pack(side='left',fill='x',expand=True)
            self.connection_fields.append(field)
        bar = self.row(panel)
        self.button(bar,'Сохранить',self.persist)
        self.button(bar,'Установить ROS и мост',lambda:self.setup('full'))
        self.button(bar,'Обновить мост',self.workspace)
        self.button(bar,'Установить ROS 2 в систему',lambda:self.setup('system'))
        bar = self.row(panel)
        self.button(bar,'Установить мод',self.install_mod)
        self.button(bar,'Проверить',self.diagnose)
        self.button(bar,'Исправить установку',lambda:self.setup('repair'))
        bar = self.row(panel)
        self.start_button = self.button(bar, 'Запустить мост', self.start_bridge)
        self.stop_button = self.button(bar, 'Остановить мост', self.stop_bridge)
        self.bridge_state = ttk.Label(bar, text='Мост в Studio остановлен')
        self.bridge_state.pack(side='left', padx=12)
        self.stop_button.state(['disabled'])
        ttk.Label(panel, text='Для терминала Ubuntu', font=('DejaVu Sans',12,'bold')).pack(anchor='w',pady=(8,4))
        ttk.Label(panel, text='Вставьте первую строку в терминал. Вторую добавьте к команде запуска своей ноды.').pack(anchor='w')
        self.command = tk.Text(panel,height=3,wrap='word',font=('DejaVu Sans Mono',10),padx=10,pady=6,relief='solid',bd=1)
        self.command.pack(fill='x',pady=4)
        for var in (self.namespace,self.ws):
            var.trace_add('write',self.render_command)
        self.render_command()
        bar = self.row(panel)
        self.button(bar,'Копировать окружение',lambda:self.copy_command(0))
        self.button(bar,'Копировать аргументы ROS',lambda:self.copy_command(1))
        self.button(bar,'Журнал отдельным окном',self.open_log_window)
        self.log = tk.Text(panel,height=7,wrap='word',font=('DejaVu Sans Mono',10),padx=10,pady=8,state='disabled')
        self.log.pack(fill='both',expand=True,pady=6)

    def render_command(self,*args):
        try:
            ns = namespace_name(self.namespace.get())
            self.shell_lines = [terminal_env(self.workspace_path(),ns), '--ros-args -r __ns:=/'+ns]
            command = chr(10).join(self.shell_lines)
        except (ValueError, RuntimeError) as error:
            command = str(error)
        self.command.configure(state='normal')
        self.command.delete('1.0','end')
        self.command.insert('1.0',command)
        self.command.configure(state='disabled')

    def copy_command(self,index):
        if self.persist():
            self.clipboard_clear()
            self.clipboard_append(self.shell_lines[index])
            self.write_log('Окружение скопировано.' if index == 0 else 'Аргументы ROS скопированы.')

    def bridge_controls(self, running):
        for field in self.connection_fields:
            field.state(['disabled' if running else '!disabled'])
        self.start_button.state(['disabled' if running else '!disabled'])
        self.stop_button.state(['!disabled' if running else 'disabled'])
        label = 'Мост в Studio остановлен'
        if running:
            label = 'Мост запущен    /' + self.settings['namespace']
        self.bridge_state.configure(text=label)

    def start_bridge(self):
        if self.jobs.running('bridge') or not self.persist():
            return
        if self.jobs.running('install') or self.jobs.running('workspace'):
            self.write_log('Дождитесь окончания установки и сборки моста.')
            return
        if not (self.workspace_path()/'robot_env.bash').is_file():
            self.write_log('Сначала нажмите «Установить ROS и мост» или «Обновить мост».')
            return
        if self.monitor.read() is not None:
            self.write_log('В этом пространстве уже есть свежие данные. Остановите другой мост перед запуском.')
            return
        if self.jobs.start('bridge',bridge_command(self.settings)) is not None:
            self.bridge_controls(True)

    def stop_bridge(self):
        self.stop_button.state(['disabled'])
        self.bridge_state.configure(text='Остановка моста…')
        self.jobs.stop('bridge')

    def build_editor(self):
        bar = self.row(self.editor)
        for title, fn in [('Новая программа', self.new_file), ('Открыть файл', self.open_file), ('Открыть папку', self.open_folder), ('Сохранить', self.save_file), ('Сохранить как', lambda: self.save_file(True))]:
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
        self.code = tk.Text(frame, bg='#ffffff', fg='#202933', insertbackground='#164f83', undo=True, font=('DejaVu Sans Mono', 11), wrap='none')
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

    def persist(self):
        try:
            self.settings.update(host=self.host.get().strip() or 'auto', port=self.port.get(), workspace=self.ws.get())
            if not 1 <= self.settings['port'] <= 65535:
                raise ValueError('Порт должен быть 1…65535')
            self.settings['workspace'] = str(Path(self.settings['workspace']).expanduser().absolute())
            self.host.set(self.settings['host'])
            self.ws.set(self.settings['workspace'])
            ns = namespace_name(self.namespace.get())
            self.namespace.set(ns)
            self.settings['namespace'] = ns
            self.monitor = Snapshot(ns)
            save_settings(self.settings)
            return True
        except (OSError, ValueError, tk.TclError) as ex:
            messagebox.showerror('Настройки', str(ex))
            return False

    def rviz(self):
        if not self.persist():
            return
        ns = self.settings['namespace']
        config = ROOT/'payload/robot.rviz'
        if not config.exists():
            config = bridge_source/'rviz/minecraft_robot.rviz'
        args = ['rviz2','-d',str(config),'--ros-args','-p','use_sim_time:=true']
        for topic in ('robot_description','points','camera/image_raw','lesson/gold_mask','scan'):
            if ns != 'minecraft_robot':
                args.extend(['-r',f'/minecraft_robot/{topic}:=/{ns}/{topic}'])
        self.jobs.start('rviz',ros_command(args,self.ws.get()))

    def setup(self, mode):
        if mode != 'system' and self.jobs.running('bridge'):
            self.write_log('Остановите мост перед обновлением.')
            return
        if self.jobs.running('install') or self.jobs.running('workspace'):
            self.write_log('Дождитесь завершения текущей установки или сборки.')
            return
        if mode != 'system' and not self.persist():
            return

        def run():
            CACHE.mkdir(parents=True, exist_ok=True)
            log = CACHE / 'installation.log'
            root_command = ['sudo', '/bin/bash', str(ROOT / 'scripts/install_ros.sh'), mode]
            script = 'set -o pipefail; ' + shlex.join(root_command) + ' 2>&1 | tee ' + shlex.quote(str(log)) + '; result=${PIPESTATUS[0]}; if ((result!=0)); then echo "Ошибка установки. Нажмите Enter, чтобы закрыть окно"; read -r; fi; exit "$result"'
            p = self.jobs.start('install', ['xterm', '-geometry', '140x38', '-bg', '#0c131d', '-fg', '#dce9f5', '-fa', 'DejaVu Sans Mono', '-fs', '12', '-T', 'Robot Studio · установка ROS', '-e', 'bash', '-c', script])
            if p:
                code = p.wait()
                if log.exists():
                    self.post(('log', log.read_text(errors='replace')[-20000:]))
                if code == 0:
                    if mode == 'system':
                        self.post(('log', 'ROS 2 готов. Откройте новый терминал Bash и выполните ros2 --help.'))
                    else:
                        self.post(('workspace', None))
        threading.Thread(target=run, daemon=True).start()

    def workspace(self):
        if self.jobs.running('bridge'):
            self.write_log('Остановите мост перед обновлением.')
            return
        if self.jobs.running('install'):
            self.banner.set('Дождитесь завершения установки ROS перед сборкой.')
            return
        if self.jobs.running('workspace'):
            self.banner.set('Сборка ROS-пакета уже выполняется. Подождите её завершения.')
            return
        if self.persist():
            self.jobs.start('workspace',['bash',str(ROOT/'scripts/setup_workspace.sh'),self.ws.get()])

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
        ws = self.workspace_path()
        self.write_log('Возможные адреса игры — '+', '.join(candidate_hosts(self.host.get())))
        for path in (Path('/opt/ros/jazzy/setup.bash'),ws/'robot_env.bash',ws/'install/setup.bash'):
            self.write_log(('Найден ' if path.exists() else 'Отсутствует ')+str(path))
        self.write_log('Есть свежие данные' if self.monitor.read() else 'Проверьте терминал моста, namespace и открытый мир.')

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
        self.banner.set('Подключено' if status.startswith('connected:') else status)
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
            finish = f' · Уровень {level}/3' if level else ' · Линия' if state.get('course_type')=='line' else ''
            if state.get('course_complete'):
                finish += ' · Финиш!'
            if state.get('mod_version') != '2.3.0':
                finish += ' · Обновите мод до 2.3.0'
            self.banner.set('Подключено    Камера — '+camera+finish)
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
        c.create_text(12, 12, text='Срез лидара     ↑ вперёд', anchor='nw', fill='#b7cdda')

    def tick(self):
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == 'log':
                    self.write_log(data)
                elif kind == 'workspace':
                    self.workspace()
                elif kind == 'exit' and data[0] == 'bridge' and not self.jobs.running('bridge'):
                    self.bridge_controls(False)
                elif kind == 'exit' and data[0] == 'workspace':
                    self.write_log('Нажмите «Запустить мост».' if data[1]==0 else 'Сборка завершилась с ошибкой.')
        except queue.Empty:
            pass
        state = self.monitor.read()
        if state is None:
            state = dict(telemetry_fresh=False, status='Нет свежих данных. Проверьте мост на вкладке «Подключение».')
        self.on_state({'telemetry':state})
        self.after(200,self.tick)

    def close(self):
        if not self.confirm_editor():
            return
        if self.jobs.running('bridge') and not messagebox.askyesno(
                'Закрыть Studio?', 'Мост остановится. Программы в терминале потеряют связь с роботом. Продолжить?'):
            return
        self.persist()
        self.jobs.close()
        self.destroy()

def main():
    App().mainloop()
if __name__ == '__main__':
    main()

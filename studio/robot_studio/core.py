"""Desktop infrastructure: quoted commands, process groups, durable settings."""
import json
import os
import re
from pathlib import Path
import shlex
import signal
import subprocess
import threading
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get('XDG_DATA_HOME', str(Path.home() / '.local/share'))) / 'minecraft-robot-studio'
CONFIG = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config'))) / 'minecraft-robot-studio/settings.json'
WORKSPACE = DATA / 'workspace'
PROGRAMS = DATA / 'programs'
CACHE = DATA / 'cache'

def load_settings():
    defaults = dict(namespace='minecraft_robot', host='auto', port=8765, workspace=str(WORKSPACE))
    try:
        d = json.loads(CONFIG.read_text())
        defaults.update({k: d[k] for k in defaults if k in d})
    except (OSError, ValueError, TypeError):
        pass
    if not isinstance(defaults['host'], str) or not defaults['host'].strip():
        defaults['host'] = 'auto'
    if type(defaults['port']) is not int or not 1 <= defaults['port'] <= 65535:
        defaults['port'] = 8765
    if not isinstance(defaults['workspace'], str) or not defaults['workspace'].strip():
        defaults['workspace'] = str(WORKSPACE)
    if not isinstance(defaults['namespace'],str):
        defaults['namespace']='minecraft_robot'
    return defaults

def save_settings(d):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    temp = CONFIG.with_suffix('.tmp')
    temp.write_text(json.dumps(d, indent=2))
    temp.replace(CONFIG)

def namespace_name(value):
    name = value.strip().strip('/')
    if not all(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', part) for part in name.split('/')):
        raise ValueError('Укажите имя вроде minecraft_robot или lab/robot1')
    return name


def bridge_command(settings):
    ns = namespace_name(settings['namespace'])
    env = Path(settings['workspace']) / 'robot_env.bash'
    launch = ['ros2', 'launch', 'minecraft_robot_bridge', 'robot.launch.py',
              'host:=' + settings['host'], 'port:=' + str(settings['port']), 'namespace:=' + ns]
    return ['bash', '-c', 'set +u; source ' + shlex.quote(str(env)) + ' && exec ' + shlex.join(launch)]


def terminal_env(workspace, namespace):
    env = shlex.quote(str(Path(workspace) / 'robot_env.bash'))
    domain = shlex.quote(os.environ.get('ROS_DOMAIN_ID', '0') or '0')
    return f'source {env} && export ROS_DOMAIN_ID={domain} ROBOT_NS=/{namespace_name(namespace)}'


def ros_command(argv, workspace):
    setup = Path(workspace) / 'install/setup.bash'
    script = 'set +u; source /opt/ros/jazzy/setup.bash && '
    if setup.exists():
        script += 'source ' + shlex.quote(str(setup)) + ' && '
    # All Studio ROS peers live on this machine. The remote game uses TCP,
    # so DDS discovery does not need the Wi-Fi interface or shared memory.
    script += '(export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST FASTDDS_BUILTIN_TRANSPORTS=UDPv4; '
    script += 'unset ROS_LOCALHOST_ONLY; exec ' + shlex.join([str(x) for x in argv]) + ')'
    return ['bash', '-c', script]

class Jobs:

    def __init__(self, event):
        self.event = event
        self.processes = {}
        self.lock = threading.Lock()

    def running(self, name):
        p = self.processes.get(name)
        return p is not None and p.poll() is None

    def start(self, name, argv, cwd=None, on_line=None):
        with self.lock:
            if name in self.processes and self.processes[name].poll() is None:
                self.event('log', name + ': already running')
                return None
            try:
                p = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', bufsize=1, start_new_session=True)
            except OSError as ex:
                self.event('log', name + ': ' + str(ex))
                return None
            self.processes[name] = p
        self.event('log', '▶ ' + name)

        def watch():
            for line in p.stdout:
                if on_line:
                    try:
                        on_line(line)
                    except (ValueError, KeyError, TypeError):
                        self.event('log', line.rstrip())
                else:
                    self.event('log', line.rstrip())
            code = p.wait()
            self.event('exit', (name, code))
            self.event('log', f'■ {name}: exit {code}')
        threading.Thread(target=watch, daemon=True).start()
        return p

    def send(self, name, value):
        p = self.processes.get(name)
        if p and p.poll() is None:
            try:
                p.stdin.write(json.dumps(value) + '\n')
                p.stdin.flush()
                return True
            except (OSError, BrokenPipeError):
                pass
        return False

    def stop(self, name):
        p = self.processes.get(name)
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGINT)
            except ProcessLookupError:
                return

            def reap():
                try:
                    p.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(p.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
            threading.Thread(target=reap, daemon=True).start()

    def close(self):
        for name in list(self.processes):
            self.stop(name)

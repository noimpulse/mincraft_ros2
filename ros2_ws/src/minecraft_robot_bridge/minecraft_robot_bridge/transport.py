import collections
import select
import socket
import threading
import time
from .protocol import WheelTargets, command, telemetry
from .network import candidate_hosts

class Transport:
    """Bounded latest-frame buffer; reconnect discards every old motor command."""

    def __init__(self, host, port, timeout=0.5):
        self.host, self.port = (host, port)
        self.targets = WheelTargets(timeout)
        self.lock = threading.Lock()
        self.frames = collections.deque(maxlen=1)
        self.robot = None
        self.headlights = False
        self.generation = 0
        self.status = 'disconnected'
        self.camera = False
        self.lossless = False
        self.rx_frames = 0
        self.last_rx = None
        self.last_tick = None
        self.peer = None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def set(self, index, value):
        with self.lock:
            self.targets.set(index, value, time.monotonic())

    def set_all(self, values):
        with self.lock:
            self.targets.set_all(values, time.monotonic())

    def pop(self):
        with self.lock:
            return self.frames.pop() if self.frames else None

    def _run(self):
        while not self.stop.is_set():
            try:
                connection = None
                errors = []
                for address in candidate_hosts(self.host):
                    try:
                        connection = socket.create_connection((address, self.port), timeout=0.7)
                        self.connected_host = address
                        break
                    except OSError as ex:
                        errors.append(address + ': ' + str(ex))
                if connection is None:
                    raise ConnectionError('; '.join(errors))
                with connection as s:
                    self.peer = s
                    s.settimeout(0.2)
                    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    with self.lock:
                        self.targets.clear()
                        self.robot = None
                        self.frames.clear()
                        self.headlights = False
                        self.generation += 1
                        self.status = 'connected; waiting for robot'
                    buf = bytearray()
                    search_from = 0
                    last_rx = time.monotonic()
                    next_send = 0.0
                    while not self.stop.is_set():
                        now = time.monotonic()
                        if now - last_rx > 1.0:
                            raise TimeoutError('no telemetry for 1 second')
                        if now >= next_send:
                            with self.lock:
                                packet = command(self.robot, self.targets.sample(now), self.headlights, self.camera, self.lossless) if self.robot else None
                            if packet:
                                s.sendall(packet)
                            next_send = now + 0.05
                        ready, _, _ = select.select([s], [], [], 0.02)
                        if ready:
                            chunk = s.recv(65536)
                            if not chunk:
                                raise ConnectionError('Minecraft disconnected')
                            buf += chunk
                            if len(buf) > 12*1024*1024:
                                raise ValueError('oversized telemetry buffer')
                            while True:
                                end = buf.find(b'\n', search_from)
                                if end < 0:
                                    search_from = len(buf)
                                    break
                                line = buf[:end]
                                del buf[:end+1]
                                search_from = 0
                                d = telemetry(line)
                                last_rx = time.monotonic()
                                self.last_rx = last_rx
                                self.last_tick = d.get('tick')
                                self.rx_frames += 1
                                with self.lock:
                                    if self.robot != d['robot'] or getattr(self, 'attempt', None) != d['course_attempt']:
                                        self.attempt = d['course_attempt']
                                        self.targets.clear()
                                        self.headlights = False
                                        self.generation += 1
                                    self.robot = d['robot']
                                    self.frames.append(d)
                                    self.status = 'connected: ' + self.robot
            except (OSError, ValueError, KeyError, TypeError) as ex:
                with self.lock:
                    self.targets.clear()
                    self.robot = None
                    self.frames.clear()
                    self.status = 'disconnected: ' + str(ex)
                self.stop.wait(1.0)
            finally:
                self.peer = None

    def close(self):
        self.stop.set()
        peer = self.peer
        if peer is not None:
            try:
                peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if self.thread.is_alive():
            self.thread.join(timeout=2.0)

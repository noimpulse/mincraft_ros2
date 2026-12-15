"""Motor driver and sensor access. No distance, angle or chassis-motion commands."""
import json
import math
import time
import uuid
import rclpy
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String, Float64MultiArray
from .protocol import WHEELS

class Robot:

    def __init__(self, namespace='/minecraft_robot', timeout=12.0):
        self.namespace = namespace.rstrip('/')
        self.timeout = timeout
        self.owns_context = not rclpy.ok()
        if self.owns_context:
            rclpy.init()
        self.node = rclpy.create_node('robot_script_' + uuid.uuid4().hex[:8])
        self.latest = None
        self.received = 0.0
        self.progress = None
        self.telemetry_packets = 0
        self.bridge_status = ''
        self.results = {}
        self.closed = False
        self.identity = None
        self.targets = [0.0] * 4
        self.pub = self.node.create_publisher(String, self.namespace + '/command', 10)
        self.wheel_pub = self.node.create_publisher(Float64MultiArray, self.namespace + '/wheel_commands', 10)
        self.subscriptions = [self.node.create_subscription(String, self.namespace + '/telemetry', self._telemetry, qos_profile_sensor_data), self.node.create_subscription(String, self.namespace + '/command_result', self._result, 10), self.node.create_subscription(String, self.namespace + '/status', self._status, 10)]

    def _telemetry(self, msg):
        self.telemetry_packets += 1
        self.latest = json.loads(msg.data)
        progress = tuple(self.latest.get(key) for key in ('robot', 'dimension', 'tick', 'time'))
        if progress != self.progress:
            self.progress = progress
            self.received = time.monotonic()

    def _status(self, msg):
        self.bridge_status = msg.data

    def _result(self, msg):
        result = json.loads(msg.data)
        self.results[result.get('id')] = result
        if len(self.results) > 128:
            self.results.pop(next(iter(self.results)))

    def _spin(self, seconds=0.05):
        rclpy.spin_once(self.node, timeout_sec=seconds)

    def _online(self):
        if self.latest is None or time.monotonic() - self.received > 1.0:
            raise ConnectionError('Нет обновлений игрового тика более 1 с. Проверьте паузу Minecraft и TCP-связь. ' + self.bridge_status)
        if self.identity and self.identity != (self.latest['robot'], self.latest.get('dimension')):
            raise ConnectionError('Робот или мир изменился. Запустите программу заново.')

    def ready(self):
        end = time.monotonic() + self.timeout
        while time.monotonic() < end:
            self._spin()
            if self.latest is not None and time.monotonic() - self.received <= 1.0 and self.pub.get_subscription_count() > 0 and (self.wheel_pub.get_subscription_count() > 0):
                self.identity = (self.latest['robot'], self.latest.get('dimension'))
                self._online()
                self.require('encoder_ticks')
                self.require('force_dynamics')
                return self
        commands = self.pub.get_subscription_count()
        wheels = self.wheel_pub.get_subscription_count()
        details = f' namespace={self.namespace}; command subscribers={commands}; wheel subscribers={wheels}; telemetry packets={self.telemetry_packets}; status={self.bridge_status or "не получен"}'
        if commands > 0 and wheels > 0:
            if self.latest is None:
                raise TimeoutError('ROS-мост найден, но сообщения telemetry не доставлены клиенту. По одному discovery нельзя определить причину: нужны строки net2 diagnostics из журнала моста.' + details)
            raise TimeoutError('ROS-мост найден, но полученные игровые снимки не обновляются. Проверьте паузу мира и game_tick в net2 diagnostics.' + details)
        if self.latest is not None:
            raise TimeoutError('Телеметрия ROS получена, но подписчики команд моста не обнаружены. Остановите процессы Studio и перезапустите мост и программу в одном ROS-окружении.' + details)
        raise TimeoutError('Нет обмена с ROS-мостом в указанном namespace. Запустите мост; проверьте ROS_DOMAIN_ID, RMW и локальное обнаружение ROS.' + details)

    def require(self, feature):
        self._online()
        if feature not in self.latest.get('protocol_features', '').split(','):
            raise RuntimeError('Нет функции ' + feature + '. Установите мод Studio 2.4.0 и перезапустите Minecraft.')

    def _publish(self, request):
        msg = String()
        msg.data = json.dumps(request, allow_nan=False)
        self.pub.publish(msg)

    def lights(self, on=True):
        self.require('lights')
        request = dict(id=uuid.uuid4().hex, op='lights', value=bool(on))
        end = time.monotonic() + 5.0
        next_send = 0.0
        while time.monotonic() < end:
            if time.monotonic() >= next_send:
                self._publish(request)
                next_send = time.monotonic() + 0.2
            self.step(0.05)
            result = self.results.get(request['id'])
            if result and result['status'] == 'error':
                raise RuntimeError(result['detail'])
            if result and result['status'] == 'accepted' and (self.latest.get('headlights') == bool(on)):
                return
        raise TimeoutError('Minecraft не подтвердил состояние фар. Проверьте версию мода.')

    def _motors(self):
        msg = Float64MultiArray()
        msg.data = list(self.targets)
        self.wheel_pub.publish(msg)

    def set_wheels(self, values):
        """Four encoder-regulated shaft speeds in rad/s: FL, FR, RL, RR."""
        values = [float(v) for v in values]
        if len(values) != 4 or not all((math.isfinite(v) and abs(v) <= 20 for v in values)):
            raise ValueError('Нужны четыре скорости моторов от -20 до 20 рад/с')
        self._online()
        self.targets = values
        self._motors()

    def set_wheel(self, wheel, speed):
        index = WHEELS.index(wheel) if isinstance(wheel, str) else wheel
        if type(index) is not int or not 0 <= index < 4:
            raise ValueError('Номер мотора: 0..3')
        values = list(self.targets)
        values[index] = speed
        self.set_wheels(values)

    def step(self, seconds=0.05):
        """Refresh motor commands and receive sensors; no motion plan or auto-completion."""
        if not math.isfinite(seconds) or not 0 <= seconds <= 0.5:
            raise ValueError('Шаг цикла: 0..0.5 с')
        end = time.monotonic() + seconds
        while True:
            self._online()
            self._motors()
            self._spin(min(0.05, max(0, end - time.monotonic())))
            self._online()
            if time.monotonic() >= end:
                return dict(self.latest)

    def sensors(self):
        self._spin(0.0)
        self._online()
        return dict(self.latest)

    def encoders(self):
        return list(self.sensors()['encoder_ticks'])

    def stop(self):
        self.targets = [0.0] * 4
        if self.closed or not rclpy.ok():
            return
        request = dict(id=uuid.uuid4().hex, op='stop')
        for _ in range(4):
            self._motors()
            self._publish(request)
            self._spin(0.03)

    def close(self):
        if self.closed:
            return
        try:
            self.stop()
        finally:
            self.closed = True
            self.node.destroy_node()
            if self.owns_context and rclpy.ok():
                rclpy.shutdown()

    def __enter__(self):
        try:
            return self.ready()
        except BaseException:
            self.close()
            raise

    def __exit__(self, *args):
        self.close()

"""Read-only telemetry monitor. Never publishes robot commands."""
import json
import queue
import sys
import threading
import time
import rclpy
from rclpy.node import Node
from rclpy.clock import Clock, ClockType
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String

class Worker(Node):

    def __init__(self):
        super().__init__('studio_monitor', namespace='minecraft_robot')
        self.commands = queue.Queue()
        self.state = {}
        self.last_rx = 0.0
        self.progress = None
        self.kept = [self.create_subscription(String, 'telemetry', self.telemetry, qos_profile_sensor_data), self.create_subscription(String, 'status', lambda m: self.state.update(status=m.data), 10)]
        threading.Thread(target=self.read, daemon=True).start()
        self.timer = self.create_timer(0.15, self.tick, clock=Clock(clock_type=ClockType.SYSTEM_TIME))

    def telemetry(self, msg):
        try:
            data = json.loads(msg.data)
            self.state.update(data)
            progress = tuple(data.get(key) for key in ('robot', 'dimension', 'tick', 'time'))
            if progress != self.progress:
                self.progress = progress
                self.last_rx = time.monotonic()
            self.state['lights'] = self.state.get('headlights', False)
        except (ValueError, TypeError):
            pass

    def read(self):
        for line in sys.stdin:
            try:
                self.commands.put(json.loads(line))
            except ValueError:
                pass
        self.commands.put({'op': 'quit'})

    def tick(self):
        while not self.commands.empty():
            if self.commands.get().get('op') == 'quit':
                rclpy.shutdown()
                return
        state = dict(self.state)
        state['telemetry_fresh'] = self.progress is not None and time.monotonic() - self.last_rx <= 1.0
        state['telemetry_age'] = max(0.0, time.monotonic() - self.last_rx) if self.progress is not None else None
        if not state['telemetry_fresh']:
            state['status'] = 'Нет обновлений Minecraft. Проверьте паузу мира и TCP-связь; прежний скан не является текущим измерением.'
            for key in ('scan', 'encoder_ticks', 'wheel_velocity', 'line_darkness', 'accel', 'angular_velocity', 'bumper', 'lights'):
                state.pop(key, None)
        elif state.get('mod_version') != '2.0.0':
            state['status'] = 'Установлен старый мод. Нужен мод 2.0.0: установите мод и перезапустите Minecraft.'
        print(json.dumps({'telemetry': state}, allow_nan=False), flush=True)

def main():
    rclpy.init()
    node = Worker()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
if __name__ == '__main__':
    main()

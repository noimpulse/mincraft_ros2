"""Автономный узел для /rosrobot line. Запускать в начальном направлении трассы."""
import math
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu
from std_msgs.msg import Bool, Float64MultiArray, Int32, String
from .edge import steering


class LineFollower(Node):
    def __init__(self):
        super().__init__('line_follower')
        self.threshold = self.declare_parameter('threshold', 2200).value
        self.speed = self.declare_parameter('speed', 3.0).value
        if not 0 < self.threshold < 4095 or not 0 < self.speed <= 12:
            raise ValueError('Ожидается порог 1…4094 и скорость от 0 до 12 рад/с')
        self.motor = self.create_publisher(Float64MultiArray, 'wheel_commands', 1)
        self.samples = {}
        self.initial_yaw = None
        self.done = False
        self.create_subscription(Imu, 'imu', self.imu, qos_profile_sensor_data)
        for topic, kind in [('line_sensor',Int32), ('bumper',Bool),
                            ('course/complete',Bool), ('course/type',String)]:
            self.create_subscription(kind, topic, lambda msg, key=topic: self.store(key,msg.data), 1)
        self.create_timer(.05, self.update)
        self.get_logger().info('Ожидаю трассу /rosrobot line и показания датчиков')

    def store(self, key, value):
        self.samples[key] = (time.monotonic(), value)

    def imu(self, msg):
        q = msg.orientation
        yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
        self.store('imu', (yaw, msg.angular_velocity.z))

    def stop(self):
        self.motor.publish(Float64MultiArray(data=[0.]*4))

    def update(self):
        now = time.monotonic()
        keys = ('imu','line_sensor','bumper','course/complete','course/type')
        if any(k not in self.samples or now-self.samples[k][0] > .45 for k in keys):
            self.stop()
            return
        values = {k:self.samples[k][1] for k in keys}
        if values['course/type'] != 'line':
            self.stop()
            return
        if values['course/complete'] or values['bumper'] or values['line_sensor'] < 0:
            self.stop()
            self.done = True
            self.get_logger().info('Финиш' if values['course/complete'] else 'Остановка по бамперу или потере поверхности')
            return
        yaw, rate = values['imu']
        if self.initial_yaw is None:
            self.initial_yaw = yaw
        speeds = steering(values['line_sensor'], self.initial_yaw-yaw, rate, self.threshold, self.speed)
        self.motor.publish(Float64MultiArray(data=speeds))


def main(args=None):
    rclpy.init(args=args)
    node = LineFollower()
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=.1)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        if rclpy.ok():
            node.stop()
        node.destroy_node()
        rclpy.try_shutdown()

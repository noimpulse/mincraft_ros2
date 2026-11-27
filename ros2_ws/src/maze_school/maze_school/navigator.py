"""Узел управления. Запускайте на старте трассы с остановленными моторами."""
import math
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import Bool, Float64MultiArray, Int64MultiArray
from . import level_1, level_2, level_3
from .steering import Controller, STOP

ROUTES = {1: level_1.ROUTE, 2: level_2.ROUTE, 3: level_3.ROUTE}


class Navigator(Node):
    def __init__(self):
        super().__init__('maze_driver')
        self.requested = self.declare_parameter('level', 0).value
        if self.requested not in (0,1,2,3):
            raise ValueError('level должен быть от 0 до 3')
        self.out = self.create_publisher(Float64MultiArray, 'wheel_commands', 1)
        self.session = None
        self.driver = None
        self.samples = {}
        self.done = False
        self.create_subscription(Int64MultiArray, 'course/state', self.course, 1)
        self.create_subscription(Int64MultiArray, 'encoder_ticks', lambda m:self.record('ticks', m.data), 1)
        self.create_subscription(Bool, 'bumper', self.bumper, 1)
        self.create_subscription(Imu, 'imu', self.imu, qos_profile_sensor_data)
        self.create_subscription(LaserScan, 'scan', lambda m:self.record('scan', m.ranges), qos_profile_sensor_data)
        self.create_timer(.1, self.control)

    def send(self, speeds):
        self.out.publish(Float64MultiArray(data=list(speeds)))

    def record(self, name, value):
        self.samples[name] = time.monotonic(), value

    def finish(self, reason):
        self.send(STOP)
        self.get_logger().info(reason)
        self.done = True

    def course(self, msg):
        level, attempt, complete = msg.data
        if complete:
            self.finish('Финиш подтверждён игрой')
            return
        if self.session != (level, attempt):
            if self.requested and self.session and level != self.requested:
                self.finish('Выбранный уровень завершён')
                return
            self.send(STOP)
            self.samples.clear()
            self.session = level, attempt
            self.driver = None
            if level in ROUTES and self.requested in (0,level):
                self.driver = Controller(ROUTES[level])
                self.get_logger().info(f'Уровень {level}. Начинаю маршрут')
            else:
                self.get_logger().info('Ожидаю старт нужного уровня. В игре используйте /rosrobot maze')
        self.record('course', level)

    def bumper(self, msg):
        self.record('bumper', msg.data)
        if self.driver and msg.data:
            self.finish('Контакт со стеной. Для повтора выполните /rosrobot restart и запустите узел заново')

    def imu(self, msg):
        q = msg.orientation
        yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))
        pitch = math.asin(max(-1., min(1., 2*(q.w*q.y-q.z*q.x))))
        self.record('imu', (yaw, msg.angular_velocity.z, pitch))

    def control(self):
        if not self.driver or self.done:
            return
        now = time.monotonic()
        if any(name not in self.samples or now-self.samples[name][0] > .45
               for name in ('course','ticks','bumper','imu','scan')):
            self.send(STOP)
            return
        try:
            previous = self.driver.index
            speeds = self.driver.update(self.samples['ticks'][1], *self.samples['imu'][1],
                                        self.samples['scan'][1])
            if previous != self.driver.index:
                self.get_logger().info(f'Участок {self.driver.index+1}')
            self.send(speeds)
        except (RuntimeError, ValueError, IndexError) as error:
            self.finish(str(error))


def main(args=None):
    rclpy.init(args=args)
    node = Navigator()
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=.1)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        if rclpy.ok():
            node.send(STOP)
        node.destroy_node()
        rclpy.try_shutdown()

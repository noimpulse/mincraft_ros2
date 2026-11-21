"""A single encoder experiment. Restart the node for another trial."""
import time
import math
import rclpy
from rclpy.node import Node
from rclpy.clock import Clock, ClockType
from std_msgs.msg import Bool, Float64MultiArray, Int64MultiArray


class Trial(Node):
    def __init__(self):
        super().__init__('encoder_trial')
        self.speed = self.declare_parameter('speed', 2.0).value
        self.limit = self.declare_parameter('ticks', 512).value
        if not math.isfinite(self.speed) or not 0 < abs(self.speed) <= 20 or self.limit <= 0:
            raise ValueError('Check speed (rad/s) and positive ticks')
        self.out = self.create_publisher(Float64MultiArray, 'wheel_commands', 1)
        self.create_subscription(Int64MultiArray, 'encoder_ticks', self.counts, 1)
        self.create_subscription(Bool, 'bumper', self.contact, 1)
        self.first = self.latest = None
        self.blocked = False
        self.last_ticks = self.last_bumper = -math.inf
        self.deadline = time.monotonic() + 15
        self.done = False
        # The watchdog must still run if the simulation clock freezes.
        self.create_timer(.05, self.update, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def counts(self, msg):
        if len(msg.data) == 4:
            self.latest = list(msg.data)
            self.last_ticks = time.monotonic()

    def contact(self, msg):
        self.blocked |= msg.data
        self.last_bumper = time.monotonic()

    def send(self, speed):
        self.out.publish(Float64MultiArray(data=[float(speed)]*4))

    def update(self):
        now = time.monotonic()
        fresh = now - min(self.last_ticks, self.last_bumper) < .35
        reason = None
        if self.blocked:
            reason = 'Контакт с препятствием'
        elif now >= self.deadline:
            reason = 'Истекло время опыта'
        elif not fresh:
            if self.first is None:
                return
            reason = 'Потеряны данные датчиков'
        else:
            if self.first is None:
                self.first = self.latest
            travel = [abs(b-a) for a,b in zip(self.first, self.latest)]
            if min(travel) >= self.limit:
                reason = f'Достигнут порог энкодеров {travel}'
        if reason:
            self.send(0.)
            self.get_logger().info(reason)
            self.done = True
        else:
            self.send(self.speed)


def main(args=None):
    rclpy.init(args=args)
    node = Trial()
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=.1)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        if rclpy.ok():
            node.send(0.)
        node.destroy_node()
        rclpy.try_shutdown()

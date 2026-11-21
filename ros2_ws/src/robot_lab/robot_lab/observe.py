"""Inspect standard ROS messages. No simulator imports or motor commands."""
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2, Image
from std_msgs.msg import Bool


class Observer(Node):
    def __init__(self):
        super().__init__('observer')
        self.frames = self.scans = self.points = 0
        self.finished = False
        self.create_subscription(Image, 'camera/image_raw', self.image, qos_profile_sensor_data)
        self.create_subscription(PointCloud2, 'points', self.cloud, qos_profile_sensor_data)
        self.create_subscription(Bool, 'course/complete', self.finish, 1)
        self.create_timer(1., self.report)

    def image(self, msg):
        self.frames += 1

    def cloud(self, msg):
        self.scans += 1
        self.points = msg.width * msg.height

    def finish(self, msg):
        if msg.data and not self.finished:
            self.get_logger().info('Финиш B достигнут')
        self.finished = msg.data

    def report(self):
        self.get_logger().info(f'За интервал: кадров {self.frames}, сканов {self.scans}, '
                               f'точек в последнем скане {self.points if self.scans else 0}')
        self.frames = self.scans = 0


def main(args=None):
    rclpy.init(args=args)
    node = Observer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

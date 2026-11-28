"""Показывает маску жёлтых объектов и расстояние до препятствия перед лидаром."""
from array import array
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image, PointCloud2
from std_msgs.msg import Float32
from .perception import gold_mask, nearest_ahead


class Sensors(Node):
    def __init__(self):
        super().__init__('vision_and_lidar')
        self.mask = self.create_publisher(Image, 'lesson/gold_mask', 1)
        self.distance = self.create_publisher(Float32, 'lesson/clearance', 1)
        self.create_subscription(Image, 'camera/image_raw', self.image, qos_profile_sensor_data)
        self.create_subscription(PointCloud2, 'points', self.cloud, qos_profile_sensor_data)

    def image(self, msg):
        pixels = gold_mask(msg)
        result = Image()
        result.header = msg.header
        result.height, result.width = pixels.shape
        result.encoding = 'mono8'
        result.step = msg.width
        result.data = array('B', (pixels.astype('uint8')*255).tobytes())
        self.mask.publish(result)
        self.get_logger().info(f'Жёлтые пиксели {pixels.mean():.1%}', throttle_duration_sec=1.)

    def cloud(self, msg):
        distance = nearest_ahead(msg)
        self.distance.publish(Float32(data=distance))
        self.get_logger().info(f'Впереди {distance:.2f} м от лидара', throttle_duration_sec=1.)


def main(args=None):
    rclpy.init(args=args)
    node = Sensors()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

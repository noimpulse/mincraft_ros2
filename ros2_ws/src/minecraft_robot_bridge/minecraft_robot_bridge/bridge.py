from array import array
import math
import json
import time
import os
import signal
import threading
import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from builtin_interfaces.msg import Time
from geometry_msgs.msg import TransformStamped, Twist
from sensor_msgs.msg import PointCloud2, Image, CameraInfo, CompressedImage
from . import imaging
from .monitor import Snapshot
from nav_msgs.msg import Odometry
from rosgraph_msgs.msg import Clock as ClockMessage
from sensor_msgs.msg import LaserScan, Imu, JointState, Range
from std_msgs.msg import Float64, Float64MultiArray, Bool, String, Int64MultiArray, Int32
from tf2_ros import TransformBroadcaster
from .protocol import WHEELS
from .transport import Transport
from .control import EncoderOdometry, wheel_speeds, tilt
from .commands import Commands, decode_request

def quaternion(q, yaw, pitch, roll):
    cy, sy = math.cos(yaw/2), math.sin(yaw/2)
    cp, sp = math.cos(pitch/2), math.sin(pitch/2)
    cr, sr = math.cos(roll/2), math.sin(roll/2)
    q.x, q.y = cy*cp*sr-sy*sp*cr, cy*sp*cr+sy*cp*sr
    q.z, q.w = sy*cp*cr-cy*sp*sr, cy*cp*cr+sy*sp*sr

class Bridge(Node):

    def __init__(self):
        super().__init__('bridge')
        host = self.declare_parameter('host', 'auto').value
        port = self.declare_parameter('port', 8765).value
        timeout = self.declare_parameter('command_timeout', 0.5).value
        self.declare_parameter('camera_lossless', False)
        self.publish_clock = self.declare_parameter('publish_clock', True).value
        self.transport = Transport(host, port, timeout)
        self.commands = Commands(self.transport)
        self.last_camera = (0., "")
        self.latest = None
        self.received = 0.0
        self.identity = None
        self.simtime = 0.0
        self.published_frames = 0
        self.poll_stage = 'starting'
        self.last_status_publish = -math.inf
        self.diagnostics_stop = threading.Event()
        self.encoder = EncoderOdometry()
        self.subscriptions_kept = [self.create_subscription(Float64, f'wheels/{name}/command', lambda msg, i=i: self.one_wheel(i, msg), 10) for i, name in enumerate(WHEELS)]
        self.subscriptions_kept.append(self.create_subscription(Float64MultiArray, 'wheel_commands', self.all_wheels, 10))
        self.subscriptions_kept.extend([self.create_subscription(String, 'command', self.command, 10), self.create_subscription(Bool, 'headlights/command', self.lights, 10)])
        self.subscriptions_kept.append(self.create_subscription(Twist, 'cmd_vel', self.velocity, 1))
        self.cloud_pub = self.create_publisher(PointCloud2, 'points', qos_profile_sensor_data)
        self.image_pub = self.create_publisher(Image, 'camera/image_raw', qos_profile_sensor_data)
        self.compressed_pub = self.create_publisher(CompressedImage, 'camera/image_raw/compressed', qos_profile_sensor_data)
        self.source_pub = self.create_publisher(String, 'camera/source', 1)
        self.info_pub = self.create_publisher(CameraInfo, 'camera/camera_info', qos_profile_sensor_data)
        self.monitor = Snapshot(self.get_namespace())
        self.type_pub = self.create_publisher(String, 'course/type', 1)
        self.level_pub = self.create_publisher(Int32, 'course/level', 1)
        self.course_pub = self.create_publisher(Int64MultiArray, 'course/state', 1)
        self.finish_pub = self.create_publisher(Bool, 'course/complete', 1)
        self.scan_pub = self.create_publisher(LaserScan, 'scan', qos_profile_sensor_data)
        self.imu_pub = self.create_publisher(Imu, 'imu', qos_profile_sensor_data)
        self.joint_pub = self.create_publisher(JointState, 'joint_states', 10)
        self.odom_pub = self.create_publisher(Odometry, 'odom', 10)
        self.range_pub = self.create_publisher(Range, 'front_range', qos_profile_sensor_data)
        self.bumper_pub = self.create_publisher(Bool, 'bumper', 10)
        self.status_pub = self.create_publisher(String, 'status', 10)
        self.lights_pub = self.create_publisher(Bool, 'headlights/state', 10)
        self.telemetry_pub = self.create_publisher(String, 'telemetry', qos_profile_sensor_data)
        self.result_pub = self.create_publisher(String, 'command_result', 10)
        self.line_pub = self.create_publisher(Int32, 'line_sensor', 10)
        self.ticks_pub = self.create_publisher(Int64MultiArray, 'encoder_ticks', 10)
        self.clock_pub = self.create_publisher(ClockMessage, '/clock', 10) if self.publish_clock else None
        self.tf = TransformBroadcaster(self)
        self.last_status = None
        self.last_lidar_warning = -math.inf
        self.timer = self.create_timer(0.02, self.poll, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.transport.start()
        self.get_logger().info('net2: ROS discovery=' + os.environ.get('ROS_AUTOMATIC_DISCOVERY_RANGE', 'default')
            + ' RMW=' + os.environ.get('RMW_IMPLEMENTATION', 'default')
            + ' transport=' + os.environ.get('FASTDDS_BUILTIN_TRANSPORTS', 'default')
            + ' domain=' + os.environ.get('ROS_DOMAIN_ID', '0'))
        self.diagnostics_thread = threading.Thread(target=self.diagnostics, daemon=True)
        self.diagnostics_thread.start()

    def diagnostics(self):
        while not self.diagnostics_stop.wait(5.0):
            age = time.monotonic() - self.transport.last_rx if self.transport.last_rx is not None else None
            self.get_logger().info('net2 diagnostics: tcp_rx=' + str(self.transport.rx_frames)
                + ' game_tick=' + str(self.transport.last_tick)
                + ' tcp_age=' + ('none' if age is None else f'{age:.2f}s')
                + ' ros_frames=' + str(self.published_frames)
                + ' stage=' + self.poll_stage)

    def one_wheel(self, index, msg):
        try:
            self.transport.set(index, msg.data)
        except ValueError as ex:
            self.get_logger().warning(str(ex))

    def all_wheels(self, msg):
        try:
            self.transport.set_all(list(msg.data))
        except ValueError as ex:
            self.get_logger().warning(str(ex))

    def velocity(self, msg):
        try:
            self.transport.set_all(wheel_speeds(msg.linear.x, msg.angular.z))
        except ValueError as ex:
            self.get_logger().warning(str(ex))

    def lights(self, msg):
        with self.transport.lock:
            self.transport.headlights = msg.data

    def publish_result(self, value):
        if value:
            msg = String()
            msg.data = json.dumps(value)
            self.result_pub.publish(msg)

    def command(self, msg):
        try:
            request = decode_request(msg.data)
            value = self.commands.execute(request, self.latest, self.received, time.monotonic())
            self.publish_result(value)
        except (ValueError, TypeError) as ex:
            self.get_logger().warning(str(ex))

    def poll(self):
        self.poll_stage = 'status'
        state = self.transport.status
        if state != self.last_status:
            self.get_logger().info(state)
            self.last_status = state
        if time.monotonic() - self.last_status_publish >= 1.0:
            msg = String()
            msg.data = state
            self.poll_stage = 'status_pub'
            self.status_pub.publish(msg)
            self.last_status_publish = time.monotonic()
        self.poll_stage = 'read TCP frame'
        self.transport.lossless = self.get_parameter('camera_lossless').value
        self.transport.camera = any(p.get_subscription_count() for p in (self.image_pub,self.info_pub,self.compressed_pub,self.source_pub))
        d = self.transport.pop()
        if d is None:
            self.poll_stage = 'waiting TCP frame'
            return
        identity = (d['robot'], d.get('dimension'), self.transport.generation, d.get('course_attempt', 0))
        if identity != self.identity or d['time'] < self.simtime:
            self.encoder = EncoderOdometry()
            self.identity = identity
            self.last_camera = (0., "")
        dt = d['time'] - self.simtime
        self.simtime = d['time']
        codec = 'png' if 'png' in d else 'jpeg'
        xyz, rgb, encoded = (d.pop(key, None) for key in ('xyz','rgb',codec))
        if 'lidar_error' in d and time.monotonic() - self.last_lidar_warning >= 5:
            self.get_logger().warning('Пропущено облако лидара: ' + d['lidar_error'])
            self.last_lidar_warning = time.monotonic()
        if encoded is not None or rgb is not None:
            self.last_camera = (time.monotonic(), 'minecraft' if encoded is not None else 'server_fallback')
        if time.monotonic()-self.last_camera[0] < 1.5:
            d['camera_source'] = self.last_camera[1]
        self.latest = d
        self.received = time.monotonic()
        roll, pitch = tilt(d['orientation'])
        self.encoder.update(d['wheel_position'], dt, pitch)
        d['encoder_pose'] = list(self.encoder.pose)
        telemetry = String()
        telemetry.data = json.dumps(d, allow_nan=False)
        self.poll_stage = 'publish telemetry'
        self.poll_stage = 'telemetry_pub'
        self.telemetry_pub.publish(telemetry)
        local_display = dict(d, cloud_preview=imaging.preview_points(xyz)) if xyz is not None else d
        self.monitor.write(local_display, state)
        self.published_frames += 1
        self.poll_stage = 'publish sensors'
        status = String()
        status.data = state + ' dimension=' + d.get('dimension', 'unknown') + ' features=' + d.get('protocol_features', 'legacy_mod')
        if 'lidar_error' in d:
            status.data += ' lidar_error=' + d['lidar_error']
        self.poll_stage = 'status_pub'
        self.status_pub.publish(status)
        if self.publish_clock:
            ns = round(d['time'] * 1000000000.0)
            stamp = Time(sec=ns // 1000000000, nanosec=ns % 1000000000)
            c = ClockMessage()
            c.clock = stamp
            self.poll_stage = 'clock_pub'
            self.clock_pub.publish(c)
        else:
            stamp = self.get_clock().now().to_msg()
        if xyz is not None:
            self.cloud_pub.publish(imaging.point_cloud(stamp, xyz))
        if encoded is not None or rgb is not None:
            try:
                if encoded is not None:
                    capture = stamp
                    if self.publish_clock:
                        ns = d['image_tick'] * 50_000_000
                        capture = Time(sec=ns//1_000_000_000, nanosec=ns%1_000_000_000)
                    image, info = imaging.camera(capture, *imaging.unpack_image(encoded, d['vfov'], codec))
                    compressed = CompressedImage()
                    compressed.header = image.header
                    compressed.format = f'rgb8; {codec} compressed bgr8'
                    compressed.data = array('B', encoded)
                    self.compressed_pub.publish(compressed)
                    source = 'minecraft'
                else:
                    image, info = imaging.camera(stamp, rgb)
                    source = 'server_fallback'
                self.source_pub.publish(String(data=source))
                self.info_pub.publish(info)
                self.image_pub.publish(image)
            except (ImportError, OSError, ValueError) as ex:
                self.get_logger().warning('Camera: '+str(ex), throttle_duration_sec=5.)
        level = d.get('course_level', 0)
        self.type_pub.publish(String(data=d.get('course_type','free')))
        self.level_pub.publish(Int32(data=level))
        self.course_pub.publish(Int64MultiArray(data=[
            level, d.get('course_attempt', 0), int(d.get('course_complete', False))]))
        self.finish_pub.publish(Bool(data=d.get('course_complete', False)))
        x, y, yaw = self.encoder.pose
        z = self.encoder.height
        linear, w = self.encoder.velocity
        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_link'
        odom.pose.pose.position.x = x
        odom.pose.pose.position.y = y
        odom.pose.pose.position.z = z
        quaternion(odom.pose.pose.orientation, yaw, pitch, roll)
        odom.twist.twist.linear.x = linear
        odom.twist.twist.angular.z = w
        self.poll_stage = 'odom_pub'
        self.odom_pub.publish(odom)
        tf = TransformStamped()
        tf.header = odom.header
        tf.child_frame_id = 'base_link'
        tf.transform.translation.x = x
        tf.transform.translation.y = y
        tf.transform.translation.z = z
        tf.transform.rotation = odom.pose.pose.orientation
        self.poll_stage = 'tf'
        self.tf.sendTransform(tf)
        joint = JointState()
        joint.header.stamp = stamp
        joint.header.frame_id = 'base_link'
        joint.name = [name + '_wheel_joint' for name in WHEELS]
        joint.position = [float(x) for x in d['wheel_position']]
        joint.velocity = [float(x) for x in d['wheel_velocity']]
        self.poll_stage = 'joint_pub'
        self.joint_pub.publish(joint)
        scan = LaserScan()
        scan.header.stamp = stamp
        scan.header.frame_id = 'laser_link'
        scan.angle_min = -math.pi
        scan.angle_increment = 2 * math.pi / 360
        scan.angle_max = scan.angle_min + 359 * scan.angle_increment
        scan.time_increment = 0.0
        scan.scan_time = 0.1
        scan.range_min = 0.05
        scan.range_max = 16.0
        scan.ranges = [math.inf if r is None else float(r) for r in d['scan']]
        self.poll_stage = 'scan_pub'
        self.scan_pub.publish(scan)
        imu = Imu()
        imu.header.stamp = stamp
        imu.header.frame_id = 'imu_link'
        imu.orientation.x = float(d['orientation'][0])
        imu.orientation.y = float(d['orientation'][1])
        imu.orientation.z = float(d['orientation'][2])
        imu.orientation.w = float(d['orientation'][3])
        imu.angular_velocity.x = float(d['angular_velocity'][0])
        imu.angular_velocity.y = float(d['angular_velocity'][1])
        imu.angular_velocity.z = float(d['angular_velocity'][2])
        imu.linear_acceleration.x = float(d['accel'][0])
        imu.linear_acceleration.y = float(d['accel'][1])
        imu.linear_acceleration.z = float(d['accel'][2])
        self.poll_stage = 'imu_pub'
        self.imu_pub.publish(imu)
        rng = Range()
        rng.header.stamp = stamp
        rng.header.frame_id = 'front_range_link'
        rng.radiation_type = Range.INFRARED
        rng.field_of_view = 0.01
        rng.min_range = 0.05
        rng.max_range = 4.0
        rng.range = math.inf if d['front_range'] is None else float(d['front_range'])
        self.poll_stage = 'range_pub'
        self.range_pub.publish(rng)
        bumper = Bool()
        bumper.data = d['bumper']
        self.poll_stage = 'bumper_pub'
        self.bumper_pub.publish(bumper)
        light = Bool()
        light.data = bool(d.get('headlights', False))
        self.poll_stage = 'lights_pub'
        self.lights_pub.publish(light)
        line = Int32()
        line.data = -1 if d.get('line_darkness') is None else d['line_darkness']
        self.poll_stage = 'line_pub'
        self.line_pub.publish(line)
        ticks = Int64MultiArray()
        ticks.data = list(d['encoder_ticks'])
        self.poll_stage = 'ticks_pub'
        self.ticks_pub.publish(ticks)
        self.poll_stage = 'idle'

    def destroy_node(self):
        self.diagnostics_stop.set()
        self.diagnostics_thread.join(timeout=1.0)
        self.transport.close()
        return super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    node = Bridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        # ros2 launch can forward SIGINT after the process group already received it.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

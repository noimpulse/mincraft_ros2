"""Wire payloads are tightly packed little-endian XYZ and RGB8, with no ROS dependency here."""
from array import array
import base64
import io
import math

WIDTH, HEIGHT = 128, 72
FOCAL = WIDTH / 2.0


def decode(field, value):
    if not isinstance(value, str):
        raise ValueError(field)
    raw = base64.b64decode(value, validate=True)
    if field == 'xyz' and len(raw) <= 9*360*12 and len(raw) % 12 == 0:
        return raw
    if field == 'rgb' and len(raw) == WIDTH*HEIGHT*3:
        return raw
    if field in ('jpeg','png') and 0 < len(raw) <= 8*1024*1024:
        return raw
    raise ValueError('invalid sensor payload: '+field)


def point_cloud(stamp, data):
    from sensor_msgs.msg import PointCloud2, PointField
    msg = PointCloud2()
    msg.header.stamp, msg.header.frame_id = stamp, 'laser_link'
    msg.height, msg.width = 1, len(data)//12
    msg.fields = [PointField(name=n, offset=4*i, datatype=PointField.FLOAT32, count=1)
                  for i, n in enumerate('xyz')]
    msg.is_bigendian, msg.is_dense = False, True
    msg.point_step, msg.row_step, msg.data = 12, len(data), array('B', data)
    return msg

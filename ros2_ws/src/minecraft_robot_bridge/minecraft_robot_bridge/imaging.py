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


def unpack_image(data, vfov, codec='jpeg'):
    from PIL import Image
    with Image.open(io.BytesIO(data), formats=[codec.upper()]) as frame:
        w, h = frame.size
        if not (1 < w <= 1920 and 1 < h <= 1080 and 1 < vfov < 179):
            raise ValueError('invalid game camera dimensions or field of view')
        focal = h/(2*math.tan(math.radians(vfov)/2))
        return frame.convert('RGB').tobytes(), w, h, focal


def calibration(w, h, f):
    cx, cy = (w-1)/2, (h-1)/2
    return ([f, 0., cx, 0., f, cy, 0., 0., 1.],
            [f, 0., cx, 0., 0., f, cy, 0., 0., 0., 1., 0.])


def camera(stamp, data, width=WIDTH, height=HEIGHT, focal=FOCAL):
    from sensor_msgs.msg import CameraInfo, Image
    image, info = Image(), CameraInfo()
    image.header.stamp, image.header.frame_id = stamp, 'camera_optical_frame'
    info.header = image.header
    image.width = info.width = width
    image.height = info.height = height
    image.encoding, image.step, image.data = 'rgb8', width*3, array('B', data)
    info.distortion_model = 'plumb_bob'
    info.d = [0.]*5
    info.k, info.p = calibration(width, height, focal)
    info.r = [1.,0.,0.,0.,1.,0.,0.,0.,1.]
    return image, info

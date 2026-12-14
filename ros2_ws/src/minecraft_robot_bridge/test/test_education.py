import base64
import math
import unittest
from minecraft_robot_bridge.control import EncoderOdometry, tilt, wheel_speeds
from minecraft_robot_bridge.imaging import calibration, decode, preview_points, unpack_image


class EducationTests(unittest.TestCase):
    def test_curvature_and_limits(self):
        self.assertEqual(wheel_speeds(0., 1.), [-.42/.2,.42/.2]*2)
        left,right,_,_=wheel_speeds(10.,2.)
        self.assertAlmostEqual(right,20.)
        self.assertAlmostEqual(left/right,9.16/10.84)
        with self.assertRaises(ValueError):
            wheel_speeds(math.nan,0.)

    def test_ramp_height_from_encoder_and_imu(self):
        pitch=-math.atan(.25)
        roll,p=tilt([0.,math.sin(pitch/2),0.,math.cos(pitch/2)])
        self.assertAlmostEqual(p,pitch)
        self.assertAlmostEqual(roll,0.)
        o=EncoderOdometry()
        o.update([0.]*4,.1)
        o.update([math.sqrt(17)/.2]*4,5.,p)
        self.assertAlmostEqual(o.pose[0],4.)
        self.assertAlmostEqual(o.height,1.)

    def test_wire_limits(self):
        for field,size in [('xyz',13),('xyz',8193*12),('rgb',100),('jpeg',0)]:
            with self.assertRaises(ValueError):
                decode(field,base64.b64encode(bytes(size)).decode())
        self.assertEqual(decode('xyz',''),b'')
        import struct
        full = struct.pack('<fff', 1, -2, 3.5) * 8192
        self.assertEqual(decode('xyz',base64.b64encode(full).decode()), full)
        self.assertEqual(preview_points(full), [(1., -2., 3.5)] * 2048)
        with self.assertRaises(OSError):
            unpack_image(b'not an image',70.)

    def test_projection(self):
        k,p=calibration(1920,1080,800.)
        self.assertEqual(k[2],959.5)
        self.assertEqual(k[5],539.5)
        self.assertEqual(p[6],k[5])

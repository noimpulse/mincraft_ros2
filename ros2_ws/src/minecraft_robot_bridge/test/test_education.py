import base64
import math
import unittest
from minecraft_robot_bridge.control import EncoderOdometry, tilt, wheel_speeds
from minecraft_robot_bridge.imaging import calibration, decode, unpack_image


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

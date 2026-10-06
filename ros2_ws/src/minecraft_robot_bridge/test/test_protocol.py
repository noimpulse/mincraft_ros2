import json
import math
import unittest
from minecraft_robot_bridge.protocol import WheelTargets, command, telemetry

ROBOT='12345678-1234-1234-1234-123456789abc'
def frame():
    return dict(v=1,type='telemetry',robot=ROBOT,time=1.0,tick=20,
                orientation=[0,0,0,1],angular_velocity=[0,0,0],accel=[0,0,9.81],
                encoder_ticks=[0]*4,encoder_cpr=1024,line_darkness=2000,
                wheel_position=[0]*4,wheel_velocity=[0]*4,scan=[None]*360,
                front_range=None,bumper=False)

class ProtocolTests(unittest.TestCase):
    def test_independent_watchdogs(self):
        t=WheelTargets(); t.set_all([1,2,3,4],10); t.set(1,-8,10.3)
        self.assertEqual(t.sample(10.6),[0,-8,0,0])
        self.assertEqual(t.sample(11),[0]*4)
    def test_limits_and_atomic_invalid_command(self):
        t=WheelTargets(); t.set_all([100,-100,1,2],0)
        self.assertEqual(t.sample(.1),[20,-20,1,2])
        for bad in ([1,2,3],[1,2,math.nan,4],[1,2,math.inf,4]):
            with self.assertRaises(ValueError): t.set_all(bad,.1)
        self.assertEqual(t.sample(.2),[20,-20,1,2])
    def test_wire(self):
        packet=command(ROBOT,[1,2,3,4]); self.assertTrue(packet.endswith(b'\n'))
        self.assertEqual(json.loads(packet)['velocity'],[1,2,3,4])
        self.assertEqual(telemetry(json.dumps(frame()))['scan'],[None]*360)
    def test_legacy_no_hit_omits_front_range(self):
        d=frame(); del d['front_range']
        self.assertIsNone(telemetry(json.dumps(d))['front_range'])
    def test_front_range_hit_and_no_hit(self):
        for distance in (None, 0, 1.25, 4.0):
            d=frame(); d['front_range']=distance
            self.assertEqual(telemetry(json.dumps(d))['front_range'],distance)
    def test_reject_bad_frames(self):
        for key,value in [('scan',[1]),('orientation',[0,0,0,math.nan]),('v',2),('robot','bad'),('front_range',5)]:
            d=frame(); d[key]=value
            with self.assertRaises(ValueError): telemetry(json.dumps(d))
    def test_clear(self):
        t=WheelTargets(); t.set_all([1]*4,0); t.clear(); self.assertEqual(t.sample(.1),[0]*4)
    def test_reject_non_object(self):
        for value in [[], 'text', None, 5]:
            with self.assertRaises(ValueError): telemetry(json.dumps(value))
        d=frame(); d['robot']=3
        with self.assertRaises(ValueError): telemetry(json.dumps(d))

if __name__=='__main__': unittest.main()

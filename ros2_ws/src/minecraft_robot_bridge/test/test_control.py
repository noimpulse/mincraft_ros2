import math
import json
import unittest
from unittest.mock import patch,mock_open,MagicMock
from minecraft_robot_bridge.control import EncoderOdometry
from minecraft_robot_bridge.network import candidate_hosts
from minecraft_robot_bridge.protocol import command

class ControlTests(unittest.TestCase):
    def test_encoder_straight(self):
        o=EncoderOdometry();o.update([0]*4,.1);o.update([5]*4,1)
        self.assertAlmostEqual(o.pose[0],1);self.assertAlmostEqual(o.velocity[0],1)
    def test_encoder_turn(self):
        o=EncoderOdometry();o.update([0]*4,.1);o.update([-2.1,2.1,-2.1,2.1],1)
        self.assertAlmostEqual(o.pose[2],1);self.assertAlmostEqual(o.pose[0],0)
    def test_encoder_does_not_know_world_pose(self):
        o=EncoderOdometry();o.update([100]*4,.1)
        self.assertEqual(o.pose,[0.,0.,0.])
        o.update([100]*4,.1);self.assertEqual(o.velocity,[0.,0.])
    def test_command_has_only_motor_speeds_and_lights(self):
        d=json.loads(command('12345678-1234-1234-1234-123456789abc',[1,2,3,4],True))
        self.assertTrue(d['headlights']);self.assertNotIn('drive_mode',d)
        self.assertEqual(d['velocity'],[1,2,3,4])
    def test_explicit_host_and_auto_fallback(self):
        self.assertEqual(candidate_hosts('192.168.1.20'),['192.168.1.20'])
        with patch('builtins.open',side_effect=OSError):self.assertEqual(candidate_hosts('auto'),['127.0.0.1'])
    def test_wsl_gateway_autodetect(self):
        result=MagicMock(stdout='default via 172.30.96.1 dev eth0\n')
        with patch('builtins.open',mock_open(read_data='6.6-microsoft-standard-WSL2')),patch('subprocess.run',return_value=result):
            self.assertEqual(candidate_hosts('auto'),['127.0.0.1','172.30.96.1'])

if __name__=='__main__':unittest.main()

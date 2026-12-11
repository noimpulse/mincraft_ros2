import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from robot_studio import core

class DesktopCoreTests(unittest.TestCase):
    def test_bridge_and_terminal_share_nested_namespace(self):
        cfg = dict(workspace='robot folder', host='192.168.1.15', port=8765, namespace='/lab/one/')
        command = core.bridge_command(cfg)
        self.assertIn('exec ros2 launch minecraft_robot_bridge robot.launch.py', command[2])
        self.assertIn('host:=192.168.1.15 port:=8765 namespace:=lab/one', command[2])
        self.assertIn('ROBOT_NS=/lab/one', core.terminal_env(cfg['workspace'],cfg['namespace']))

    def test_invalid_namespace_is_rejected(self):
        for ns in ('/', 'a//b', '1robot', 'a;b', 'two words'):
            with self.assertRaises(ValueError):
                core.namespace_name(ns)

    def test_all_studio_ros_processes_share_local_udp_discovery(self):
        command=core.ros_command(['ros2','node','list'],Path('/tmp/empty-workspace'))[2]
        self.assertIn('ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST',command)
        self.assertIn('FASTDDS_BUILTIN_TRANSPORTS=UDPv4',command)
        self.assertIn('unset ROS_LOCALHOST_ONLY',command)

    def test_settings_defaults_and_corruption(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'settings.json'
            with patch.object(core,'CONFIG',p):
                self.assertEqual(core.load_settings()['host'],'auto')
                p.write_text('broken')
                self.assertEqual(core.load_settings()['host'],'auto')
    def test_settings_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'config/settings.json'
            with patch.object(core,'CONFIG',p):
                core.save_settings({'host':'192.168.2.20','port':1234})
                self.assertEqual(core.load_settings()['host'],'192.168.2.20')
                self.assertFalse(p.with_suffix('.tmp').exists())
    def test_ros_arguments_are_quoted(self):
        command=core.ros_command(['echo','x; touch /tmp/robot-unwanted'],Path('/tmp/empty-workspace'))
        self.assertEqual(command[:2],['bash','-c'])
        self.assertIn("'x; touch /tmp/robot-unwanted'",command[2])
    def test_workspace_setup_quoted(self):
        with tempfile.TemporaryDirectory(prefix='robot studio ') as folder:
            path=Path(folder);(path/'install').mkdir();(path/'install/setup.bash').touch()
            command=core.ros_command(['ros2','topic','list'],path)
            self.assertIn("'"+str(path/'install/setup.bash')+"'",command[2])

    def test_invalid_setting_types_fall_back_safely(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json'
            path.write_text(json.dumps(dict(host=None,port='broken',workspace=False)))
            with patch.object(core,'CONFIG',path):
                settings=core.load_settings()
                self.assertEqual(settings['host'],'auto')
                self.assertEqual(settings['port'],8765)
                self.assertEqual(settings['workspace'],str(core.WORKSPACE))

if __name__=='__main__':unittest.main()

"""Studio may install the bridge and open RViz. ROS programs run in external shells."""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]


class WorkspaceFlowTests(unittest.TestCase):
    def test_gui_has_no_node_or_program_launcher(self):
        tree=ast.parse((ROOT/'robot_studio/app.py').read_text(encoding='utf8'))
        jobs=[call.args[0].value for call in ast.walk(tree) if isinstance(call,ast.Call)
              and ast.unparse(call.func)=='self.jobs.start']
        self.assertEqual(set(jobs),{'workspace','install','rviz','external','bridge'})
        self.assertFalse(any(isinstance(n,ast.ImportFrom) and (n.module or '').startswith('rclpy')
                             for n in ast.walk(tree)))

    def test_workspace_build_only_installs_bridge(self):
        script=(ROOT/'scripts/setup_workspace.sh').read_text(encoding='utf8')
        self.assertIn('--packages-select minecraft_robot_bridge',script)
        self.assertNotIn('maze_school',script)
        self.assertNotIn('robot_lab',script)

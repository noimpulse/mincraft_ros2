import ast
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'ros2_ws/src/minecraft_robot_bridge'))
from minecraft_robot_bridge.monitor import Snapshot

def load_methods(path, name, methods, scope):
    tree=ast.parse(path.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==name)
    cls.bases=[]
    cls.body=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods]
    exec(compile(ast.Module(body=[cls],type_ignores=[]),str(path),'exec'),scope)
    return scope[name]()


class FreshnessTests(unittest.TestCase):
    def test_external_snapshot_expires_until_game_advances(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict('os.environ', XDG_RUNTIME_DIR=folder):
            writer=Snapshot('/lab/one')
            reader=Snapshot('lab/one')
            self.assertIsNone(reader.read())
            data=dict(robot='abc',tick=1,time=.05,scan=[1]*360)
            with patch('time.monotonic',return_value=10.):
                writer.write(data,'connected')
                self.assertEqual(reader.read()['tick'],1)
                self.assertIsNone(Snapshot('lab/two').read())
            with patch('time.monotonic',return_value=12.):
                writer.write(data,'connected')
                self.assertIsNone(reader.read())
                writer.write(dict(data,tick=2),'connected')
                self.assertEqual(reader.read()['tick'],2)

    def test_dashboard_clears_old_values_when_monitor_marks_stale(self):
        app=load_methods(ROOT/'robot_studio/app.py','App',{'on_state'}, {})
        class Var:
            def set(self,value):self.value=value
        for name in ('banner','darkness_text','metrics','imu_text'):
            setattr(app,name,Var())
        class Table:
            def __init__(self):self.rows={str(i):('wheel',123,2.) for i in range(4)}
            def item(self,key,option=None,**kwargs):
                if 'values' in kwargs:self.rows[key]=kwargs['values']
                return self.rows[key]
        from unittest.mock import Mock
        app.wheel_table=Table();app.lidar_view=Mock()
        app.on_state({'telemetry':dict(telemetry_fresh=False,status='Нет данных',scan=[1]*360)})
        app.lidar_view.set_samples.assert_called_once_with([], [])
        self.assertTrue(all(row[1:]==('—','—') for row in app.wheel_table.rows.values()))
        self.assertIn('Нет свежих',app.darkness_text.value)


if __name__=='__main__':unittest.main()

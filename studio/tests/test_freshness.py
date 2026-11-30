"""Execute monitor and dashboard state handlers without ROS or a Tk display."""
import ast
import contextlib
import io
import json
from pathlib import Path
import queue
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]


def load_methods(path, name, methods, scope):
    tree=ast.parse(path.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==name)
    cls.bases=[]
    cls.body=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods]
    exec(compile(ast.Module(body=[cls],type_ignores=[]),str(path),'exec'),scope)
    return scope[name]()


class FreshnessTests(unittest.TestCase):
    def setUp(self):
        self.now=10.
        self.worker=load_methods(ROOT/'robot_studio/ros_worker.py','Worker',{'telemetry','tick'},
            dict(json=json,time=types.SimpleNamespace(monotonic=lambda:self.now)))
        self.worker.commands=queue.Queue()
        self.worker.state={};self.worker.last_rx=0.;self.worker.progress=None
        self.data=dict(robot='abc',dimension='world',tick=1,time=.05,scan=[1]*360,
            encoder_ticks=[0]*4,wheel_velocity=[0]*4,line_darkness=123,
            mod_version='2.2.0',headlights=False)

    def receive(self):
        self.worker.telemetry(types.SimpleNamespace(data=json.dumps(self.data)))

    def state(self):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):self.worker.tick()
        return json.loads(output.getvalue())['telemetry']

    def test_initial_state_is_not_fresh(self):
        self.assertFalse(self.state()['telemetry_fresh'])

    def test_old_scan_is_removed_and_same_snapshot_is_not_fresh(self):
        self.receive();self.assertTrue(self.state()['telemetry_fresh'])
        self.now+=1.2;self.receive()
        state=self.state()
        self.assertFalse(state['telemetry_fresh'])
        for key in ('scan','encoder_ticks','wheel_velocity','line_darkness'):
            self.assertNotIn(key,state)

    def test_stationary_robot_with_advancing_tick_recovers(self):
        self.receive();self.now+=2.
        self.data['tick']+=1;self.data['time']+=.05
        self.receive();self.assertTrue(self.state()['telemetry_fresh'])
        self.assertEqual(self.state()['scan'],[1]*360)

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
        app.wheel_table=Table();scans=[];app.draw_scan=scans.append
        app.on_state({'telemetry':dict(telemetry_fresh=False,status='Нет данных',scan=[1]*360)})
        self.assertEqual(scans,[[]])
        self.assertTrue(all(row[1:]==('—','—') for row in app.wheel_table.rows.values()))
        self.assertIn('Нет свежих',app.darkness_text.value)


if __name__=='__main__':unittest.main()

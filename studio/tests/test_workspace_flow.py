"""Exercise actual GUI lifecycle methods without creating a Tk window."""
import ast
from pathlib import Path
import tempfile
import types
import unittest

ROOT=Path(__file__).resolve().parents[1]


class Var:
    def __init__(self,value):self.value=value
    def get(self):return self.value
    def set(self,value):self.value=value


class Jobs:
    def __init__(self):self.processes={};self.active=set();self.starts=[];self.stops=[]
    def running(self,name):return name in self.active
    def start(self,name,*args,**kwargs):
        if self.running(name):raise AssertionError('Duplicate process: '+name)
        self.active.add(name);self.starts.append(name);return object()
    def stop(self,name):self.stops.append(name);self.active.discard(name)
    def send(self,*args):pass


class WorkspaceFlowTests(unittest.TestCase):
    def setUp(self):
        tree=ast.parse((ROOT/'robot_studio/app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        methods={'start_bridge','start_worker','stop_all','workspace','workspace_finished'}
        cls.bases=[];cls.body=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in methods]
        scope=dict(Path=Path,ROOT=ROOT,ros_command=lambda *args:args)
        exec(compile(ast.Module(body=[cls],type_ignores=[]),'app_lifecycle','exec'),scope)
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.app=scope['App']();a=self.app
        a.jobs=Jobs();a.banner=Var('');a.ws=Var(str(self.root));a.host=Var('auto');a.port=Var(8765)
        a.launch_after_build=False;a.persist=lambda:True;a.logs=[];a.write_log=a.logs.append
        a.scheduled=[];a.after=lambda ms,fn:a.scheduled.append(fn)

    def tearDown(self):self.tmp.cleanup()

    def test_repeated_launch_during_build_does_not_restart_processes(self):
        a=self.app
        a.start_bridge();stops=list(a.jobs.stops)
        for _ in range(8):a.start_bridge()
        self.assertEqual(a.jobs.starts,['workspace'])
        self.assertEqual(a.jobs.stops,stops)
        self.assertTrue(a.launch_after_build)
        self.assertEqual(len(a.logs),1)

    def test_manual_rebuild_is_ignored_while_build_running(self):
        a=self.app;a.workspace();stops=list(a.jobs.stops)
        a.workspace();a.workspace()
        self.assertEqual(a.jobs.starts,['workspace']);self.assertEqual(a.jobs.stops,stops)

    def test_panel_waits_for_build_and_bridge(self):
        a=self.app;a.start_worker();self.assertEqual(a.jobs.starts,[])
        a.jobs.active.add('workspace');a.jobs.active.add('bridge');a.start_worker()
        self.assertEqual(a.jobs.starts,[])

    def test_success_launches_bridge_then_panel_once(self):
        a=self.app;a.start_bridge()
        a.jobs.active.discard('workspace')
        (self.root/'.studio-version').write_text('2.1.0\n')
        a.workspace_finished(0)
        self.assertEqual(a.jobs.starts,['workspace','bridge'])
        self.assertEqual(len(a.scheduled),1)
        a.scheduled.pop()();a.start_worker()
        self.assertEqual(a.jobs.starts,['workspace','bridge','worker'])

    def test_failure_never_autoretries_or_launches_worker(self):
        a=self.app;a.start_bridge();a.jobs.active.discard('workspace')
        a.workspace_finished(2);a.start_worker()
        self.assertEqual(a.jobs.starts,['workspace']);self.assertFalse(a.launch_after_build)
        self.assertEqual(a.scheduled,[])

    def test_delayed_panel_callback_cannot_start_during_rebuild(self):
        a=self.app;(self.root/'.studio-version').write_text('2.1.0\n');a.start_bridge()
        callback=a.scheduled.pop();a.workspace();callback()
        self.assertEqual(a.jobs.starts,['bridge','workspace'])

    def test_stop_cancels_pending_autostart(self):
        a=self.app;a.start_bridge();a.stop_all();a.workspace_finished(0)
        self.assertEqual(a.jobs.starts,['workspace']);self.assertFalse(a.launch_after_build)

    def test_stale_completion_does_not_interfere_with_current_build(self):
        a=self.app;a.start_bridge();a.workspace_finished(0)
        self.assertTrue(a.launch_after_build);self.assertEqual(a.jobs.starts,['workspace'])

    def test_launch_waits_for_system_install(self):
        a=self.app;a.jobs.active.add('install');a.start_bridge()
        self.assertEqual(a.jobs.starts,[]);self.assertEqual(a.jobs.stops,[])

    def test_workspace_waits_for_system_install(self):
        a=self.app;a.jobs.active.add('install');a.workspace()
        self.assertEqual(a.jobs.starts,[]);self.assertEqual(a.jobs.stops,[])

if __name__=='__main__':unittest.main()

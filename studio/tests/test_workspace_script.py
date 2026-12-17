"""Execute the complete Bash build script with local ROS/rosdep/colcon substitutes."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
BASH='C:/Program Files/Git/bin/bash.exe' if os.name=='nt' else shutil.which('bash')

STUB='''import json,os,pathlib,sys,xml.etree.ElementTree as ET
trace=pathlib.Path(os.environ['STUDIO_TRACE_PATH'])
events=[json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
args=sys.argv[1:]
with trace.open('a') as stream:stream.write(json.dumps(args)+'\\n')
if args[0]=='rosdep':
    assert args[args.index('--rosdistro')+1]=='jazzy',args
    if args[1]=='check':
        package=pathlib.Path(args[args.index('--from-paths')+1])/'package.xml'
        manifest=ET.parse(package).getroot()
        assert manifest.find('export/build_type').text=='ament_python'
        if any(el.text=='ament_python' for el in manifest.findall('buildtool_depend')):
            raise SystemExit('Cannot locate rosdep definition for [ament_python]')
        if os.environ.get('STUDIO_FAIL_DEPS'):raise SystemExit(2)
        if os.environ.get('STUDIO_UPDATE_REQUIRED') and not any(e[:2]==['rosdep','update'] for e in events):raise SystemExit(2)
elif args[0]=='colcon':
    if os.environ.get('STUDIO_FAIL_BUILD'):raise SystemExit(7)
    pathlib.Path('install').mkdir(exist_ok=True)
    pathlib.Path('install/setup.bash').write_text('# installed\\n')
'''


@unittest.skipUnless(BASH and Path(BASH).is_file(),'Bash is required')
class WorkspaceScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='studio workspace ')
        self.root=Path(self.tmp.name);self.app=self.root/'app';self.app.mkdir()
        self.ws=self.root/'workspace';self.trace=self.root/'trace.jsonl'
        source=ROOT.parent/'ros2_ws/src/minecraft_robot_bridge/package.xml'
        if not source.exists():source=ROOT/'payload/ros2_ws/src/minecraft_robot_bridge/package.xml'
        package=self.app/'payload/ros2_ws/src/minecraft_robot_bridge'
        package.mkdir(parents=True);shutil.copy2(source,package/'package.xml')
        lab=package.parent/'robot_lab'
        lab.mkdir()
        (lab/'student.py').write_text('original')
        setup=self.root/'ros_setup.bash'
        setup.write_text('export ROS_DISTRO=jazzy\nexport STUDIO_SETUP="${AMENT_TRACE_SETUP_FILES}"\n',encoding='utf-8')
        script=(ROOT/'scripts/setup_workspace.sh').read_text(encoding='utf-8')
        script=script.replace('/opt/ros/jazzy/setup.bash',shlex.quote(setup.as_posix()))
        self.script=self.app/'scripts/setup_workspace.sh';self.script.parent.mkdir();self.script.write_text(script,encoding='utf-8',newline='\n')
        stub=self.root/'stub.py';stub.write_text(STUB,encoding='utf-8')
        envscript=self.root/'environment.sh'
        python=shlex.quote(Path(sys.executable).as_posix());stubpath=shlex.quote(stub.as_posix())
        envscript.write_text(f'python3() {{ {python} "$@"; }}\nrosdep() {{ {python} {stubpath} rosdep "$@"; }}\ncolcon() {{ {python} {stubpath} colcon "$@"; }}\n',encoding='utf-8',newline='\n')
        self.env=dict(os.environ,BASH_ENV=envscript.as_posix(),STUDIO_TRACE_PATH=str(self.trace))
        self.env.pop('AMENT_TRACE_SETUP_FILES',None)

    def tearDown(self):self.tmp.cleanup()

    def run_script(self,**env):
        return subprocess.run([BASH,str(self.script),str(self.ws)],env=dict(self.env,**env),capture_output=True,text=True)

    def events(self):return [json.loads(line) for line in self.trace.read_text().splitlines()]

    def test_build_success_updates_manifest_and_stamp(self):
        result=self.run_script()
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('Workspace ready.',result.stdout)
        self.assertEqual((self.ws/'.studio-version').read_text().strip(),'2.4.0')
        events=self.events()
        self.assertEqual([event[:2] for event in events],[['rosdep','check'],['colcon','build']])

    def test_repair_preserves_student_package(self):
        self.assertEqual(self.run_script().returncode,0)
        self.assertFalse((self.ws/'src/robot_lab').exists())
        self.assertTrue((self.ws/'robot_env.bash').is_file())
        mine=self.ws/'src/robot_lab/student.py'
        mine.parent.mkdir()
        mine.write_text('my work')
        self.assertEqual(self.run_script().returncode,0)
        self.assertEqual(mine.read_text(),'my work')

    def test_cache_update_then_build(self):
        result=self.run_script(STUDIO_UPDATE_REQUIRED='1')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual([e[:2] for e in self.events()],[['rosdep','check'],['rosdep','update'],['rosdep','check'],['colcon','build']])

    def test_missing_dependency_stops_before_colcon_and_no_stamp(self):
        result=self.run_script(STUDIO_FAIL_DEPS='1')
        self.assertEqual(result.returncode,2,result.stdout+result.stderr)
        self.assertFalse((self.ws/'.studio-version').exists())
        self.assertFalse(any(e[0]=='colcon' for e in self.events()))

    def test_failed_colcon_never_marks_workspace_ready(self):
        result=self.run_script(STUDIO_FAIL_BUILD='1')
        self.assertEqual(result.returncode,7,result.stdout+result.stderr)
        self.assertFalse((self.ws/'.studio-version').exists())
        self.assertNotIn('Workspace ready.',result.stdout)

if __name__=='__main__':unittest.main()

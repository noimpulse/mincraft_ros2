"""Regression for AMENT_TRACE_SETUP_FILES under bash nounset."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from robot_studio.core import ros_command

BASH=str(Path('C:/Program Files/Git/bin/bash.exe')) if os.name=='nt' else shutil.which('bash')


@unittest.skipUnless(BASH and Path(BASH).is_file(),'Bash is required')
class RosShellTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='ros shell ')
        self.fixture=Path(self.tmp.name)/'setup.bash'
        self.fixture.write_text('export STUDIO_SETUP_OK="${AMENT_TRACE_SETUP_FILES}${ANOTHER_OPTIONAL_AMENT_VAR}"\n',encoding='utf-8')
        self.env={k:v for k,v in os.environ.items() if k not in ('AMENT_TRACE_SETUP_FILES','ANOTHER_OPTIONAL_AMENT_VAR')}

    def tearDown(self):self.tmp.cleanup()

    def run_bash(self,script):
        script=script.replace('/opt/ros/jazzy/setup.bash',shlex.quote(self.fixture.as_posix()))
        return subprocess.run([BASH,'-uc',script],env=self.env,capture_output=True,text=True)

    def test_fixture_reproduces_original_failure(self):
        result=self.run_bash('source /opt/ros/jazzy/setup.bash')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('AMENT_TRACE_SETUP_FILES',result.stderr)

    def test_workspace_sources_ros_and_restores_nounset(self):
        source=(ROOT/'scripts/setup_workspace.sh').read_text(encoding='utf-8')
        snippet=source[source.index('set +u\n'):source.index('cd -- "$WS"')]
        result=self.run_bash(snippet+'\n[[ $- == *u* ]] && [[ ${STUDIO_SETUP_OK+x} == x ]]')
        self.assertEqual(result.returncode,0,result.stderr)

    def test_launch_command_handles_inherited_nounset(self):
        command=ros_command(['bash','-c','[[ ${STUDIO_SETUP_OK+x} == x ]]'],Path(self.tmp.name)/'empty')
        result=self.run_bash(command[2])
        self.assertEqual(result.returncode,0,result.stderr)

    def test_failed_setup_does_not_execute_command(self):
        self.fixture.write_text('return 17\n',encoding='utf-8')
        command=ros_command(['bash','-c','echo SHOULD_NOT_RUN'],Path(self.tmp.name)/'empty')
        result=self.run_bash(command[2])
        self.assertEqual(result.returncode,17,result.stderr)
        self.assertNotIn('SHOULD_NOT_RUN',result.stdout)

if __name__=='__main__':unittest.main()

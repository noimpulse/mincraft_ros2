"""Exercise terminal activation in a temporary Ubuntu layout without touching the host."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
BASH = 'C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else shutil.which('bash')


@unittest.skipUnless(BASH and Path(BASH).exists(), 'Bash is required')
class SystemInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {**os.environ, 'BASH_ENV': '', 'ROS_DISTRO': ''}
        # Use the shell's native form of the temporary path, including on Git Bash.
        root = self.bash('pwd -P').stdout.strip()
        self.profile = f'{root}/etc/profile.d/minecraft-robot-ros-jazzy.sh'
        self.bashrc = f'{root}/etc/bash.bashrc'
        ros = f'{root}/opt/ros/jazzy'
        for folder in ('etc/profile.d', 'opt/ros/jazzy/bin'):
            (self.root/folder).mkdir(parents=True)
        def rebase(source):
            return source.replace('/opt/ros/jazzy', ros).replace('/etc/', root+'/etc/')
        self.write('etc/os-release', 'ID=ubuntu\nVERSION_ID=24.04\n')
        self.write('etc/bash.bashrc', '# Keep administrator settings\n')
        self.write('ros-jazzy-profile.sh', rebase((SCRIPTS/'ros-jazzy-profile.sh').read_text(encoding='utf-8')))
        source = (SCRIPTS/'install_ros.sh').read_text(encoding='utf-8')
        source = rebase(source).replace('if [[ $EUID != 0 ]]', 'if false')
        # Fail before any apt work if the existing-install branch regresses.
        source = source.replace("python3 - <<'PY'", "exit 97\npython3 - <<'PY'", 1)
        if os.name == 'nt':
            source = source.replace('flock -x 9', ':')  # util-linux is Linux-only
        self.write('install.sh', source)
        self.write('opt/ros/jazzy/setup.bash',
                   f'echo "$AMENT_TRACE_SETUP_FILES" >/dev/null\nexport PATH="{ros}/bin:$PATH" ROS_DISTRO=jazzy\n')
        self.write('opt/ros/jazzy/bin/ros2', '#!/bin/sh\n[ "$1" = --help ]\n', True)
        self.write('opt/ros/jazzy/bin/python3', '#!/bin/sh\n[ "$2" = "import rclpy" ]\n', True)

    def write(self, name, content, executable=False):
        path = self.root/name
        path.write_text(content, encoding='utf-8', newline='\n')
        if executable:
            path.chmod(0o755)

    def bash(self, script):
        return subprocess.run([BASH, '--noprofile', '--norc', '-ec', script], cwd=self.root,
                              env=self.env, check=True, capture_output=True, text=True)

    def test_existing_ros_in_both_shell_startup_paths(self):
        self.bash('bash ./install.sh system && bash ./install.sh system')
        rc = (self.root/'etc/bash.bashrc').read_text()
        self.assertIn('# Keep administrator settings', rc)
        self.assertEqual(rc.count('. '+self.profile+'\n'), 1)
        for path in (self.bashrc, self.profile):
            self.bash(f'set -u; source "{path}"; [[ $- == *u* && "$ROS_DISTRO" == jazzy ]]; ros2 --help')
        self.bash(f'export ROS_DISTRO=humble; before=$PATH; source "{self.bashrc}"; '
                  '[[ "$ROS_DISTRO" == humble && "$PATH" == "$before" ]]')

    def test_missing_python_binding_reports_failure(self):
        self.write('opt/ros/jazzy/bin/python3', '#!/bin/sh\nexit 8\n', True)
        with self.assertRaises(subprocess.CalledProcessError) as failed:
            self.bash('bash ./install.sh system')
        self.assertEqual(failed.exception.returncode, 8)

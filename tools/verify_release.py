#!/usr/bin/env python3
"""Check release integrity and contract without installing or executing the application."""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
import xml.etree.ElementTree as ET


VERSION = (Path(__file__).resolve().parents[1] / 'VERSION').read_text(encoding='utf-8').strip()


def verify(path):
    raw = path.read_bytes()
    marker = b'\n__ROBOT_STUDIO_PAYLOAD__\n'
    header, body = raw.split(marker, 1)
    assert hashlib.sha256(body).hexdigest().encode() in header, 'Payload SHA256 mismatch'
    with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as archive:
        files = {}
        for member in archive.getmembers():
            name = PurePosixPath(member.name)
            assert not name.is_absolute() and '..' not in name.parts, 'Unsafe payload path'
            assert member.isfile(), 'Unexpected archive member type'
            assert not set(name.parts) & {'tools', 'tests', 'test', '.gradle', '__pycache__'}, 'Developer debris in runtime'
            files[str(name)] = archive.extractfile(member).read()
    metadata = json.loads(files['release.json'])
    assert metadata['version'] == VERSION
    assert metadata['motor_interface'] == 'encoder_velocity' and metadata['darkness_adc'] == [0, 4095]
    assert not any(name.startswith('examples/') for name in files)
    assert not any('/maze_school/' in name or '/robot_lab/' in name for name in files)
    assert 'robot_studio/ros_worker.py' not in files
    assert files['docs/help.md'].decode().count('\n## ') >= 14
    app = ast.parse(files['robot_studio/app.py'].decode())
    cls = next(node for node in app.body if isinstance(node, ast.ClassDef) and node.name == 'App')
    methods = {node.name for node in cls.body if isinstance(node, ast.FunctionDef)}
    assert {'start_bridge', 'stop_bridge', 'rviz'} <= methods
    assert not methods & {'build_studio', 'build_mod', 'save_log', 'key_down', 'pad_down',
                          'run_code', 'run_lab', 'build_examples', 'start_worker', 'build_editor', 'external_editor', 'save_file'}
    client = ast.parse(files['payload/ros2_ws/src/minecraft_robot_bridge/minecraft_robot_bridge/client.py'].decode())
    robot = next(node for node in client.body if isinstance(node, ast.ClassDef) and node.name == 'Robot')
    assert not {node.name for node in robot.body if isinstance(node, ast.FunctionDef)} & {'move', 'turn', 'drive', 'power', 'run'}
    package = ET.fromstring(files['payload/ros2_ws/src/minecraft_robot_bridge/package.xml'])
    assert package.find('version').text == metadata['version']
    assert not any(node.text == 'ament_python' for node in package.findall('buildtool_depend'))
    urdf = ET.fromstring(files['payload/ros2_ws/src/minecraft_robot_bridge/urdf/robot.urdf'])
    assert len([link for link in urdf.findall('link') if link.attrib['name'].startswith('line_')]) == 1
    mount = urdf.find("joint[@name='line_sensor_joint']/origin")
    assert tuple(map(float, mount.get('xyz').split())) == (.70, 0., .13)
    assert urdf.find("link[@name='line_sensor_link']/visual[@name='lens']") is not None
    assert 'robot_studio/lidar_view.py' in files
    assert {'camera_optical_frame','laser_link'} <= {link.attrib['name'] for link in urdf.findall('link')}
    with zipfile.ZipFile(io.BytesIO(files['payload/rosrobot-studio.jar'])) as jar:
        assert jar.read('rosrobot.accesswidener').startswith(b'accessWidener v2 intermediary')
        for cls in ('GameCamera','CameraLink','Perception','Course','LineTrack','RampBlock','RampModel'):
            assert jar.read('dev/rosrobot/'+cls+'.class')
        assert len(json.loads(jar.read('assets/rosrobot/blockstates/ramp.json'))['variants']) == 16
        assert json.loads(jar.read('fabric.mod.json'))['version'] == metadata['version']
        robot_class = jar.read('dev/rosrobot/RobotEntity.class')
        assert int.from_bytes(robot_class[6:8], 'big') == 71
        assert b'net/minecraft/class_1297' in robot_class and b'force_dynamics' in robot_class
        assert not any(value in robot_class for value in (b'line_blocks', b'line_detected', b'getTranslationKey'))
        assert jar.read('dev/rosrobot/Terrain.class') and jar.read('dev/rosrobot/Surface.class')
    for name, data in files.items():
        if name.endswith('.py'):
            ast.parse(data.decode('utf-8'), filename=name)
    bash = 'C:/Program Files/Git/bin/bash.exe' if os.name == 'nt' else shutil.which('bash')
    if bash and Path(bash).is_file():
        with tempfile.TemporaryDirectory(prefix='studio-verify-') as temporary:
            script = Path(temporary) / 'check.sh'
            for name, data in [('installer', header+b'\n')]+[(n, d) for n, d in files.items() if n.endswith('.sh')]:
                script.write_bytes(data)
                subprocess.run([bash, '-n', str(script)], check=True, capture_output=True)
    print('PASS: SHA256, safe minimal payload, Python/Bash syntax, aligned versions, one ADC sensor, encoder-only API, force model and removed UI actions')
    print('Installer SHA256:', hashlib.sha256(raw).hexdigest())


def verify_distribution(folder):
    version = VERSION
    base = f'MinecraftRobotStudio-{version}'
    mod = f'rosrobot-{version}.jar'
    examples = f'MinecraftRobotExamples-{version}.zip'
    sources = 'extras/'+base+'-source.zip'
    bridge = f'extras/MinecraftRobotBridge-{version}.zip'
    expected = {base+'.run', mod, examples, sources, bridge, 'START.md'}
    manifest = (folder/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    assert {line.split('  ', 1)[1] for line in manifest} == expected
    assert {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()} == expected | {'SHA256SUMS.txt'}
    for line in manifest:
        digest, name = line.split('  ', 1)
        assert hashlib.sha256((folder/name).read_bytes()).hexdigest() == digest, name
    installer = folder/(base+'.run')
    verify(installer)
    body = installer.read_bytes().split(b'\n__ROBOT_STUDIO_PAYLOAD__\n',1)[1]
    with tarfile.open(fileobj=io.BytesIO(body), mode='r:gz') as archive:
        assert archive.extractfile('payload/rosrobot-studio.jar').read() == (folder/mod).read_bytes()
    with zipfile.ZipFile(folder/sources) as archive:
        assert archive.testzip() is None
        assert archive.read('MinecraftRobotStudio/mod/prebuilt/'+mod) == (folder/mod).read_bytes()
    with zipfile.ZipFile(folder/bridge) as archive:
        assert archive.testzip() is None
        assert 'robot_bridge/src/minecraft_robot_bridge/package.xml' in archive.namelist()
    with zipfile.ZipFile(folder/examples) as archive:
        assert archive.testzip() is None
        launches = {name for name in archive.namelist() if name.endswith('.launch.py')}
        folders = ('follow_line', 'maze', 'camera_lidar', 'observe', 'encoders')
        assert launches == {f'robot_examples/{lesson}/start.launch.py' for lesson in folders}
        for name in archive.namelist():
            assert not name.endswith(('.sh','.bash','.pyc'))
            if name.endswith('.py'):
                ast.parse(archive.read(name).decode('utf-8'), filename=name)
    print('PASS: distribution contents, checksums, mod copies, standalone bridge and five examples')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, help='Installer file or final release directory')
    path = parser.parse_args().path
    if path.is_dir():
        verify_distribution(path)
    else:
        verify(path)

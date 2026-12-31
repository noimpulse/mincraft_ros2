#!/usr/bin/env python3
"""Developer-only release packaging. Python 3.10+, standard library, no GUI dependency."""
import argparse
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
EXCLUDED = {'.git', '.gradle', '__pycache__', 'build', 'dist', 'install', 'log', '.pytest_cache'}


def source_files(folder, tests=True):
    for path in sorted(folder.rglob('*')):
        relative = path.relative_to(folder)
        if not path.is_file() or any(part in EXCLUDED for part in relative.parts):
            continue
        if not tests and any(part in {'tests', 'test'} for part in relative.parts):
            continue
        if path.suffix in {'.pyc', '.class', '.run', '.zip'}:
            continue
        yield path


def copy_clean(source, destination, tests=False):
    for path in source_files(source, tests=tests):
        target = destination / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)


def validate_packages():
    for name in ('minecraft_robot_bridge', 'robot_lab', 'maze_school'):
        folder = ROOT / 'ros2_ws/src' / name
        manifest = ET.parse(folder / 'package.xml')
        # Inspect the setup() literals without running any packaging code.
        source = (folder / 'setup.py').read_text(encoding='utf-8')
        calls = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == 'setup']
        if len(calls) != 1:
            raise ValueError(f'{name}/setup.py must have one setup() call')
        fields = {kw.arg: kw.value.value for kw in calls[0].keywords if isinstance(kw.value, ast.Constant)}
        for key, expected in [('name', name), ('version', VERSION)]:
            if manifest.findtext(key) != expected or fields.get(key) != expected:
                raise ValueError(f'{name}: expected {key}={expected} in package.xml and setup.py')
        email = manifest.find('maintainer').get('email', '')
        if not email or email.endswith('@example.com') or fields.get('maintainer_email') != email:
            raise ValueError(f'{name}: check maintainer email in package.xml and setup.py')


def validate_jar(path):
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('fabric.mod.json'))
        if manifest['id'] != 'rosrobot' or manifest['version'] != VERSION:
            raise ValueError('The bundled production mod must match release '+VERSION)
        source = json.loads((ROOT / 'mod/src/main/resources/fabric.mod.json').read_text(encoding='utf-8'))
        for key in ('id', 'version', 'contact', 'license'):
            if manifest.get(key) != source.get(key):
                raise ValueError(f'JAR and fabric.mod.json disagree on {key}')
        robot = archive.read('dev/rosrobot/RobotEntity.class')
        if b'net/minecraft/class_1297' not in robot or b'force_dynamics' not in robot:
            raise ValueError('Expected an intermediary production JAR with force dynamics')


def prepare(stage, jar):
    for name in ('robot_studio', 'scripts'):
        copy_clean(ROOT / 'studio' / name, stage / name)
    for name in ('run.sh', 'icon.svg'):
        shutil.copy2(ROOT / 'studio' / name, stage / name)
    (stage/'docs').mkdir()
    shutil.copy2(ROOT/'docs/help.md', stage/'docs/help.md')
    copy_clean(ROOT / 'ros2_ws/src/minecraft_robot_bridge', stage / 'payload/ros2_ws/src/minecraft_robot_bridge')
    shutil.copy2(jar, stage / 'payload/rosrobot-studio.jar')
    shutil.copy2(ROOT / 'ros2_ws/src/minecraft_robot_bridge/rviz/minecraft_robot.rviz', stage / 'payload/robot.rviz')
    metadata = dict(version=VERSION, minecraft='1.20.1', fabric_loader='0.20.0', java=27,
                    ros='jazzy', ubuntu='24.04', motor_interface='encoder_velocity', darkness_adc=[0, 4095])
    (stage / 'release.json').write_text(json.dumps(metadata, indent=2)+'\n', encoding='utf-8')
    for path in source_files(stage):
        if path.suffix in {'.py', '.sh', '.md', '.json', '.xml', '.urdf', '.rviz', '.cfg'}:
            content = path.read_text(encoding='utf-8')
            path.write_text(content, encoding='utf-8', newline='\n')
            if path.suffix == '.py':
                ast.parse(content, filename=str(path))


def payload_bytes(stage):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w', format=tarfile.PAX_FORMAT) as archive:
        for path in source_files(stage):
            info = archive.gettarinfo(str(path), arcname=path.relative_to(stage).as_posix())
            info.uid = info.gid = 0
            info.uname = info.gname = ''
            info.mtime = 0
            info.mode = 0o755 if path.suffix == '.sh' else 0o644
            with path.open('rb') as reader:
                archive.addfile(info, reader)
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode='wb', filename='', mtime=0) as compressor:
        compressor.write(stream.getvalue())
    return compressed.getvalue()


def source_zip(output, production_jar):
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in source_files(ROOT):
            info = zipfile.ZipInfo('MinecraftRobotStudio/'+path.relative_to(ROOT).as_posix(), (2026, 10, 20, 0, 0, 0))
            info.create_system = 3
            mode = 0o100755 if path.suffix == '.sh' or path.name == 'gradlew' else 0o100644
            info.external_attr = mode << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            if path.parent == ROOT/'mod/prebuilt' and path.name == f'rosrobot-{VERSION}.jar':
                data = production_jar.read_bytes()
            else:
                data = path.read_bytes()
            if path.suffix == '.sh' or path.name == 'gradlew':
                data = data.replace(b'\r\n', b'\n')
            archive.writestr(info, data)


def example_zip(output):
    """Package each lesson with a path-based Jazzy launch file and its own sources."""
    examples = [
        ('follow_line', 'maze_school', 'line', ['edge'], {'threshold': 2200, 'speed': 3.0}),
        ('maze', 'maze_school', 'navigator', ['steering', 'level_1', 'level_2', 'level_3'], {'level': 0}),
        ('camera_lidar', 'maze_school', 'sensors', ['perception'], {}),
        ('observe', 'robot_lab', 'observe', [], {}),
        ('encoders', 'robot_lab', 'encoder_trial', [], {'ticks': 512, 'speed': 2.0}),
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('robot_examples/README.md', (ROOT/'docs/examples.md').read_text(encoding='utf-8'))
        for folder, package, node, helpers, defaults in examples:
            dest = f'robot_examples/{folder}'
            source = ROOT/'ros2_ws/src'/package/package
            for module in ['__init__', node, *helpers]:
                code = (source / f'{module}.py').read_text(encoding='utf-8')
                if module == node:
                    code += '\n\nif __name__ == "__main__":\n    main()\n'
                archive.writestr(f'{dest}/{package}/{module}.py', code)
            arguments = "\n".join(
                f"        DeclareLaunchArgument({key!r}, default_value={str(value)!r}),"
                for key, value in defaults.items()
            )
            parameters = "\n".join(
                f"                {key!r}: ParameterValue(LaunchConfiguration({key!r}), value_type={type(value).__name__}),"
                for key, value in defaults.items()
            )
            launch = (ROOT/'tools/example.launch.py.in').read_text(encoding='utf-8')
            launch = launch.replace('@MODULE@', f'{package}.{node}')
            launch = launch.replace('@ARGUMENTS@\n', arguments + '\n' if defaults else '')
            launch = launch.replace('@PARAMETERS@\n',
                                    '            parameters=[{\n' + parameters + '\n            }],\n' if defaults else '')
            if not defaults:
                launch = launch.replace('from launch_ros.parameter_descriptions import ParameterValue\n', '')
            archive.writestr(f'{dest}/start.launch.py', launch)


def standalone_zip(output, folder, packages):
    """Build a normal colcon workspace that runs independently of the desktop app."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, source in [('build.sh','tools/standalone-build.sh'),
                             ('env.bash','tools/standalone-env.bash'),
                             ('README.md','docs/lab.md'), ('API.md','docs/help.md')]:
            archive.writestr(folder+'/'+name, (ROOT/source).read_text(encoding='utf-8'))
        for package in packages:
            base = ROOT/'ros2_ws/src'/package
            for path in source_files(base, tests=False):
                name = folder+'/src/'+package+'/'+path.relative_to(base).as_posix()
                archive.writestr(name, path.read_bytes().replace(b'\r\n', b'\n'))


def build(output, jar=None, rebuild_mod=False, source_output=None, release_layout=False):
    validate_packages()
    with tempfile.TemporaryDirectory(prefix='robot-studio-release-') as temporary:
        work = Path(temporary)
        if rebuild_mod:
            mod = work / 'mod'
            copy_clean(ROOT / 'mod', mod, tests=True)
            wrapper = mod / ('gradlew.bat' if os.name == 'nt' else 'gradlew')
            command = [str(wrapper), 'build', '--no-daemon']
            if os.name != 'nt':
                command.insert(0, 'bash')
            subprocess.run(command, cwd=mod, check=True)
            jar = mod / 'build/libs' / ('rosrobot-'+VERSION+'.jar')
        jar = jar or ROOT / 'mod/prebuilt' / ('rosrobot-'+VERSION+'.jar')
        validate_jar(jar)
        if release_layout:
            output.parent.mkdir(parents=True, exist_ok=True)
            mod_output = output.parent / ('rosrobot-'+VERSION+'.jar')
            shutil.copy2(jar, mod_output)
        stage = work / 'app'
        stage.mkdir()
        prepare(stage, jar)
        body = payload_bytes(stage)
        header = (ROOT / 'tools/installer-header.sh').read_text(encoding='utf-8')
        header = header.replace('DIGEST', hashlib.sha256(body).hexdigest())
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(header.encode('utf-8')+body)
        output.chmod(0o755)
        if source_output:
            source_zip(source_output, jar)
    artifacts = [output]
    if source_output:
        artifacts.append(source_output)
    examples = output.parent / ('MinecraftRobotExamples-'+VERSION+'.zip')
    extras = output.parent / 'extras' if release_layout else output.parent
    bridge = extras / ('MinecraftRobotBridge-'+VERSION+'.zip')
    example_zip(examples)
    standalone_zip(bridge, 'robot_bridge', ['minecraft_robot_bridge'])
    artifacts.extend([examples,bridge])
    if release_layout:
        guide = output.parent/'START.md'
        shutil.copyfile(ROOT/'docs/start.md', guide)
        artifacts.extend([mod_output, guide])
    lines = []
    for artifact in artifacts:
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        relative = artifact.relative_to(output.parent).as_posix() if artifact.is_relative_to(output.parent) else artifact.name
        lines.append(digest+'  '+relative)
        print(artifact)
    (output.parent / 'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    distribution = parser.add_mutually_exclusive_group()
    distribution.add_argument('--output', type=Path)
    distribution.add_argument('--release-dir', type=Path, help='Create a complete distribution including sources and a standalone bridge in extras/')
    parser.add_argument('--source-zip', type=Path)
    choices = parser.add_mutually_exclusive_group()
    choices.add_argument('--mod-jar', type=Path)
    choices.add_argument('--build-mod', action='store_true')
    args = parser.parse_args()
    if args.release_dir:
        if args.source_zip:
            parser.error('--release-dir already includes a source archive')
        folder = args.release_dir.resolve()
        folder.parent.mkdir(parents=True, exist_ok=True)
        if folder.exists():
            parser.error('Choose a new release directory: '+str(folder))
        with tempfile.TemporaryDirectory(dir=folder.parent) as temp:
            stage = Path(temp)/'release'
            source = stage/'extras'/('MinecraftRobotStudio-'+VERSION+'-source.zip')
            build(stage/('MinecraftRobotStudio-'+VERSION+'.run'), args.mod_jar, args.build_mod, source, release_layout=True)
            stage.rename(folder)
        print(folder)
    else:
        output = args.output or ROOT/'dist'/('MinecraftRobotStudio-'+VERSION+'.run')
        build(output.resolve(), args.mod_jar, args.build_mod, args.source_zip)

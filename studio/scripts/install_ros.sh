#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID != 0 ]]; then echo 'Run through the application installation button (administrator authentication required).'; exit 1; fi
. /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 24.04 ]]; then echo 'Supported system: Ubuntu 24.04 (including WSL2).'; exit 2; fi
export DEBIAN_FRONTEND=noninteractive
if [[ ${1:-} == repair ]]; then dpkg --configure -a; apt-get -f install -y; fi
python3 - <<'PY'
from pathlib import Path
import re,shutil
p=Path('/etc/apt/sources.list.d/ubuntu.sources')
if p.exists():
    original=p.read_text()
    def suites(match):
        words=match.group(1).split()
        if 'noble' in words:
            for item in ('noble-updates','noble-backports'):
                if item not in words:words.append(item)
        return 'Suites: '+' '.join(words)
    updated=re.sub(r'^Suites:\s*(.*)$',suites,original,flags=re.MULTILINE)
    if updated!=original:
        backup=p.with_suffix('.sources.studio-backup')
        if not backup.exists():shutil.copy2(p,backup)
        p.write_text(updated)
PY
apt-get -o Acquire::Retries=3 update
apt-get install -y python3 python3-tk python3-venv python3-pip ca-certificates locales curl software-properties-common
add-apt-repository -y universe
locale-gen en_US.UTF-8
python3 - <<'PY'
import json,urllib.request,tempfile,subprocess
request=urllib.request.Request('https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest',headers={'User-Agent':'Minecraft-Robot-Studio'})
with urllib.request.urlopen(request,timeout=30) as r: release=json.load(r)
asset=next(a for a in release['assets'] if a['name'].startswith('ros2-apt-source_') and a['name'].endswith('.noble_all.deb'))
with tempfile.TemporaryDirectory(prefix='robot-ros-') as folder:
    path=folder+'/ros2-apt-source.deb'
    urllib.request.urlretrieve(asset['browser_download_url'],path)
    subprocess.run(['dpkg','-i',path],check=True)
PY
apt-get update
apt-get install -y python3-pil python3-numpy ros-jazzy-desktop ros-dev-tools ros-jazzy-robot-state-publisher
if [[ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]]; then rosdep init; fi
echo 'ROS system dependencies installed.'

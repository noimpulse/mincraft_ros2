#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID == 0 ]]; then echo "Запускайте установщик без sudo; пароль будет запрошен при установке зависимостей."; exit 1; fi
if [[ ! -f /etc/os-release ]]; then echo 'Требуется Ubuntu 24.04'; exit 1; fi
. /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 24.04 ]]; then echo 'Поддерживается Ubuntu 24.04, включая WSL2.'; exit 1; fi
if ! command -v python3 >/dev/null || ! python3 -c 'import tkinter, PIL.Image, numpy' 2>/dev/null || ! command -v xterm >/dev/null; then
    echo 'Установка компонентов интерфейса. Потребуется пароль Linux.'
    sudo apt-get update
    sudo apt-get install -y python3 python3-tk python3-pil python3-numpy xterm
fi
python3 - "$0" "DIGEST" <<'PY'
import hashlib,io,os,pathlib,shlex,subprocess,sys,tarfile
raw=pathlib.Path(sys.argv[1]).read_bytes()
marker=b'\n__ROBOT_STUDIO_PAYLOAD__\n'
body=raw[raw.index(marker)+len(marker):]
if hashlib.sha256(body).hexdigest()!=sys.argv[2]:raise SystemExit('Повреждён установщик: контрольная сумма не совпадает')
home=pathlib.Path.home()
data=pathlib.Path(os.environ.get('XDG_DATA_HOME',str(home/'.local/share')))/'minecraft-robot-studio'
dest=data/('app-2.2.0-'+sys.argv[2][:8]);dest.mkdir(parents=True,exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(body),mode='r:gz') as tar:tar.extractall(dest,filter='data')
bindir=home/'.local/bin';bindir.mkdir(parents=True,exist_ok=True)
launcher=bindir/'minecraft-robot-studio'
launcher.write_text('#!/bin/sh\nexec bash '+shlex.quote(str(dest/'run.sh'))+' "$@"\n');launcher.chmod(0o755)
desktop=data.parent/'applications';desktop.mkdir(parents=True,exist_ok=True)
entry='[Desktop Entry]\nType=Application\nName=Minecraft Robot Studio\nComment=ROS 2 and Minecraft robot console\nExec=bash "'+str(dest/'run.sh')+'"\nIcon='+str(dest/'icon.svg')+'\nTerminal=false\nCategories=Development;Education;\n'
(desktop/'minecraft-robot-studio.desktop').write_text(entry)
print('Установлено: '+str(dest))
print('Откройте Minecraft Robot Studio из меню приложений. Сейчас запускаем интерфейс…')
if os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'):
    subprocess.Popen(['bash',str(dest/'run.sh')],start_new_session=True)
else:
    print('Нет графического сеанса. Откройте приложение в Linux desktop или WSLg.')
PY
exit $?
__ROBOT_STUDIO_PAYLOAD__

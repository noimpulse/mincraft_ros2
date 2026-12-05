"""Optional local display for Studio. Only the external bridge owns a ROS node."""
import json
import os
from pathlib import Path
import tempfile
import time


class Snapshot:
    def __init__(self, namespace):
        base = Path(os.environ.get('XDG_RUNTIME_DIR') or Path.home()/'.cache')
        domain = os.environ.get('ROS_DOMAIN_ID','0')
        name = namespace.strip('/').replace('/','-') or 'root'
        self.path = base/'minecraft-robot-studio'/f'{domain}-{name}.json'
        self.last = None
        self.retry = 0.

    def write(self, data, status):
        key = (data['robot'], data.get('dimension'), data.get('tick'), data['time'])
        if key == self.last or time.monotonic() < self.retry:
            return
        temp = None
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', dir=self.path.parent, delete=False) as stream:
                temp = Path(stream.name)
                json.dump(dict(data, status=status, received=time.monotonic()), stream)
            temp.replace(self.path)
            self.last = key
        except OSError:
            self.retry = time.monotonic()+5.
            if temp:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass

    def read(self):
        try:
            data = json.loads(self.path.read_text())
            if 0 <= time.monotonic()-data['received'] <= 1.2:
                return data
        except (OSError, ValueError, TypeError, KeyError):
            pass
        return None

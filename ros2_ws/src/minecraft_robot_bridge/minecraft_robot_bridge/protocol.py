"""Wire format and command watchdog, independent of ROS for unit testing."""
import json
import math
import uuid
from .imaging import decode
WHEELS = ('front_left', 'front_right', 'rear_left', 'rear_right')

class WheelTargets:

    def __init__(self, timeout=0.5):
        if timeout <= 0 or not math.isfinite(timeout):
            raise ValueError('timeout must be positive')
        self.timeout = timeout
        self.values = [0.0] * 4
        self.updated = [-math.inf] * 4

    def set(self, index, value, now):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('speed must be finite')
        self.values[index] = max(-20.0, min(20.0, value))
        self.updated[index] = now

    def set_all(self, values, now):
        if len(values) != 4 or not all((math.isfinite(x) for x in values)):
            raise ValueError('expected four finite speeds')
        for i, value in enumerate(values):
            self.set(i, value, now)

    def sample(self, now):
        return [v if 0 <= now - t < self.timeout else 0.0 for v, t in zip(self.values, self.updated)]

    def clear(self):
        self.values[:] = [0.0] * 4
        self.updated[:] = [-math.inf] * 4

def command(robot, values, headlights=False, camera=False, lossless=False):
    uuid.UUID(robot)
    if len(values) != 4 or not all((math.isfinite(v) for v in values)):
        raise ValueError('invalid wheels')
    return (json.dumps(dict(v=1, type='wheels', robot=robot, velocity=values, headlights=bool(headlights), camera=bool(camera), lossless=bool(lossless)), allow_nan=False) + '\n').encode('ascii')

def telemetry(line):
    d = json.loads(line, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    if not isinstance(d, dict) or d.get('v') != 1 or d.get('type') != 'telemetry':
        raise ValueError('unsupported frame')
    if not isinstance(d.get('robot'), str):
        raise ValueError('invalid robot UUID')
    uuid.UUID(d['robot'])
    required = ('orientation', 'angular_velocity', 'accel', 'wheel_position', 'wheel_velocity', 'encoder_ticks', 'encoder_cpr')
    missing = [key for key in required if key not in d]
    if missing:
        raise ValueError('Update Minecraft mod to 2.4.0; missing sensor fields: ' + ', '.join(missing))
    for key, size in [('orientation', 4), ('angular_velocity', 3), ('accel', 3), ('wheel_position', 4), ('wheel_velocity', 4)]:
        if len(d[key]) != size or not all((isinstance(x, (float, int)) and math.isfinite(x) for x in d[key])):
            raise ValueError(key)
    if len(d['scan']) != 360 or not all((x is None or (isinstance(x, (float, int)) and math.isfinite(x) and (0 <= x <= 16)) for x in d['scan'])):
        raise ValueError('scan')
    if not isinstance(d['time'], (int, float)) or not math.isfinite(d['time']) or d['time'] < 0:
        raise ValueError('time')
    d.setdefault('front_range', None)
    if d['front_range'] is not None and (not math.isfinite(d['front_range']) or not 0 <= d['front_range'] <= 4):
        raise ValueError('front range')
    if not isinstance(d['bumper'], bool):
        raise ValueError('bumper')
    if not isinstance(d.get('encoder_ticks'), list) or len(d['encoder_ticks']) != 4 or (not all((type(x) is int for x in d['encoder_ticks']))):
        raise ValueError('encoder ticks')
    if type(d.get('encoder_cpr')) is not int or d['encoder_cpr'] <= 0:
        raise ValueError('encoder resolution')
    darkness = d.get('line_darkness')
    if darkness is not None and (type(darkness) is not int or not 0 <= darkness <= 4095):
        raise ValueError('line darkness')
    allowed = {'v', 'type', 'robot', 'tick', 'time', 'dimension', 'accel', 'orientation', 'angular_velocity', 'wheel_position', 'wheel_velocity', 'encoder_ticks', 'encoder_cpr', 'scan', 'front_range', 'bumper', 'headlights', 'mod_version', 'protocol_features', 'line_darkness'}
    if type(d.get('course_complete',False)) is not bool:
        raise ValueError('course_complete')
    result = {key: value for key, value in d.items() if key in allowed or key == 'course_complete'}
    result['course_type'] = d.get('course_type', 'maze' if d.get('course_level') else 'free')
    if result['course_type'] not in ('line','maze','free'):
        raise ValueError('course_type')
    for field in ('course_level', 'course_attempt'):
        value = d.get(field, 0)
        if type(value) is not int or not 0 <= value <= (3 if field == 'course_level' else 2147483647):
            raise ValueError(field)
        result[field] = value
    if 'jpeg' in d or 'png' in d:
        if type(d.get('image_tick')) is not int or not 0 <= d['image_tick'] <= d['tick']:
            raise ValueError('image_tick')
        if not isinstance(d.get('vfov'), (int,float)) or not 1 < d['vfov'] < 179:
            raise ValueError('vfov')
        result.update(image_tick=d['image_tick'], vfov=d['vfov'])
    if 'xyz' in d:
        try:
            result['xyz'] = decode('xyz', d['xyz'])
        except ValueError as ex:
            result['lidar_error'] = str(ex)
    for field in ('rgb','jpeg','png'):
        if field in d:
            result[field] = decode(field,d[field])
    return result

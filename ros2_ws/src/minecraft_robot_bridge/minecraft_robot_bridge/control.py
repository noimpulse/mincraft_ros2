"""Dead reckoning from wheel encoders only. No motion planners."""
import math
RADIUS = 0.2
TRACK = 0.84

class EncoderOdometry:

    def __init__(self):
        self.previous = None
        self.height = 0.
        self.pose = [0.0, 0.0, 0.0]
        self.velocity = [0.0, 0.0]

    def update(self, positions, dt, pitch=0.):
        if self.previous is not None and dt > 0:
            d = [(b - a) * RADIUS for a, b in zip(self.previous, positions)]
            left = (d[0] + d[2]) / 2
            right = (d[1] + d[3]) / 2
            distance = (left + right) / 2
            turn = (right - left) / TRACK
            yaw = self.pose[2] + turn / 2
            self.pose[0] += distance * math.cos(pitch) * math.cos(yaw)
            self.pose[1] += distance * math.cos(pitch) * math.sin(yaw)
            self.height -= distance * math.sin(pitch)
            self.pose[2] += turn
            self.velocity = [distance / dt, turn / dt]
        self.previous = list(positions)
        return self.pose


def wheel_speeds(linear, angular):
    """Differential steering. Scale both sides together to preserve the requested curvature."""
    left = (linear - angular*TRACK/2)/RADIUS
    right = (linear + angular*TRACK/2)/RADIUS
    if not math.isfinite(left) or not math.isfinite(right):
        raise ValueError('cmd_vel must be finite')
    scale = max(1., abs(left)/20., abs(right)/20.)
    return [left/scale, right/scale]*2


def tilt(q):
    """Extract IMU roll and pitch. Heading still comes from wheel odometry."""
    x,y,z,w = q
    return (math.atan2(2*(w*x+y*z), 1-2*(x*x+y*y)),
            math.asin(max(-1., min(1., 2*(w*y-z*x)))))

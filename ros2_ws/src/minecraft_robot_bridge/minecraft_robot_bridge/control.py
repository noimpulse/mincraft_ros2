"""Dead reckoning from wheel encoders only. No motion planners."""
import math
RADIUS = 0.2
TRACK = 0.84

class EncoderOdometry:

    def __init__(self):
        self.previous = None
        self.pose = [0.0, 0.0, 0.0]
        self.velocity = [0.0, 0.0]

    def update(self, positions, dt):
        if self.previous is not None and dt > 0:
            d = [(b - a) * RADIUS for a, b in zip(self.previous, positions)]
            left = (d[0] + d[2]) / 2
            right = (d[1] + d[3]) / 2
            distance = (left + right) / 2
            turn = (right - left) / TRACK
            yaw = self.pose[2] + turn / 2
            self.pose[0] += distance * math.cos(yaw)
            self.pose[1] += distance * math.sin(yaw)
            self.pose[2] += turn
            self.velocity = [distance / dt, turn / dt]
        self.previous = list(positions)
        return self.pose

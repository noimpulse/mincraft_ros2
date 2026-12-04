"""Exercise the edge controller with the Java drivetrain and a single downward sample."""
from pathlib import Path
import math
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'ros2_ws/src/maze_school'))
from maze_school.edge import steering


def edge(x):
    phase = max(0,min(40,math.floor(x)-5))*math.pi/20
    return 8+math.floor(2*math.sin(phase)+.5)


def run(drive, delay):
    x,z,yaw,rate = 4.5,8.05,0.,0.
    pending = [[0.,0.]]*delay
    maximum = 0.
    for step in range(1600):
        sensor_x = x+.30*math.cos(yaw)
        sensor_z = z-.30*math.sin(yaw)
        darkness = 4080 if edge(sensor_x)<=sensor_z<edge(sensor_x)+3 else 400
        if sensor_x>=47:
            darkness=900
        pending.append(steering(darkness,-yaw,rate)[:2])
        left,right = pending.pop(0)
        print(left,right,0.,file=drive.stdin,flush=True)
        speed,side,rate,_ = map(float,drive.stdout.readline().split())
        mid = yaw+.05*rate
        x += .1*(speed*math.cos(mid)-side*math.sin(mid))
        z -= .1*(speed*math.sin(mid)+side*math.cos(mid))
        yaw += rate*.1
        maximum = max(maximum,abs(z-edge(x)))
        assert maximum<2.2,(step,x,z,maximum)
        if x>=47:
            print(f'Finish at {step/10:.1f} s, delay {delay/10:.1f} s, maximum edge error {maximum:.2f} m')
            return
    raise AssertionError('Finish not reached')


if __name__ == '__main__':
    java = ROOT/'mod/src/main/java/dev/rosrobot'
    with tempfile.TemporaryDirectory() as classes:
        sources = [java/name for name in ('Drive.java','DriveDynamics.java','Surface.java')]
        subprocess.run(['javac','-d',classes,*sources,ROOT/'tools/SchoolDrive.java'],check=True)
        for delay in (0,1,2):
            with subprocess.Popen(['java','-cp',classes,'SchoolDrive'],stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,text=True) as drive:
                try:
                    run(drive,delay)
                finally:
                    drive.stdin.close()

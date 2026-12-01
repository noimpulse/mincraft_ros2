"""Drive the actual lesson controller against the Java motor model and ideal corridor walls."""
from pathlib import Path
import math
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'mod/src/main/java/dev/rosrobot'
sys.path.insert(0, str(ROOT / 'ros2_ws/src/maze_school'))
from maze_school import level_1, level_2, level_3
from maze_school.steering import Controller


def wall_range(grid, x, z, angle):
    for step in range(1,801):
        distance = step*.02
        column = int((x+distance*math.cos(angle))/3)
        row = int((z-distance*math.sin(angle))/3)
        if grid[row][column] == '#':
            return distance
    return math.inf


def run(number, grid, route, drive):
    controller = Controller(route)
    x, z, yaw, rate, ticks = 4.5, 4.5, 0., 0., 0
    decks = set()
    for step in range(2500):
        for dx in (-.66,.66):
            for dz in (-.66,.66):
                assert grid[int((z+dz)/3)][int((x+dx)/3)] != '#', (number,step,x,z)
        if grid[int(z/3)][int(x/3)] == 'B':
            assert len(decks) == (2 if number==3 else 1)
            print(f'Level {number} reached B after {step/10:.1f} simulated seconds')
            return
        ramp = 7 if 3<=z<6 else 10 if number==3 and 21<=z<24 else -100
        if ramp+4 <= x < ramp+7:
            decks.add(ramp)
        grade = math.atan(.25)*(1 if ramp<=x<ramp+4 else -1 if ramp+7<=x<ramp+11 else 0)
        scan = [math.inf]*360
        for ray in (90,180,270):
            scan[ray] = wall_range(grid, x-.14*math.cos(yaw), z+.14*math.sin(yaw),
                                   yaw+math.radians(ray-180))
        left,right,_,_ = controller.update([ticks]*4,yaw,rate,-grade,scan)
        print(left,right,grade,file=drive.stdin,flush=True)
        speed, lateral, rate, angle = map(float,drive.stdout.readline().split())
        ticks = round(angle*1024/(2*math.pi))
        mid = yaw+.05*rate
        x += .1*(speed*math.cos(grade)*math.cos(mid)-lateral*math.sin(mid))
        z -= .1*(speed*math.cos(grade)*math.sin(mid)+lateral*math.cos(mid))
        yaw += rate*.1
    raise AssertionError((number,x,z,yaw,controller.index))


if __name__ == '__main__':
    rows = re.findall(r'"([#.AB]+)"',(JAVA/'Course.java').read_text(encoding='utf8'))
    assert len(rows)==33 and all(len(row)==13 for row in rows)
    with tempfile.TemporaryDirectory() as classes:
        sources = [JAVA/name for name in ('Drive.java','DriveDynamics.java','Surface.java')]
        subprocess.run(['javac','-d',classes,*sources,ROOT/'tools/SchoolDrive.java'],check=True)
        for i,lesson in enumerate((level_1,level_2,level_3)):
            with subprocess.Popen(['java','-cp',classes,'SchoolDrive'],stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,text=True) as drive:
                try:
                    run(i+1,rows[i*11:i*11+11],lesson.ROUTE,drive)
                finally:
                    drive.stdin.close()

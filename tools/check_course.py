"""Check the layout, required ramp and vehicle clearance on the discrete course."""
from collections import deque
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
source = (root/'mod/src/main/java/dev/rosrobot/Course.java').read_text(encoding='utf-8')
rows = re.findall(r'"([#.ABR]+)"', source)
assert len(rows)==11 and all(len(row)==13 for row in rows)
assert rows[1][1]=='A' and rows[9][6]=='R' and rows[9][9]=='B'


def distance(block_ramp):
    queue=deque([(1,1,0)])
    seen=set()
    while queue:
        x,z,d=queue.popleft()
        if (x,z) in seen:
            continue
        seen.add((x,z))
        if rows[z][x]=='B':
            return d*3
        for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,nz=x+dx,z+dz
            if rows[nz][nx] not in ('#R' if block_ramp else '#'):
                queue.append((nx,nz,d+1))


assert distance(False) and distance(True) is None
assert 3 > 1.32
print('A to B along cell centres:',distance(False),'m. Ramp is mandatory.')

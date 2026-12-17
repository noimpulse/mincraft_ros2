import base64
import json
import socket
import threading
import time
import unittest
from minecraft_robot_bridge.transport import Transport
from test_protocol import frame

class TransportTests(unittest.TestCase):
    def test_bad_cloud_does_not_interrupt_tcp_or_other_sensors(self):
        cloud = bytes(8192*12)
        encoded = base64.b64encode(cloud).decode()
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen()
            server.settimeout(3)
            transport = Transport('127.0.0.1', server.getsockname()[1])
            transport.start()
            try:
                with server.accept()[0] as peer:
                    original = frame()
                    for index, value in enumerate((encoded, '!!!!', 'AA==', encoded)):
                        data = dict(original, tick=index, line_darkness=1200+index, xyz=value)
                        peer.sendall((json.dumps(data)+'\n').encode())
                        deadline = time.monotonic() + 2
                        received = transport.pop()
                        while received is None and time.monotonic() < deadline:
                            time.sleep(.005)
                            received = transport.pop()
                        self.assertIsNotNone(received)
                        self.assertEqual(received['line_darkness'], 1200+index)
                        if value == encoded:
                            self.assertEqual(received['xyz'], cloud)
                            self.assertNotIn('lidar_error', received)
                        else:
                            self.assertNotIn('xyz', received)
                            self.assertIn('xyz', received['lidar_error'])
                        if index == 0:
                            generation = transport.generation
                        self.assertEqual(transport.generation, generation)
            finally:
                transport.close()

    def test_new_world_robot_without_front_hit_stays_connected(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1',0)); server.listen(); server.settimeout(3)
            t=Transport('127.0.0.1',server.getsockname()[1]); t.start()
            try:
                with server.accept()[0] as peer:
                    old=frame(); old['front_range']=1.5
                    peer.sendall((json.dumps(old)+'\n').encode())
                    deadline=time.monotonic()+1
                    while t.robot != old['robot'] and time.monotonic()<deadline: time.sleep(.005)
                    self.assertEqual(t.robot,old['robot'])
                    t.set_all([5]*4)
                    new=frame(); new['robot']='87654321-4321-4321-4321-cba987654321'
                    del new['front_range']  # Old Gson omitted null-valued object properties.
                    peer.sendall((json.dumps(new)+'\n').encode())
                    deadline=time.monotonic()+1
                    while t.robot != new['robot'] and time.monotonic()<deadline: time.sleep(.005)
                    self.assertEqual(t.robot,new['robot'])
                    self.assertIsNone(t.pop()['front_range'])
                    self.assertEqual(t.targets.sample(time.monotonic()),[0]*4)
                    self.assertTrue(t.status.startswith('connected:'))
            finally: t.close()

    def test_fragmented_frame_commands_and_disconnect(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1',0)); server.listen(); server.settimeout(3)
            t=Transport('127.0.0.1',server.getsockname()[1]); t.start()
            try:
                with server.accept()[0] as peer:
                    peer.settimeout(2)
                    data=(json.dumps(frame())+'\n').encode()
                    peer.sendall(data[:100]); peer.sendall(data[100:])
                    deadline=time.monotonic()+2
                    while t.robot is None and time.monotonic()<deadline: time.sleep(.01)
                    self.assertIsNotNone(t.pop())
                    self.assertEqual(t.rx_frames,1)
                    self.assertEqual(t.last_tick,20)
                    self.assertIsNotNone(t.last_rx)
                    t.set_all([1,2,3,4]); buf=b''; found=False
                    while time.monotonic()<deadline:
                        buf+=peer.recv(4096)
                        while b'\n' in buf:
                            line,buf=buf.split(b'\n',1)
                            if json.loads(line)['velocity']==[1,2,3,4]: found=True
                        if found: break
                    self.assertTrue(found)
                    deadline=time.monotonic()+1
                    found=False
                    while time.monotonic()<deadline:
                        buf+=peer.recv(4096)
                        while b'\n' in buf:
                            line,buf=buf.split(b'\n',1)
                            if json.loads(line)['velocity']==[0]*4: found=True
                        if found: break
                    self.assertTrue(found,'commands must expire without ROS refresh')
                deadline=time.monotonic()+1
                while t.robot is not None and time.monotonic()<deadline: time.sleep(.01)
                self.assertIsNone(t.robot)
                self.assertEqual(t.targets.sample(time.monotonic()),[0]*4)
            finally: t.close()

    def test_large_split_camera_frame_followed_by_plain_telemetry(self):
        import base64
        with socket.socket() as server:
            server.bind(('127.0.0.1',0))
            server.listen()
            server.settimeout(3)
            t=Transport('127.0.0.1',server.getsockname()[1])
            t.camera=t.lossless=True
            t.start()
            try:
                with server.accept()[0] as peer:
                    peer.settimeout(3)
                    payload=bytes(range(256))*8192
                    d=frame()
                    d.update(png=base64.b64encode(payload).decode(),vfov=70.,image_tick=18)
                    wire=json.dumps(d).encode()+b'\n'
                    for start in range(0,len(wire),32000):
                        peer.sendall(wire[start:start+32000])
                    with peer.makefile('rb') as stream:
                        cmd=json.loads(stream.readline())
                    self.assertTrue(cmd['camera'] and cmd['lossless'])
                    self.assertEqual(t.pop()['png'],payload)
                    peer.sendall(json.dumps(frame()).encode()+b'\n')
                    end=time.monotonic()+2
                    while t.rx_frames<2 and time.monotonic()<end:time.sleep(.005)
                    self.assertNotIn('png',t.pop())
            finally:
                t.close()

    def test_close_wakes_connected_network_thread(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1',0));server.listen();server.settimeout(3)
            t=Transport('127.0.0.1',server.getsockname()[1]);t.start()
            with server.accept()[0] as peer:
                try:
                    peer.sendall((json.dumps(frame())+'\n').encode())
                    end=time.monotonic()+1
                    while t.rx_frames==0 and time.monotonic()<end:time.sleep(.005)
                    self.assertEqual(t.rx_frames,1)
                    t.close()
                    self.assertFalse(t.thread.is_alive())
                    self.assertIsNone(t.peer)
                finally:t.close()

if __name__=='__main__': unittest.main()

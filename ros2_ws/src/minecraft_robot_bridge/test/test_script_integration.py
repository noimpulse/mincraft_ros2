"""Run the real bridge and script API on a deterministic in-memory ROS bus.

This tests application logic and discovery/retry behaviour, not a DDS implementation.
"""
import collections
import copy
import importlib
import contextlib
import io
import json
import math
from pathlib import Path
import runpy
import sys
import threading
import types
import unittest
from unittest.mock import patch
from unittest.mock import Mock
from minecraft_robot_bridge.protocol import WheelTargets,telemetry
from test_protocol import frame


class Message:
    FLOAT32=7
    INFRARED=1
    def __init__(self,**kw):self.__dict__.update(kw)
    def __getattr__(self,name):
        if name.startswith('__'):raise AttributeError(name)
        value=0. if name in ('x','y','z','w') else Message()
        setattr(self,name,value);return value


class Bus:
    def __init__(self):
        self.now=0.;self.subs=collections.defaultdict(list);self.queue=[];self.timers=[]
        self.transport=None;self.bridge=None;self.drop_first_command=True
        self.d=frame();self.d.update(protocol_features='lights,motor_servo,bumper_latch,line_darkness,lidar_entities,encoder_ticks,force_dynamics',
            mod_version='2.3.0',line_darkness=2000)
        self.sent=[];self.bumper=False;self.angles=[0.]*4

    def step(self):
        self.now+=.05
        t=self.transport
        values=t.targets.sample(self.now)
        self.angles=[p+v*.05 for p,v in zip(self.angles,values)]
        counts=[round(p*1024/(2*math.pi)) for p in self.angles]
        self.d['wheel_velocity']=[(n-p)*2*math.pi/1024/.05 for n,p in zip(counts,self.d['encoder_ticks'])]
        self.d['encoder_ticks']=counts
        self.d['wheel_position']=[n*2*math.pi/1024 for n in counts]
        self.d['time']=self.now;self.d['bumper']=self.bumper
        self.d['headlights']=t.headlights
        t.data=telemetry(json.dumps(self.d))
        for callback in self.timers:callback()
        for _ in range(100):
            if not self.queue:break
            topic,message=self.queue.pop(0)
            for callback in self.subs[topic]:callback(copy.deepcopy(message))
        else:raise AssertionError('Message loop')

    def modules(self):
        bus=self
        class Publisher:
            def __init__(self,topic):self.topic=topic
            def publish(self,message):
                bus.sent.append((self.topic,copy.deepcopy(message)))
                if self.topic.endswith('/command') and bus.drop_first_command:
                    bus.drop_first_command=False;return
                bus.queue.append((self.topic,copy.deepcopy(message)))
            def get_subscription_count(self):return len(bus.subs[self.topic]) if bus.now>=.8 else 0
        class Node:
            def __init__(self,name,namespace='',**kw):
                self.namespace='/minecraft_robot' if name=='bridge' else namespace
            def get_namespace(self):return self.namespace
            def topic(self,name):return name if name.startswith('/') else self.namespace+'/'+name
            def create_publisher(self,kind,name,qos):return Publisher(self.topic(name))
            def create_subscription(self,kind,name,callback,qos):
                bus.subs[self.topic(name)].append(callback);return callback
            def create_timer(self,interval,callback,**kw):bus.timers.append(callback);return callback
            def get_parameter(self,name):return types.SimpleNamespace(value=False)
            def declare_parameter(self,name,default):return types.SimpleNamespace(value=default)
            def get_logger(self):return types.SimpleNamespace(info=lambda _:None,warning=lambda _:None)
            def destroy_node(self):pass
        class Transport:
            def __init__(self,*args):
                self.lock=threading.Lock();self.targets=WheelTargets();self.headlights=False
                self.drive_mode='velocity';self.generation=1;self.status='connected';self.data=None
                self.last_rx=None;self.last_tick=None;self.rx_frames=0
                bus.transport=self
            def start(self):pass
            def close(self):pass
            def pop(self):result=self.data;self.data=None;return result
            def set_all(self,values):self.targets.set_all(values,bus.now)
            def set(self,index,value):self.targets.set(index,value,bus.now)
        class Clock:
            def __init__(self,**kw):pass
        def module(name,**members):return types.SimpleNamespace(**members)
        modules={
            'rclpy':module('rclpy',ok=lambda:True,create_node=Node,init=lambda **kwargs:None,shutdown=lambda:None,
                          executors=types.SimpleNamespace(ExternalShutdownException=RuntimeError),
                          spin_once=lambda node,timeout_sec=.05:bus.step()),
            'rclpy.node':module('rclpy.node',Node=Node),
            'rclpy.clock':module('rclpy.clock',Clock=Clock,ClockType=types.SimpleNamespace(SYSTEM_TIME=1,STEADY_TIME=3)),
            'rclpy.qos':module('rclpy.qos',qos_profile_sensor_data=object()),
            'tf2_ros':module('tf2_ros',TransformBroadcaster=lambda _:types.SimpleNamespace(sendTransform=lambda _:None))}
        for package,names in {
            'std_msgs':['Float64','Float64MultiArray','Bool','String','Int64MultiArray','Int32'],
            'builtin_interfaces':['Time'],'geometry_msgs':['TransformStamped','Twist'],
            'nav_msgs':['Odometry'],'rosgraph_msgs':['Clock'],
            'sensor_msgs':['PointCloud2','PointField','Image','CameraInfo','CompressedImage','LaserScan','Imu','JointState','Range']}.items():
            modules[package]=module(package)
            modules[package+'.msg']=module(package+'.msg',**{name:Message for name in names})
        return modules,Transport


class ScriptIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.bus=Bus();modules,transport=self.bus.modules()
        self.modules=patch.dict(sys.modules,modules);self.modules.start()
        for name in ('minecraft_robot_bridge.bridge','minecraft_robot_bridge.client'):
            sys.modules.pop(name,None)
        bridge=importlib.import_module('minecraft_robot_bridge.bridge')
        self.client=importlib.import_module('minecraft_robot_bridge.client')
        self.time=patch('time.monotonic',lambda:self.bus.now);self.time.start()
        self.transport=patch.object(bridge,'Transport',transport);self.transport.start()
        monitor=patch.object(bridge,"Snapshot");monitor.start();self.addCleanup(monitor.stop)
        self.bridge=bridge.Bridge();self.robot=self.client.Robot().ready()

    def tearDown(self):
        self.robot.close();self.bridge.destroy_node();self.transport.stop();self.time.stop();self.modules.stop()
        for name in ('minecraft_robot_bridge.bridge','minecraft_robot_bridge.client'):
            sys.modules.pop(name,None)

    def test_lights_retry_and_confirm_sensor_state(self):
        self.robot.lights(True);self.assertTrue(self.robot.sensors()['headlights'])
        for _ in range(20):self.robot.step(.05)
        self.assertTrue(self.robot.sensors()['headlights'])
        self.robot.lights(False);self.assertFalse(self.robot.sensors()['headlights'])

    def test_low_level_motor_commands_and_encoder_counts(self):
        self.robot.set_wheels([1.,2.,3.,4.])
        for _ in range(10):self.robot.step(.05)
        counts=self.robot.encoders()
        self.assertTrue(0<counts[0]<counts[1]<counts[2]<counts[3])
        self.robot.stop()
        self.assertEqual(self.bus.transport.targets.sample(self.bus.now),[0.]*4)
        state=self.robot.sensors()
        for n,p in zip(state['wheel_position'],state['encoder_ticks']):
            self.assertAlmostEqual(n,p*2*math.pi/1024)

    def test_native_twist_and_watchdog(self):
        cb, = self.bus.subs['/minecraft_robot/cmd_vel']
        cb(Message(linear=Message(x=.4), angular=Message(z=0.)))
        self.assertEqual(self.bus.transport.targets.sample(self.bus.now), [2.]*4)
        self.assertEqual(self.bus.transport.targets.sample(self.bus.now+.6), [0.]*4)

    def test_cloud_image_and_finish_are_typed_and_separate(self):
        import base64,struct
        pack=lambda data:base64.b64encode(data).decode()
        self.bus.d.update(xyz=pack(struct.pack('<fff',1.,2.,3.)),rgb=pack(bytes(128*72*3)),course_complete=True)
        self.bus.step()
        out=dict(self.bus.sent)
        cloud=out['/minecraft_robot/points']
        self.assertEqual((cloud.width,cloud.point_step,cloud.header.frame_id),(1,12,'laser_link'))
        self.assertEqual(struct.unpack('<fff',cloud.data),(1.,2.,3.))
        image=out['/minecraft_robot/camera/image_raw']
        info=out['/minecraft_robot/camera/camera_info']
        self.assertEqual((image.width,image.height,image.step),(128,72,384))
        self.assertEqual(info.header.frame_id,'camera_optical_frame')
        self.assertTrue(out['/minecraft_robot/course/complete'].data)
        self.assertNotIn('xyz',json.loads(out['/minecraft_robot/telemetry'].data))

    def test_minecraft_jpeg_preserves_original_and_capture_time(self):
        import base64, io
        from PIL import Image
        buf=io.BytesIO()
        Image.new('RGB',(1920,1080),(220,45,20)).save(buf,'JPEG',quality=96)
        self.bus.d.update(jpeg=base64.b64encode(buf.getvalue()).decode(),vfov=70.,image_tick=18)
        self.bus.step()
        out=dict(self.bus.sent)
        raw=out['/minecraft_robot/camera/image_raw']
        self.assertEqual((raw.width,raw.height,len(raw.data)),(1920,1080,1920*1080*3))
        self.assertGreater(raw.data[0],raw.data[2])
        self.assertEqual(raw.header.stamp.nanosec,900000000)
        self.assertEqual(bytes(out['/minecraft_robot/camera/image_raw/compressed'].data),buf.getvalue())
        self.assertEqual(out['/minecraft_robot/camera/source'].data,'minecraft')

    def test_lossless_camera_preserves_pixels(self):
        import base64, io
        from PIL import Image
        buf=io.BytesIO()
        pixels=bytes(range(24))
        Image.frombytes('RGB',(4,2),pixels).save(buf,'PNG')
        self.bus.d.update(png=base64.b64encode(buf.getvalue()).decode(),vfov=70.,image_tick=18)
        self.bus.step()
        out=dict(self.bus.sent)
        self.assertEqual(bytes(out['/minecraft_robot/camera/image_raw'].data),pixels)
        self.assertIn('png',out['/minecraft_robot/camera/image_raw/compressed'].format)

    def test_only_one_motor_changes(self):
        self.robot.set_wheel(2,3.)
        for _ in range(5):self.robot.step(.05)
        counts=self.robot.encoders()
        self.assertEqual([counts[i] for i in (0,1,3)],[0,0,0]);self.assertGreater(counts[2],0)

    def test_no_high_level_commands_or_truth_topics(self):
        for name in ('move','turn','drive','power','run','wheels','wheel'):
            self.assertFalse(hasattr(self.robot,name),name)
        for name in ('drive_distance','turn_angle','wheel_pwm','odometry_source','drive_mode'):
            self.assertFalse(self.bus.subs['/minecraft_robot/'+name],name)
        self.assertNotIn('pose',self.robot.sensors());self.assertNotIn('surface',self.robot.sensors())

    def test_scalar_darkness_raw_value_and_invalid_high_level_request(self):
        self.assertEqual(self.robot.sensors()['line_darkness'],2000)
        self.assertNotIn('line_blocks',self.robot.sensors())
        request=dict(id='illegal',op='distance',target=1.)
        self.robot._publish(request);self.robot.step(.05)
        self.robot._publish(request);self.robot.step(.05)
        self.assertEqual(self.robot.results['illegal']['status'],'error')

    def test_world_change_aborts_cycle(self):
        self.bus.d['robot']='87654321-4321-4321-4321-cba987654321'
        with self.assertRaises(ConnectionError):self.robot.step(.05)
        self.robot.stop();self.assertEqual(self.bus.transport.targets.sample(self.bus.now),[0.]*4)

    def test_repeated_snapshot_cannot_refresh_stale_game_time(self):
        snapshot=json.dumps(self.robot.latest)
        received=self.robot.received
        self.bus.now+=1.1
        self.robot._telemetry(Message(data=snapshot))
        self.assertEqual(self.robot.received,received)
        with self.assertRaisesRegex(ConnectionError,'игрового тика'):
            self.robot._online()
        updated=json.loads(snapshot);updated['time']+=.1
        self.robot._telemetry(Message(data=json.dumps(updated)))
        self.robot._online()

    def test_ready_distinguishes_paused_game_from_missing_ros_bridge(self):
        self.robot.latest=None
        self.robot.timeout=.2
        self.robot._spin=lambda seconds=.05:setattr(self.bus,'now',self.bus.now+.05)
        with self.assertRaisesRegex(TimeoutError,'ROS-мост найден'):
            self.robot.ready()

    def test_ready_reports_missing_command_subscribers_with_telemetry(self):
        self.robot.pub.get_subscription_count=lambda:0
        self.robot.wheel_pub.get_subscription_count=lambda:0
        self.robot.timeout=.2
        with self.assertRaisesRegex(TimeoutError,'подписчики команд'):
            self.robot.ready()

    def test_ready_reports_ros_discovery_without_any_data(self):
        self.robot.latest=None
        self.robot.pub.get_subscription_count=lambda:0
        self.robot.wheel_pub.get_subscription_count=lambda:0
        self.robot.timeout=.2
        self.robot._spin=lambda seconds=.05:setattr(self.bus,'now',self.bus.now+.05)
        with self.assertRaisesRegex(TimeoutError,'ROS_DOMAIN_ID'):
            self.robot.ready()

    def test_diagnostics_reports_network_and_ros_progress_separately(self):
        messages=[]
        dummy=types.SimpleNamespace(
            diagnostics_stop=types.SimpleNamespace(wait=Mock(side_effect=[False,True])),
            transport=types.SimpleNamespace(last_rx=self.bus.now,rx_frames=42,last_tick=84),
            published_frames=7,poll_stage='publish telemetry',
            get_logger=lambda:types.SimpleNamespace(info=messages.append))
        type(self.bridge).diagnostics(dummy)
        self.assertIn('tcp_rx=42',messages[0])
        self.assertIn('ros_frames=7',messages[0])
        self.assertIn('stage=publish telemetry',messages[0])

    def test_second_sigint_is_ignored_before_transport_cleanup(self):
        module=sys.modules['minecraft_robot_bridge.bridge']
        events=[]
        node=types.SimpleNamespace(destroy_node=lambda:events.append('destroy'))
        with patch.object(module,'Bridge',return_value=node), \
             patch.object(module.rclpy,'spin',side_effect=KeyboardInterrupt,create=True), \
             patch.object(module.signal,'signal',side_effect=lambda *args:events.append('ignore')), \
             patch.object(module.rclpy,'shutdown',side_effect=lambda:events.append('shutdown')):
            module.main()
        self.assertEqual(events,['ignore','destroy','shutdown'])

    def test_legacy_client_programs_execute(self):
        folder=Path(__file__).resolve().parents[4]/'studio/tests/legacy_programs'
        if not folder.exists():self.skipTest('Studio sources are outside this ROS workspace')
        examples=sorted(folder.glob('*.py'));self.assertEqual(len(examples),14)
        with contextlib.redirect_stdout(io.StringIO()):
            for path in examples:
                with self.subTest(example=path.name):
                    runpy.run_path(str(path),run_name='__main__')
                    self.assertEqual(self.bus.transport.targets.sample(self.bus.now),[0.]*4)

if __name__=='__main__':unittest.main()

import json
import threading
import unittest
from minecraft_robot_bridge.commands import Commands,decode_request
from minecraft_robot_bridge.protocol import telemetry
from test_protocol import frame

class Motor:
    def __init__(self):self.lock=threading.Lock();self.headlights=False;self.values=[0.]*4
    def set_all(self,values):self.values=list(values)

class CommandTests(unittest.TestCase):
    def setUp(self):
        self.motor=Motor();self.c=Commands(self.motor);self.d=frame();self.d['protocol_features']='lights,encoder_ticks'
    def test_lights_ready_retry_and_ack(self):
        request=dict(id='a',op='lights',value=True)
        self.assertEqual(self.c.execute(request,None,0,10)['status'],'waiting')
        self.assertEqual(self.c.execute(request,self.d,10,10)['status'],'accepted')
        self.assertTrue(self.motor.headlights)
        self.assertEqual(self.c.execute(request,self.d,10,10)['status'],'accepted')
    def test_stop_without_telemetry(self):
        self.motor.values=[3.]*4
        self.assertEqual(self.c.execute(dict(id='a',op='stop'),None,0,10)['status'],'complete')
        self.assertEqual(self.motor.values,[0.]*4)
    def test_high_level_commands_rejected(self):
        for op in ('distance','turn','drive','power'):
            result=self.c.execute(dict(id=op,op=op,target=1),self.d,10,10)
            self.assertEqual(result['status'],'error')
        self.assertEqual(self.motor.values,[0.]*4)
    def test_scalar_darkness_raw_adc_and_no_semantics(self):
        for raw in (0,1,2000,4095,None):
            d=frame();d.update(line_darkness=raw,line_blocks=['secret'],surface='secret',pose=[1,2,3,4])
            parsed=telemetry(json.dumps(d));self.assertEqual(parsed['line_darkness'],raw)
            for key in ('line_blocks','surface','pose'):self.assertNotIn(key,parsed)
        for raw in (-1,4096,1.5,True,[2000]):
            d=frame();d['line_darkness']=raw
            with self.assertRaises(ValueError):telemetry(json.dumps(d))
    def test_request_requires_object(self):
        with self.assertRaises(ValueError):decode_request('[]')

if __name__=='__main__':unittest.main()

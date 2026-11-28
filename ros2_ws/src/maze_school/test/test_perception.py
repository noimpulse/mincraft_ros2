from types import SimpleNamespace as Message
import struct
import unittest
from maze_school.perception import gold_mask, nearest_ahead


class SensorTests(unittest.TestCase):
    def test_mask_with_row_padding(self):
        image = Message(width=2, height=1, encoding='rgb8', step=8,
                        data=bytes([244,190,20, 20,190,244, 0,0]))
        self.assertEqual(gold_mask(image).tolist(), [[True,False]])

    def test_cloud_filters_floor_and_side_wall(self):
        fields = [Message(name=name, offset=4*i, count=1, datatype=7)
                  for i,name in enumerate('xyz')]
        data = b''.join(struct.pack('<fff', *point) for point in
                        [(1,0,-.84), (.2,1,0), (3,0,0), (2,.1,-.2)])
        cloud = Message(fields=fields, width=4, height=1, is_bigendian=False,
                        row_step=48, point_step=12, data=data)
        self.assertAlmostEqual(nearest_ahead(cloud), 2.)
        cloud.width = 0
        self.assertEqual(nearest_ahead(cloud), float('inf'))

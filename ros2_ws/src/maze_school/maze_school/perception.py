"""Обработка RGB и XYZ отдельно от транспорта ROS."""
import numpy as np


def gold_mask(image):
    if image.encoding != 'rgb8' or image.step < image.width*3:
        raise ValueError('Ожидается rgb8')
    rows = np.frombuffer(image.data, dtype=np.uint8).reshape(image.height, image.step)
    rgb = rows[:, :image.width*3].reshape(image.height, image.width, 3)
    red, green, blue = rgb.astype(np.int16).transpose(2,0,1)
    # Подбирайте пороги под текстуры и освещение. Жёлтые объекты тоже попадут в маску.
    return (red > 105) & (green > 80) & (red-blue > 60) & (green-blue > 35)


def nearest_ahead(cloud):
    offsets = {f.name:f.offset for f in cloud.fields if f.datatype == 7 and f.count == 1}
    if not all(axis in offsets for axis in 'xyz'):
        raise ValueError('Нужны поля x, y, z типа FLOAT32')
    if not cloud.width or not cloud.height:
        return float('inf')
    dtype = '>f4' if cloud.is_bigendian else '<f4'
    x,y,z = [np.ndarray((cloud.height,cloud.width), dtype=dtype, buffer=cloud.data,
                        offset=offsets[axis], strides=(cloud.row_step,cloud.point_step))
             for axis in 'xyz']
    # Координаты относительно лидара. Отсекаем пол и точки за пределами ширины шасси.
    keep = (x > 0) & (abs(y) < .66) & (z > -.72) & (z < .07) & np.isfinite(x)
    return float(x[keep].min()) if keep.any() else float('inf')

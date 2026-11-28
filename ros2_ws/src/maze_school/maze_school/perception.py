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

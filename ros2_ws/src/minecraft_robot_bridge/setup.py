from glob import glob
from setuptools import setup
setup(
    name='minecraft_robot_bridge', version='2.4.0', packages=['minecraft_robot_bridge'],
    data_files=[('share/ament_index/resource_index/packages', ['resource/minecraft_robot_bridge']),
                ('share/minecraft_robot_bridge', ['package.xml']),
                ('share/minecraft_robot_bridge/launch', glob('launch/*.py')),
                ('share/minecraft_robot_bridge/urdf', glob('urdf/*.urdf')),
                ('share/minecraft_robot_bridge/rviz', glob('rviz/*.rviz'))],
    install_requires=['setuptools'], zip_safe=True,
    maintainer='noimpulse', maintainer_email='131529515+noimpulse@users.noreply.github.com',
    project_urls={'Issues': 'https://github.com/noimpulse/mincraft_ros2/issues'},
    description='Minecraft ROS 2 bridge', license='MIT',
    entry_points={'console_scripts': ['bridge = minecraft_robot_bridge.bridge:main']},
)

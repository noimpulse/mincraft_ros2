from glob import glob
from setuptools import setup
setup(
    name='minecraft_robot_bridge', version='2.0.0', packages=['minecraft_robot_bridge'],
    data_files=[('share/ament_index/resource_index/packages', ['resource/minecraft_robot_bridge']),
                ('share/minecraft_robot_bridge', ['package.xml']),
                ('share/minecraft_robot_bridge/launch', glob('launch/*.py')),
                ('share/minecraft_robot_bridge/urdf', glob('urdf/*.urdf')),
                ('share/minecraft_robot_bridge/rviz', glob('rviz/*.rviz'))],
    install_requires=['setuptools'], zip_safe=True,
    maintainer='ROS Robot contributors', maintainer_email='maintainer@example.com',
    description='Minecraft ROS 2 bridge', license='MIT',
    entry_points={'console_scripts': ['bridge = minecraft_robot_bridge.bridge:main']},
)

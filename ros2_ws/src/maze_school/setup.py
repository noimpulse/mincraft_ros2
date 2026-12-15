from setuptools import setup

setup(
    name='maze_school', version='2.4.0', packages=['maze_school'],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/maze_school']),
        ('share/maze_school', ['package.xml']),
        ('share/maze_school/launch', ['launch/course.launch.py']),
    ],
    entry_points={'console_scripts': [
        'navigate = maze_school.navigator:main',
        'follow_line = maze_school.line:main',
        'sensors = maze_school.sensors:main',
    ]},
)

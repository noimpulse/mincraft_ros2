from setuptools import setup

setup(name='robot_lab', version='2.4.0', packages=['robot_lab'],
      maintainer='noimpulse', maintainer_email='131529515+noimpulse@users.noreply.github.com',
      project_urls={'Issues': 'https://github.com/noimpulse/mincraft_ros2/issues'},
      data_files=[
          ('share/ament_index/resource_index/packages', ['resource/robot_lab']),
          ('share/robot_lab', ['package.xml']),
          ('share/robot_lab/launch', ['launch/lab.launch.py'])],
      install_requires=['setuptools'],
      entry_points={'console_scripts': [
          'observe = robot_lab.observe:main',
          'encoder_trial = robot_lab.encoder_trial:main']})

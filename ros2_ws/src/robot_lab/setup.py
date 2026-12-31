from setuptools import setup

setup(name='robot_lab', version='2.4.0', packages=['robot_lab'],
      data_files=[
          ('share/ament_index/resource_index/packages', ['resource/robot_lab']),
          ('share/robot_lab', ['package.xml']),
          ('share/robot_lab/launch', ['launch/lab.launch.py'])],
      install_requires=['setuptools'],
      entry_points={'console_scripts': [
          'observe = robot_lab.observe:main',
          'encoder_trial = robot_lab.encoder_trial:main']})

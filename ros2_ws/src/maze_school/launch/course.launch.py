from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('level', default_value='0'),
        DeclareLaunchArgument('namespace', default_value='minecraft_robot'),
        Node(package='maze_school', executable='navigate', output='screen',
             namespace=LaunchConfiguration('namespace'),
             parameters=[{'level': ParameterValue(LaunchConfiguration('level'), value_type=int)}]),
    ])

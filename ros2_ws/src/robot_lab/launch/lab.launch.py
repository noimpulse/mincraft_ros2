from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    ns = LaunchConfiguration('namespace')
    return LaunchDescription([
        DeclareLaunchArgument('namespace', default_value='minecraft_robot'),
        DeclareLaunchArgument('drive', default_value='false'),
        Node(package='robot_lab', executable='observe', namespace=ns, output='screen',
             parameters=[{'use_sim_time': True}]),
        Node(package='robot_lab', executable='encoder_trial', namespace=ns, output='screen',
             condition=IfCondition(LaunchConfiguration('drive'))),
    ])

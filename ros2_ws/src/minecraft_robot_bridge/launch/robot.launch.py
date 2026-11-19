from pathlib import Path
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    urdf=Path(get_package_share_directory('minecraft_robot_bridge'),'urdf','robot.urdf').read_text()
    return LaunchDescription([
        DeclareLaunchArgument('namespace',default_value='minecraft_robot'),
        DeclareLaunchArgument('camera_lossless',default_value='false'),
        DeclareLaunchArgument('host',default_value='auto'),
        DeclareLaunchArgument('port',default_value='8765'),
        Node(package='minecraft_robot_bridge',executable='bridge',namespace=LaunchConfiguration('namespace'),output='screen',
             parameters=[{'host':LaunchConfiguration('host'),
                          'port':ParameterValue(LaunchConfiguration('port'),value_type=int),
                          'camera_lossless':ParameterValue(LaunchConfiguration('camera_lossless'),value_type=bool),
                          'publish_clock':True}]),
        Node(package='robot_state_publisher',executable='robot_state_publisher',namespace=LaunchConfiguration('namespace'),
             parameters=[{'robot_description':urdf,'use_sim_time':True}]),
    ])

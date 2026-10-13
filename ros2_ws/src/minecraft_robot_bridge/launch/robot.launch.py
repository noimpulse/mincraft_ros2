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
        DeclareLaunchArgument('host',default_value='auto'),
        DeclareLaunchArgument('port',default_value='8765'),
        Node(package='minecraft_robot_bridge',executable='bridge',namespace='minecraft_robot',output='screen',
             parameters=[{'host':LaunchConfiguration('host'),
                          'port':ParameterValue(LaunchConfiguration('port'),value_type=int),
                          'publish_clock':True}]),
        Node(package='robot_state_publisher',executable='robot_state_publisher',namespace='minecraft_robot',
             parameters=[{'robot_description':urdf,'use_sim_time':True}]),
    ])

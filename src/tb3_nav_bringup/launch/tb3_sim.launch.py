import os

from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    default_params = os.path.join(
        get_package_share_directory('tb3_nav_bringup'),
        'params',
        'nav2_params_dwb.yaml')

    nav2_launch = os.path.join(
        get_package_share_directory('nav2_bringup'),
        'launch',
        'tb3_simulation_launch.py')

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='Nav2 yaml'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(nav2_launch),
            launch_arguments={
                'headless': 'False',
                'params_file': LaunchConfiguration('params_file'),
            }.items(),
        ),
        Node(
            package='tb3_nav_bringup',
            executable='cmd_vel_watch',
            name='cmd_vel_watch',
            output='screen',
            emulate_tty=True,
        ),
    ])

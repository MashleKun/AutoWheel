from pathlib import Path
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config = Path(get_package_share_directory("autowheel_slam")) / "config"
    mapping = IfCondition(LaunchConfiguration("mapping"))
    return LaunchDescription(
        [
            DeclareLaunchArgument("mapping", default_value="true"),
            Node(
                package="rf2o_laser_odometry",
                executable="rf2o_laser_odometry_node",
                parameters=[
                    dict(
                        laser_scan_topic="/scan",
                        odom_topic="/odom",
                        publish_tf=True,
                        base_frame_id="base_link",
                        odom_frame_id="odom",
                        init_pose_from_topic="",
                        freq=10.0,
                    )
                ],
            ),
            Node(
                package="cartographer_ros",
                executable="cartographer_node",
                condition=mapping,
                arguments=[
                    "-configuration_directory",
                    str(config),
                    "-configuration_basename",
                    "cartographer_2d.lua",
                ],
            ),
            Node(
                package="cartographer_ros",
                executable="cartographer_occupancy_grid_node",
                condition=mapping,
                arguments=["-resolution", "0.05", "-publish_period_sec", "0.5"],
            ),
        ]
    )

from pathlib import Path
import json
import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from nav2_common.launch import RewrittenYaml


def build(context):
    share = Path(get_package_share_directory("autowheel_nav2"))
    filename = LaunchConfiguration("map").perform(context)
    if not filename or not Path(filename).is_file():
        raise RuntimeError("Choose an existing occupancy map")
    footprint = json.dumps(yaml.safe_load(LaunchConfiguration("footprint").perform(context)))
    params = RewrittenYaml(
        source_file=str(share / "config/nav2.yaml"),
        root_key="",
        param_rewrites={"yaml_filename": filename, "footprint": footprint},
        convert_types=True,
    )
    nodes = []
    names = []
    for pkg, exe, name in [
        ("map_server", "map_server", "map_server"),
        ("amcl", "amcl", "amcl"),
        ("controller", "controller_server", "controller_server"),
        ("planner", "planner_server", "planner_server"),
        ("behaviors", "behavior_server", "behavior_server"),
        ("velocity_smoother", "velocity_smoother", "velocity_smoother"),
        ("bt_navigator", "bt_navigator", "bt_navigator"),
    ]:
        rules = [("cmd_vel", "/aw/nav_raw"), ("cmd_vel_smoothed", "/cmd_vel_nav")]
        nodes.append(
            Node(
                package="nav2_" + pkg,
                executable=exe,
                name=name,
                parameters=[params],
                remappings=rules,
            )
        )
        names.append(name)
    nodes.append(
        Node(
            package="nav2_lifecycle_manager",
            executable="lifecycle_manager",
            name="lifecycle_manager_aw",
            parameters=[dict(autostart=True, node_names=names)],
        )
    )
    return nodes


def generate_launch_description():
    return LaunchDescription(
        [
            DeclareLaunchArgument("map"),
            DeclareLaunchArgument("footprint"),
            OpaqueFunction(function=build),
        ]
    )

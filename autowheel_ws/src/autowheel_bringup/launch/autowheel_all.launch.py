"""One application at a time. Demo, observation, mapping and localization are exclusive."""

import json
from pathlib import Path
import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def share(name):
    return Path(get_package_share_directory("autowheel_" + name))


def build(context):
    def get(k):
        return LaunchConfiguration(k).perform(context)

    profile = get("profile")
    if profile not in ("demo", "bench", "mapping", "navigation"):
        raise ValueError("Choose demo, bench, mapping or navigation")
    demo = profile == "demo"
    if get("topology") not in ("dual", "tca"):
        raise ValueError("Use dual or tca")
    if demo and get("devices") != "none":
        raise ValueError("Demo cannot access hardware")
    if get("devices") not in ("all", "none", "laser"):
        raise ValueError("Use none, all or laser")
    cal = get("calibration")
    cfg = yaml.safe_load(Path(cal).read_text())
    if not demo and not cfg.get("measured"):
        print(
            "Bench estimates only. Survey mount positions, footprint and ground distances before evaluation.",
            flush=True,
        )
    actions = []

    def node(package, exe, **params):
        actions.append(
            Node(
                package="autowheel_" + package,
                executable=exe,
                output="screen",
                parameters=[params] if params else [],
            )
        )

    def include(package, filename, **kwargs):
        src = PythonLaunchDescriptionSource(str(share(package) / "launch" / filename))
        actions.append(IncludeLaunchDescription(src, launch_arguments=kwargs.items()))

    node("bringup", "static_frames", calibration=cal)
    if demo:
        node("bringup", "demo_scene")
    else:
        if get("devices") in ("all", "laser"):
            actions.append(
                Node(
                    package="sllidar_ros2",
                    executable="sllidar_node",
                    output="screen",
                    parameters=[
                        dict(
                            channel_type="serial",
                            serial_port=get("lidar"),
                            serial_baudrate=460800,
                            frame_id="lidar_link",
                            inverted=False,
                            angle_compensate=True,
                            scan_mode="Standard",
                        )
                    ],
                )
            )
        if get("devices") == "all":
            node("bringup", "usb_camera", device=get("camera"), fps=30)
            node(
                "bringup",
                "tof_reader",
                topology=get("topology"),
                channels=cfg.get("channels", [0, 1]),
                mux_address=cfg.get("mux_address", 112),
            )
        node("safety", "vision_safety_node", model=get("model"))
    node("bringup", "scan_guard", yaw_deg=float(cfg["frames"]["lidar_link"][4]))
    node("safety", "tof_cliff_node", baseline_m=cfg["baseline_m"], threshold_m=cfg["threshold_m"])
    node("safety", "safety_mux_node")
    node("chassis", "chassis_driver_node", backend="mock", track_m=cfg["track_m"])
    if profile in ("mapping", "navigation"):
        include("slam", "laser.launch.py", mapping="true" if profile == "mapping" else "false")
    if profile == "navigation":
        if get("map") != str(share("nav2") / "maps/hkuspace_10f_map.yaml") and get(
            "stations"
        ) == str(share("nav2") / "config/stations.yaml"):
            raise ValueError("Provide stations for the chosen map, separate from campus examples")
        include(
            "nav2", "navigation.launch.py", map=get("map"), footprint=json.dumps(cfg["footprint"])
        )
    if demo or profile == "navigation":
        node("nav2", "stations_node", demo=demo, stations=get("stations"), map_file=get("map"))
    node("webui", "led_strip_node")
    if get("record") == "true":
        node("webui", "logger_node", profile=profile)
    node("webui", "web_server", profile=profile, port=int(get("port")), lan=get("lan") == "true")
    return actions


def generate_launch_description():
    defaults = dict(
        profile="demo",
        devices="none",
        camera="/dev/video0",
        lidar="/dev/aw-c1",
        topology="dual",
        port="8080",
        lan="false",
        record="true",
        calibration=str(share("bringup") / "config/bench.yaml"),
        map=str(share("nav2") / "maps/hkuspace_10f_map.yaml"),
        stations=str(share("nav2") / "config/stations.yaml"),
        model=str(share("bringup") / "config/aw-person-320.onnx"),
    )
    return LaunchDescription(
        [DeclareLaunchArgument(k, default_value=v) for k, v in defaults.items()]
        + [OpaqueFunction(function=build)]
    )

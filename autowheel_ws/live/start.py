"""Independent, read-only live profile. No demo scene, velocity input, or physical drivetrain."""
from pathlib import Path
import sys

from launch import LaunchDescription, LaunchService
from launch.actions import ExecuteProcess, IncludeLaunchDescription, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import yaml


SHARE = Path("/aw/install/share")
CFG = SHARE / "autowheel_bringup/config"
HERE = Path(__file__).resolve().parent


def graph(mode, serial, camera, topology):
    settings = Path("/work/config/live.yaml")
    if not settings.is_file():
        settings = HERE / "stationary.yaml"
    cfg = yaml.safe_load(settings.read_text())
    actions = []

    def node(pkg, executable, **options):
        return Node(package=pkg, executable=executable, output="screen",
                    parameters=[options] if options else [])

    actions.append(node("autowheel_bringup", "static_frames", calibration=str(settings)))
    if serial != "-":
        actions.append(node("sllidar_ros2", "sllidar_node", channel_type="serial",
                            serial_port=serial, serial_baudrate=460800, frame_id="lidar_link",
                            scan_mode="Standard", inverted=False, angle_compensate=True))
        actions.append(node("autowheel_bringup", "scan_guard",
                            yaw_deg=float(cfg["frames"]["lidar_link"][4])))
        if mode == "map":
            slam = SHARE / "autowheel_slam/launch/laser.launch.py"
            actions.append(TimerAction(period=2.0, actions=[
                IncludeLaunchDescription(PythonLaunchDescriptionSource(str(slam)),
                                         launch_arguments={"mapping": "true"}.items())]))
    if camera != "-":
        # Open the camera immediately, before an idle UVC device can suspend.
        actions.insert(0, Node(package="autowheel_bringup", executable="usb_camera",
                               output="screen", respawn=True, respawn_delay=4.0,
                               parameters=[dict(device=camera, fps=30)]))
        actions.append(node("autowheel_safety", "vision_safety_node",
                            model=str(CFG / "aw-person-320.onnx")))
    if topology == "dual":
        for side in ("left", "right"):
            actions.append(ExecuteProcess(cmd=[sys.executable, "-u", str(HERE / "tof_side.py"), side],
                                          name="vl53l1x_" + side, output="screen"))
    elif topology == "tca":
        actions.append(node("autowheel_bringup", "tof_reader", topology=topology,
                            channels=cfg["channels"], mux_address=int(cfg["mux_address"])))
    actions.extend([
        node("autowheel_safety", "tof_cliff_node", baseline_m=cfg["baseline_m"],
             threshold_m=float(cfg["threshold_m"])),
        node("autowheel_safety", "safety_mux_node"),
        node("autowheel_chassis", "chassis_driver_node", backend="mock", track_m=float(cfg["track_m"])),
        node("autowheel_webui", "led_strip_node"),
        ExecuteProcess(cmd=[sys.executable, "-u", str(HERE / "monitor.py"), mode, topology],
                       output="screen")
    ])
    return LaunchDescription(actions)


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        import monitor
        import tof_side
        for mode in ("map", "observe"):
            for wiring in ("off", "tca", "dual"):
                graph(mode, "/dev/ttyUSB0", "/dev/video0", wiring)
        assert (CFG / "aw-person-320.onnx").is_file()
        print("Live monitor imports, model and launch descriptions OK. No hardware opened.")
    else:
        service = LaunchService(argv=[])
        service.include_launch_description(graph(*sys.argv[1:]))
        sys.exit(service.run())

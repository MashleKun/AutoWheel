"""Run under WSL after sourcing Humble. Local synthetic inputs, mock wheels only."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

os.environ.update(ROS_LOCALHOST_ONLY="1", ROS_DOMAIN_ID="105")
src = Path(__file__).resolve().parents[2] / "src"
os.environ["PYTHONPATH"] = os.pathsep.join(
    [str(p) for p in src.glob("autowheel_*")] + [os.getenv("PYTHONPATH", "")]
)
import rclpy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan, Range
from std_msgs.msg import Bool, Float32, String


def main():
    path = "/bench_" + uuid.uuid4().hex
    topics = [
        "/scan", "/aw/scan_ok", "/tof/cliff_left", "/tof/cliff_right",
        "/cliff_estop", "/aw/ground", "/vision_speed_scale", "/aw/heartbeat",
        "/aw/control", "/aw/status", "/cmd_vel_web", "/cmd_vel_nav",
        "/cmd_vel_safe", "/aw/wheels", "/status_led_color",
    ]
    args = ["--ros-args"]
    for topic in topics:
        args.extend(["-r", topic + ":=" + path + topic])
    rclpy.init(args=args)
    node = rclpy.create_node("test_dropouts")
    processes = {}
    state = {}
    wheels = []
    publish = {}
    for topic, kind in [
        ("/scan", LaserScan), ("/vision_speed_scale", Float32),
        ("/tof/cliff_left", Range), ("/tof/cliff_right", Range),
        ("/aw/heartbeat", Bool), ("/aw/control", String), ("/cmd_vel_web", Twist),
    ]:
        pub = node.create_publisher(kind, topic, 1)
        if pub.topic_name != path + topic:
            raise RuntimeError("Isolation failed")
        publish[topic] = pub.publish
    def capture(key, msg):
        state[key] = json.loads(msg.data)
        if key == "wheels":
            wheels.append((time.monotonic(), state[key]))

    for key in ("ground", "status", "wheels"):
        node.create_subscription(
            String, "/aw/" + key, lambda m, k=key: capture(k, m), 1
        )

    def run(seconds, fault="", control="", moving=False):
        start = time.monotonic()
        while time.monotonic() - start < seconds:
            for name, proc in processes.items():
                if proc.poll() is not None:
                    raise RuntimeError(name + " unexpectedly stopped")
            stamp = node.get_clock().now().to_msg()
            for side in ("left", "right"):
                if fault != side:
                    d = 0.85 if fault == "drop_" + side else 0.56
                    if fault == "invalid_" + side:
                        d = float("nan")
                    msg = Range(min_range=0.04, max_range=4.0, range=d)
                    msg.header.stamp = stamp
                    publish["/tof/cliff_" + side](msg)
            if fault != "scan":
                msg = LaserScan(angle_min=-0.2, angle_increment=0.05,
                                range_min=0.15, range_max=12.0, ranges=[2.0] * 9)
                msg.header.stamp = stamp
                msg.header.frame_id = "lidar_link"
                publish["/scan"](msg)
            if fault != "vision":
                publish["/vision_speed_scale"](Float32(data=1.0))
            if fault != "heartbeat":
                publish["/aw/heartbeat"](Bool(data=True))
            if control:
                publish["/aw/control"](String(data=control))
            if moving:
                cmd = Twist()
                cmd.linear.x = 0.2
                cmd.angular.z = 0.1
                publish["/cmd_vel_web"](cmd)
            end = time.monotonic() + 0.025
            while time.monotonic() < end:
                rclpy.spin_once(node, timeout_sec=0.004)

    def require(value, detail):
        if not value:
            raise AssertionError(f"{detail}: {state}")

    def at_rest(row):
        return (row["backend"] == "mock" and not row["relay"]
                and row["left"] == row["right"] == 0.0)

    def report(fault, reason, start):
        # Wall time from synthetic fault injection to observing the first zero
        # wheel sample. Includes ROS scheduling, never mechanical brake time.
        first = next((t for t, row in wheels if t >= start and at_rest(row)), None)
        require(first is not None, "No zero wheel feedback")
        require(all(at_rest(row) for t, row in wheels if t >= first), "Unexpected motion")
        print(json.dumps(dict(fault=fault, reason=reason, backend="mock",
                              first_zero_ms=round((first - start) * 1000, 1),
                              latched=state["status"]["latched"] if fault != "mux" else None)),
              flush=True)

    def drive():
        run(0.25, control="reset")
        run(0.35, control="web", moving=True)
        require(state["wheels"]["left"] > 0 and state["wheels"]["right"] > 0,
                "No initial mock motion")

    try:
        for name in ("autowheel_bringup.scan", "autowheel_safety.cliff",
                     "autowheel_safety.mux", "autowheel_chassis.driver"):
            processes[name] = subprocess.Popen(
                [sys.executable, "-B", "-c", f"from {name} import main; main()", *args],
                stdout=subprocess.DEVNULL,
            )
        for _ in range(40):
            run(0.25)
            if (len(state) == 3 and state["status"]["can_reset"] and at_rest(state["wheels"])):
                break
        require(len(state) == 3 and at_rest(state["wheels"]), "Missing ROS feedback")
        for fault, reason in [
            ("left", "cliff"), ("right", "cliff"), ("drop_left", "cliff"),
            ("invalid_right", "cliff"), ("scan", "scan_lost"),
            ("vision", "vision_lost"), ("heartbeat", "link_lost"),
        ]:
            drive()
            start = time.monotonic()
            run(1.0, fault=fault, moving=True)
            require(state["status"]["reason"] == reason and state["status"]["latched"]
                    and at_rest(state["wheels"]), fault)
            if reason == "cliff":
                cause = {"left": "tof_left_lost", "right": "tof_right_lost",
                         "invalid_right": "tof_right_invalid"}.get(fault, fault)
                require(state["ground"]["fault"] == cause, cause)
            recovery = time.monotonic()
            run(0.35, moving=True)
            require(state["status"]["latched"] and state["status"]["can_reset"]
                    and wheels[-1][0] > recovery and at_rest(state["wheels"]), "Unexpected restart")
            report(fault, reason, start)
        drive()
        mux = processes.pop("autowheel_safety.mux")
        start = time.monotonic()
        mux.kill()
        mux.wait(timeout=3)
        run(0.6)
        require(at_rest(state["wheels"]) and state["wheels"]["watchdog"], "Watchdog")
        report("mux", "watchdog", start)
    finally:
        for proc in processes.values():
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
        for proc in processes.values():
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()

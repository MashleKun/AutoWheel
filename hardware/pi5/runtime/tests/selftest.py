#!/usr/bin/env python3
"""No physical devices, disk recordings, wheel driver or external network."""
import os
import platform
import socket
from pathlib import Path
import sys
import time
import subprocess
from ament_index_python.packages import get_package_prefix
import rclpy
from sensor_msgs.msg import Range
import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sensors'))
import camera
import tof


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class FakeAdapter:
    def __init__(self):
        self.regs = bytearray(65536)
        self.regs[0x10F:0x112] = b"\xea\xcc\x10"
        self.regs[0x89] = 9
        self.regs[0x96:0x98] = (565).to_bytes(2, "big")
        self.pos = None

    def i2c_rdwr(self, msg):
        import ctypes
        require(msg.addr == 0x29, "Unexpected sensor address")
        if msg.flags & 1:
            require(self.pos is not None, "Register not selected")
            data = bytes(self.regs[self.pos:self.pos + msg.len])
            require(len(data) == msg.len, "Register read overflow")
            ctypes.memmove(msg.buf, data, len(data))
        else:
            buf = bytes(msg)
            require(len(buf) >= 2, "Missing register address")
            self.pos = int.from_bytes(buf[:2], "big")
            self.regs[self.pos:self.pos + len(buf) - 2] = buf[2:]
            self.regs[0x31] = 1  # Simulated data-ready pin, active high


def image_listener(topic):
    from sensor_msgs.msg import Image
    rclpy.init(args=[])
    node = rclpy.create_node("aw_mock_image_sink")
    received = []
    try:
        sub = node.create_subscription(Image, topic, received.append, 1)
        end = time.monotonic() + 12
        while not received and time.monotonic() < end:
            rclpy.spin_once(node, timeout_sec=.1)
        require(received and received[0].encoding == "bgr8" and
                len(received[0].data) == 921600 and received[0].data[-1] == 39,
                "Image transfer across ROS processes")
        node.destroy_subscription(sub)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


def image_pair(node, img):
    from sensor_msgs.msg import Image
    topic = "/aw_test/frame_" + os.urandom(6).hex()
    pub = node.create_publisher(Image, topic, 1)
    img.data[-1] = 39
    child = subprocess.Popen([sys.executable, __file__, "--listen", topic])
    try:
        end = time.monotonic() + 27
        while child.poll() is None and time.monotonic() < end:
            if pub.get_subscription_count():
                pub.publish(img)
            rclpy.spin_once(node, timeout_sec=.12)
        require(child.poll() == 0, "Fast DDS shared memory failed")
        print("PASS  ROS 2 image transfer between processes (921600 bytes)")
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()
        node.destroy_publisher(pub)


def main():
    require(platform.machine() == "aarch64", "Run on arm64")
    require(os.getenv("ROS_DISTRO") == "humble" and
            os.getenv("FASTRTPS_DEFAULT_PROFILES_FILE") == "/aw/runtime/shm.xml" and
            {name for _, name in socket.if_nameindex()} == {"lo"}, "Expected isolated ROS 2 Humble")
    print("ARM64 / ROS 2 Humble / shared memory / domain", os.getenv("ROS_DOMAIN_ID"))
    from autowheel_bringup.tof import Port
    from autowheel_safety.policy import Ground, Arbitration
    from autowheel_chassis.driver import Driver, MockChassisBackend
    from autowheel_webui.server import make_app
    from autowheel_nav2.stations import Stations
    from nav2_common.launch import RewrittenYaml
    from nav2_msgs.action import NavigateToPose
    from unittest.mock import Mock, call
    bus = Mock()
    Port(bus, 0).select()
    Port(bus, 1).select()
    Port(bus, 1).close()
    require(bus.write_byte.call_args_list == [call(112, 1), call(112, 2), call(112, 0)], "TCA")
    require(make_app(None) and Ground().reason(0) and Arbitration().step(0)["v"] == 0, "Cold start")
    driver = Driver(MockChassisBackend())
    driver.receive(.4, .3, 0.)
    require(driver.step(.299)["v"] == .4 and driver.step(.300)["watchdog"], "Watchdog")
    print("PASS  Dashboard imports, Nav2, TCA channels, missing ToF, 300 ms mock watchdog")
    for pkg, cmd in (("rf2o_laser_odometry", "rf2o_laser_odometry_node"),
                     ("sllidar_ros2", "sllidar_node")):
        exe = Path(get_package_prefix(pkg)) / "lib" / pkg / cmd
        require(os.access(exe, os.X_OK), str(exe))
        result = subprocess.run(["/lib/ld-linux-aarch64.so.1", "--list", str(exe)],
                                capture_output=True, text=True, timeout=12)
        require(result.returncode == 0 and "not found" not in result.stdout, result.stderr)
        print("PASS  ARM64 executable and linked libraries", pkg)

    mock = FakeAdapter()
    sensor = tof.adafruit_vl53l1x.VL53L1X(tof.Bus(mock))
    sensor.start_ranging()
    require(sensor.data_ready, "ToF not ready")
    cm = sensor.distance
    sensor.clear_interrupt()
    mock.regs[0x89] = 0
    require(sensor.distance is None, "ToF bad status")
    sensor.stop_ranging()
    require(mock.regs[0x87] == 0, "ToF stop")
    rclpy.init(args=[])
    node = rclpy.create_node("aw_offline_test")
    try:
        stamp = node.get_clock().now().to_msg()
        msg = tof.sample("left", cm, stamp)
        require(abs(msg.range - .565) < .0001 and tof.sample("right", None, stamp) is None,
                "Range units or invalid samples")
        print("PASS  VL53L1X driver init, range, invalid status and stop (mock)")
        received = []
        pub = node.create_publisher(Range, "/aw_test/loopback", 1)
        sub = node.create_subscription(Range, "/aw_test/loopback", received.append, 1)
        end = time.monotonic() + 8
        while not received and time.monotonic() < end:
            pub.publish(msg)
            rclpy.spin_once(node, timeout_sec=.1)
        require(received and abs(received[0].range - .565) < .001, "DDS loopback")
        node.destroy_subscription(sub)
        print("PASS  ROS 2 local publish / subscribe")
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        img = camera.encode(frame, stamp)
        require(img.step == 1920 and len(img.data) == 921600, "Image encoding")
        image_pair(node, img)
        cv2.setNumThreads(2)
        net = cv2.dnn.readNetFromONNX(camera.MODEL)
        hud, count = camera.people(net, frame)
        require(hud.shape == frame.shape and isinstance(count, int), "ONNX")
        print("PASS  BGR8 + OpenCV", cv2.__version__, "+ YOLO11n 320 ONNX (synthetic image)")
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    print("PASS  Software only. No hardware opened. Use aw devices to list hardware.")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--listen":
        image_listener(sys.argv[2])
    else:
        main()

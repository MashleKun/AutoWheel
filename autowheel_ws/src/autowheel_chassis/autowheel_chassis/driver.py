"""Virtual sink only. No relay control and no motor or voltage output."""

import json
import math
import time
from typing import Protocol


class Backend(Protocol):
    def write(self, v: float, w: float, watchdog: bool) -> dict: ...


class MockChassisBackend:
    def __init__(self, track=0.56):
        if not 0.2 < track < 1.5:
            raise ValueError("Check track in metres")
        self.track = track

    def write(self, v, w, watchdog):
        return dict(
            backend="mock",
            v=v,
            w=w,
            left=v - w * self.track / 2,
            right=v + w * self.track / 2,
            watchdog=watchdog,
            relay=False,
        )


class Driver:
    def __init__(self, backend: Backend):
        self.backend = backend
        self.sample = None

    def receive(self, v, w, now):
        self.sample = (
            (v, w, now)
            if math.isfinite(v) and math.isfinite(w) and abs(v) <= 0.5 and abs(w) <= 0.85
            else None
        )

    def step(self, now):
        if self.sample is None or not 0 <= now - self.sample[2] < 0.30:
            self.sample = None
            return self.backend.write(0.0, 0.0, True)
        return self.backend.write(*self.sample[:2], False)


def main():
    import rclpy
    from rclpy.node import Node
    from rclpy.clock import Clock, ClockType
    from geometry_msgs.msg import Twist
    from std_msgs.msg import String

    rclpy.init()
    node = Node("chassis_driver_node")
    if node.declare_parameter("backend", "mock").value != "mock":
        raise RuntimeError("Only mock is implemented")
    driver = Driver(MockChassisBackend(node.declare_parameter("track_m", 0.56).value))
    pub = node.create_publisher(String, "/aw/wheels", 1)
    node.create_subscription(
        Twist,
        "/cmd_vel_safe",
        lambda m: driver.receive(m.linear.x, m.angular.z, time.monotonic()),
        1,
    )
    last = None

    def tick():
        nonlocal last
        row = driver.step(time.monotonic())
        pub.publish(String(data=json.dumps(row)))
        summary = (round(row["left"], 2), round(row["right"], 2), row["watchdog"])
        if summary != last:
            node.get_logger().info(
                "MOCK L %.2f R %.2f m/s | timeout %s" % summary, throttle_duration_sec=0.4
            )
            last = summary

    node.create_timer(0.02, tick, clock=Clock(clock_type=ClockType.STEADY_TIME))
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        driver.backend.write(0.0, 0.0, True)
        node.destroy_node()
        rclpy.try_shutdown()

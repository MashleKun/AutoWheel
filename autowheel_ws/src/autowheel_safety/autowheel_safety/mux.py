"""Only publisher of /cmd_vel_safe. Never opens GPIO or any traction interface."""

import json
from time import monotonic
import rclpy
from rclpy.node import Node
from rclpy.clock import Clock, ClockType
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, Float32, String, UInt32
from .policy import Arbitration


class Mux(Node):
    def __init__(self):
        super().__init__("safety_mux_node")
        self.gate = Arbitration()
        self.out = self.create_publisher(Twist, "/cmd_vel_safe", 1)
        self.status = self.create_publisher(String, "/aw/status", 1)
        self.color = self.create_publisher(UInt32, "/status_led_color", 1)
        for key, kind, topic in [
            ("cliff", Bool, "/cliff_estop"),
            ("scan", Bool, "/aw/scan_ok"),
            ("vision", Float32, "/vision_speed_scale"),
            ("heartbeat", Bool, "/aw/heartbeat"),
        ]:
            self.create_subscription(kind, topic, lambda m, k=key: self.feedback(k, m.data), 1)
        for source in ("web", "nav"):
            self.create_subscription(
                Twist,
                "/cmd_vel_" + source,
                lambda t, s=source: self.gate.command(s, t.linear.x, t.angular.z, monotonic()),
                1,
            )
        self.create_subscription(String, "/aw/control", self.control, 10)
        self.create_timer(0.04, self.tick, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def feedback(self, key, value):
        if key == "heartbeat" and not value:
            self.gate.trip("link_lost")
        else:
            self.gate.sense(key, value, monotonic())
        if self.gate.latch:
            self.out.publish(Twist())

    def control(self, m):
        self.gate.request(m.data, monotonic())
        self.tick()

    def tick(self):
        status = self.gate.step(monotonic())
        msg = Twist()
        msg.linear.x, msg.angular.z = float(status["v"]), float(status["w"])
        self.out.publish(msg)
        self.status.publish(String(data=json.dumps(status, allow_nan=False)))
        self.color.publish(
            UInt32(data={"stop": 0xFF2222, "slow": 0xFFAA00}.get(status["state"], 0x00FF88))
        )


def main():
    rclpy.init()
    node = Mux()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if rclpy.ok():
            node.out.publish(Twist())
        node.destroy_node()
        rclpy.try_shutdown()

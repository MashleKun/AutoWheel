import json
import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Range
from std_msgs.msg import Bool, String
from .policy import Ground


class Cliff(Node):
    def __init__(self):
        super().__init__("tof_cliff_node")
        self.ground = Ground(
            tuple(self.declare_parameter("baseline_m", [0.56, 0.56]).value),
            self.declare_parameter("threshold_m", 0.12).value,
        )
        if (
            len(self.ground.baseline) != 2
            or not all(0.04 <= d <= 4 for d in self.ground.baseline)
            or not 0 < self.ground.threshold < 1
        ):
            raise ValueError("Invalid ToF calibration")
        self.stop = self.create_publisher(Bool, "/cliff_estop", 1)
        self.info = self.create_publisher(String, "/aw/ground", 1)
        for side in ("left", "right"):
            self.create_subscription(
                Range,
                "/tof/cliff_" + side,
                lambda m, s=side: self.read(s, m),
                qos_profile_sensor_data,
            )
        self.create_timer(0.05, self.tick)

    def read(self, side, m):
        age = (
            self.get_clock().now().nanoseconds * 1e-9
            - m.header.stamp.sec
            - m.header.stamp.nanosec * 1e-9
        )
        d = m.range if -0.05 <= age < 0.30 and m.min_range <= m.range <= m.max_range else 0.0
        self.ground.update(side, d, time.monotonic())
        if self.ground.reason(time.monotonic()):
            self.tick()

    def tick(self):
        now = time.monotonic()
        fault = self.ground.reason(now)
        self.stop.publish(Bool(data=bool(fault)))
        data = {
            s: round(d, 3) if now - t < 0.30 and 0.04 <= d <= 4 else None
            for s, (d, t) in self.ground.data.items()
        }
        self.info.publish(String(data=json.dumps(dict(data, fault=fault))))


def main():
    rclpy.init()
    node = Cliff()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

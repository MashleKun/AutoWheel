import math
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool


def main():
    rclpy.init()
    node = rclpy.create_node("scan_guard")
    ok = node.create_publisher(Bool, "/aw/scan_ok", 1)
    yaw = math.radians(node.declare_parameter("yaw_deg", 0.0).value)

    def scan(m):
        age = (
            node.get_clock().now().nanoseconds * 1e-9
            - m.header.stamp.sec
            - m.header.stamp.nanosec * 1e-9
        )
        front = [
            d
            for i, d in enumerate(m.ranges)
            if math.isfinite(d)
            and m.range_min <= d <= m.range_max
            and math.cos(yaw + m.angle_min + i * m.angle_increment) > 0.866
        ]
        valid = (
            m.header.frame_id == "lidar_link"
            and -0.05 <= age < 0.4
            and len(front) >= 5
            and min(front) > 0.4
        )
        ok.publish(Bool(data=valid))

    node.create_subscription(LaserScan, "/scan", scan, qos_profile_sensor_data)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

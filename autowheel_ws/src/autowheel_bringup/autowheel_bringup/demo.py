"""Synthetic signals for the virtual dashboard, never loaded in a hardware profile."""

import math
import rclpy
from sensor_msgs.msg import Range, LaserScan
from std_msgs.msg import String, Float32


def main():
    rclpy.init()
    node = rclpy.create_node("demo_scene")
    scene = "clear"

    def set_scene(m):
        nonlocal scene
        if m.data in ("clear", "person", "stairs", "drop", "lost", "obstacle"):
            scene = m.data

    node.create_subscription(String, "/aw/scene", set_scene, 5)
    eyes = node.create_publisher(Float32, "/vision_speed_scale", 1)
    side = [node.create_publisher(Range, "/tof/cliff_" + k, 1) for k in ("left", "right")]
    scan = node.create_publisher(LaserScan, "/scan", 1)

    def tick():
        t = node.get_clock().now().to_msg()
        eyes.publish(Float32(data={"stairs": 0.0, "person": 0.5}.get(scene, 1.0)))
        for i, p in enumerate(side):
            if scene == "lost" and i == 1:
                continue
            m = Range(
                min_range=0.04,
                max_range=4.0,
                field_of_view=0.47,
                range=0.85 if i == 0 and scene == "drop" else 0.56,
            )
            m.header.stamp = t
            m.header.frame_id = ("tof_left_link", "tof_right_link")[i]
            p.publish(m)
        step = math.pi / 180
        laser = LaserScan(
            angle_min=-math.pi,
            angle_max=math.pi - step,
            angle_increment=step,
            scan_time=0.1,
            range_min=0.15,
            range_max=12.0,
        )
        laser.header.stamp = t
        laser.header.frame_id = "lidar_link"
        laser.ranges = [
            0.22 if abs(i - 180) < 5 and scene == "obstacle" else 2.5 for i in range(360)
        ]
        scan.publish(laser)

    node.create_timer(0.1, tick)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

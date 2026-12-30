"""Isolated smoke fixture, no simulated odometry or motor commands."""

import math, time, os, sys

assert os.environ.get("ROS_DOMAIN_ID") in ("103", "104")
assert os.environ.get("ROS_LOCALHOST_ONLY") == "1"
import rclpy
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry, OccupancyGrid
from geometry_msgs.msg import PoseWithCovarianceStamped
from std_msgs.msg import String
from rclpy.qos import qos_profile_sensor_data
import json

rclpy.init()
n = rclpy.create_node("room_fixture")
pub = n.create_publisher(LaserScan, "/scan", 10)
initial = n.create_publisher(PoseWithCovarianceStamped, "/initialpose", 2)
result = {}


def count(k):
    def receive(m):
        if k == "wheels" and (json.loads(m.data)["v"] or json.loads(m.data)["w"]):
            raise RuntimeError("missing camera and ToF should force zero")
        result[k] = result.get(k, 0) + 1

    return receive


for topic, t in (
    ("odom", Odometry),
    ("map", OccupancyGrid),
    ("amcl_pose", PoseWithCovarianceStamped),
    ("aw/wheels", String),
):
    n.create_subscription(t, "/" + topic, count(topic.split("/")[-1]), qos_profile_sensor_data)
scan = LaserScan(
    angle_min=-math.pi,
    angle_max=math.pi - math.pi / 360,
    angle_increment=math.pi / 360,
    range_min=0.15,
    range_max=12.0,
    scan_time=0.1,
    time_increment=0.1 / 720,
)
scan.header.frame_id = "lidar_link"
for i in range(720):
    a = -math.pi + math.pi * i / 360
    c, s = math.cos(a), math.sin(a)
    scan.ranges.append(
        min((4 if c > 0 else 3) / max(1e-8, abs(c)), (2 if s > 0 else 3) / max(1e-8, abs(s)))
    )
index = 0


def tick():
    global index
    index += 1
    scan.header.stamp = rclpy.time.Time(
        nanoseconds=n.get_clock().now().nanoseconds - 100000000
    ).to_msg()
    pub.publish(scan)
    if sys.argv[1] == "navigation" and index in (26, 65, 110):
        init = PoseWithCovarianceStamped()
        init.header.frame_id = "map"
        init.header.stamp = n.get_clock().now().to_msg()
        init.pose.pose.position.x = -10.8
        init.pose.pose.position.y = -4.6
        init.pose.pose.orientation.w = 1.0
        for j in (0, 7, 35):
            init.pose.covariance[j] = 0.03
        initial.publish(init)


n.create_timer(0.10, tick)
end = time.monotonic() + 16
while time.monotonic() < end:
    rclpy.spin_once(n, timeout_sec=0.25)
print("ROS", sys.argv[1], result)
assert result.get("odom", 0) > 10 and result.get("wheels", 0) > 10
assert result.get("map" if sys.argv[1] == "mapping" else "amcl_pose", 0) > 0
n.destroy_node()
rclpy.shutdown()

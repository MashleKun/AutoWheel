import math
from pathlib import Path
import yaml
import rclpy
from geometry_msgs.msg import TransformStamped
from tf2_ros.static_transform_broadcaster import StaticTransformBroadcaster


def main():
    rclpy.init()
    node = rclpy.create_node("static_frames")
    data = yaml.safe_load(Path(node.declare_parameter("calibration", "").value).read_text())
    out = StaticTransformBroadcaster(node)
    frames = []
    for name, (x, y, z, pitch, yaw) in data["frames"].items():
        if not all(math.isfinite(n) for n in (x, y, z, pitch, yaw)):
            raise ValueError(name)
        msg = TransformStamped()
        msg.header.stamp = node.get_clock().now().to_msg()
        msg.header.frame_id = "base_link"
        msg.child_frame_id = name
        vec = msg.transform.translation
        vec.x, vec.y, vec.z = float(x), float(y), float(z)
        p, a = math.radians(pitch) / 2, math.radians(yaw) / 2
        q = msg.transform.rotation
        q.x, q.y = -math.sin(a) * math.sin(p), math.cos(a) * math.sin(p)
        q.z, q.w = math.sin(a) * math.cos(p), math.cos(a) * math.cos(p)
        frames.append(msg)
    out.sendTransform(frames)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

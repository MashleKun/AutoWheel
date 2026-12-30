"""Heuristics for bench evaluation. Preserve original capture time for expiry."""

import json
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import Float32, String
from .steps import detect_stairwell_in_trapezoid
from .people import people


def scale_for(boxes, height, stairs):
    if stairs or any(h / height >= 0.70 or (y + h) / height >= 0.90 for x, y, w, h in boxes):
        return 0.0
    return (
        0.5 if any(h / height >= 0.24 or (y + h) / height >= 0.55 for x, y, w, h in boxes) else 1.0
    )


def analyze(frame, net):
    h, w = frame.shape[:2]
    trap = np.int32(
        [[0.27 * w, 0.48 * h], [0.73 * w, 0.48 * h], [0.98 * w, h - 1], [0.02 * w, h - 1]]
    )
    stairs, score, tiers, *_ = detect_stairwell_in_trapezoid(frame, trap)
    hud, boxes = people(net, frame)
    for x, y, u, v in tiers:
        cv2.line(hud, (int(x), int(y)), (int(u), int(v)), (0, 70, 255), 2)
    scale = scale_for(boxes, h, stairs)
    cv2.polylines(hud, [trap], True, (30, 190, 210), 1)
    cv2.putText(
        hud,
        f"x{scale:.1f}  stairs {score:.2f}",
        (10, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (200, 255, 235),
        2,
    )
    return hud, dict(scale=scale, people=len(boxes), stairs=bool(stairs), score=float(score))


class Vision(Node):
    def __init__(self):
        super().__init__("vision_safety_node")
        cv2.setNumThreads(2)
        self.net = cv2.dnn.readNetFromONNX(self.declare_parameter("model", "").value)
        self.scale = self.create_publisher(Float32, "/vision_speed_scale", 1)
        self.info = self.create_publisher(String, "/aw/vision", 1)
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.hud = self.create_publisher(Image, "/vision/hud_image", qos)
        self.create_subscription(Image, "/camera/image_raw", self.read, qos)

    def read(self, msg):
        try:
            if msg.encoding not in ("bgr8", "rgb8", "bgra8", "rgba8"):
                raise ValueError("Unknown camera format")
            t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            if not -0.05 <= self.get_clock().now().nanoseconds * 1e-9 - t < 0.35:
                raise ValueError("Stale camera frame")
            c = 4 if "a" in msg.encoding else 3
            data = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.step)
            bgr = data[:, : msg.width * c].reshape(msg.height, msg.width, c)[:, :, :3]
            if msg.encoding.startswith("rgb"):
                bgr = bgr[:, :, ::-1]
            hud, info = analyze(np.ascontiguousarray(bgr), self.net)
            if self.get_clock().now().nanoseconds * 1e-9 - t > 0.60:
                raise ValueError("Inference expired")
            self.scale.publish(Float32(data=info["scale"]))
            self.info.publish(String(data=json.dumps(info)))
            if self.hud.get_subscription_count():
                out = Image(
                    header=msg.header,
                    height=msg.height,
                    width=msg.width,
                    encoding="bgr8",
                    step=msg.width * 3,
                )
                out.data.frombytes(np.ascontiguousarray(hud).data)
                self.hud.publish(out)
        except Exception as err:
            self.scale.publish(Float32(data=0.0))
            self.get_logger().error(str(err), throttle_duration_sec=2.0)


def main():
    rclpy.init()
    node = Vision()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

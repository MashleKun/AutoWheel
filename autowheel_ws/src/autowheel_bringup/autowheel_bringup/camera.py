#!/usr/bin/env python3
"""Local ROS 2 UVC stream for a stationary bench. No actuators or network fetches."""
import sys
import time
import cv2
import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image


def encode(frame, stamp):
    h, w, c = frame.shape
    if c != 3 or frame.dtype != np.uint8:
        raise ValueError("Expected BGR8 frame")
    msg = Image(height=h, width=w, encoding="bgr8", step=w * c)
    msg.header.stamp = stamp
    msg.header.frame_id = "camera_link"
    # Fill the generated uint8 array directly. Assigning bytes performs one
    # Python validation per pixel component in the Humble message setter.
    msg.data.frombytes(np.ascontiguousarray(frame).data)
    return msg


def main():
    cv2.setNumThreads(2)

    rclpy.init()
    node = rclpy.create_node("aw_usb_camera")
    raw = node.create_publisher(Image, "/camera/image_raw", qos_profile_sensor_data)
    alias = node.create_publisher(Image, "/image_raw", qos_profile_sensor_data)
    device = node.declare_parameter("device", "/dev/video0").value
    fps = node.declare_parameter("fps", 30).value
    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open USB video capture. Check aw devices.")
        for prop, value in [
            (cv2.CAP_PROP_FRAME_WIDTH, 640),
            (cv2.CAP_PROP_FRAME_HEIGHT, 480),
            (cv2.CAP_PROP_FPS, fps),
            (cv2.CAP_PROP_BUFFERSIZE, 1),
        ]:
            cap.set(prop, value)
        count = 0
        mark = time.monotonic()
        while rclpy.ok():
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("Camera stopped producing frames")
            stamp = node.get_clock().now().to_msg()
            image = encode(frame, stamp)
            raw.publish(image)
            if alias.get_subscription_count():
                alias.publish(image)
            count += 1
            elapsed = time.monotonic() - mark
            if elapsed >= 2:
                print(
                    f"{device} {frame.shape[1]}x{frame.shape[0]} {count/elapsed:.1f} fps",
                    " /camera/image_raw",
                )
                mark, count = time.monotonic(), 0
    finally:
        cap.release()
        node.destroy_node()
        rclpy.try_shutdown()

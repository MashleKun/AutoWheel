#!/usr/bin/env python3
"""Local ROS 2 UVC stream for a stationary bench. No actuators or network fetches."""
import sys
import time
import cv2
import numpy as np
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image

MODEL = "/aw/models/aw-person-320.onnx"


def encode(frame, stamp):
    h, w, c = frame.shape
    if c != 3 or frame.dtype != np.uint8:
        raise ValueError("Expected BGR8 frame")
    msg = Image(height=h, width=w, encoding="bgr8", step=w * c)
    msg.header.stamp = stamp
    msg.header.frame_id = "camera_link"
    msg.data = frame.tobytes()
    return msg


def people(net, frame):
    h, w = frame.shape[:2]
    scale = min(320 / h, 320 / w)
    a, b = round(w * scale), round(h * scale)
    x, y = (320 - a) // 2, (320 - b) // 2
    padded = np.full((320, 320, 3), 114, np.uint8)
    padded[y:y+b, x:x+a] = cv2.resize(frame, (a, b))
    net.setInput(cv2.dnn.blobFromImage(padded, 1/255.0, swapRB=True))
    pred = net.forward()
    if pred.shape != (1, 84, 2100) or not np.isfinite(pred).all():
        raise RuntimeError("Unexpected ONNX output")
    boxes, scores = [], []
    for row in pred[0].T[pred[0, 4] >= 0.45]:
        if row[4:].argmax() != 0:
            continue
        cx, cy, bw, bh = row[:4]
        boxes.append([round((cx - x - bw/2) / scale), round((cy - y - bh/2) / scale),
                      round(bw / scale), round(bh / scale)])
        scores.append(float(row[4]))
    ids = np.asarray(cv2.dnn.NMSBoxes(boxes, scores, 0.45, 0.5), dtype=int).ravel()
    hud = frame.copy()
    for i in ids:
        u, v, dx, dy = boxes[i]
        cv2.rectangle(hud, (u, v), (u+dx, v+dy), (0, 185, 255), 2)
        cv2.putText(hud, f"person {scores[i]:.2f}", (max(0, u), max(18, v)),
                    cv2.FONT_HERSHEY_SIMPLEX, .55, (0, 185, 255), 2)
    return hud, len(ids)


def main(mode, device):
    cv2.setNumThreads(2)
    net = cv2.dnn.readNetFromONNX(MODEL) if mode == "person" else None
    rclpy.init(args=[])
    node = rclpy.create_node("aw_usb_camera")
    raw = node.create_publisher(Image, "/camera/image_raw", qos_profile_sensor_data)
    hud = node.create_publisher(Image, "/vision/hud_image", qos_profile_sensor_data) if net else None
    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open USB video capture. Check aw devices.")
        for prop, value in [(cv2.CAP_PROP_FRAME_WIDTH, 640), (cv2.CAP_PROP_FRAME_HEIGHT, 480),
                            (cv2.CAP_PROP_FPS, 15), (cv2.CAP_PROP_BUFFERSIZE, 1)]:
            cap.set(prop, value)
        count = 0
        mark = time.monotonic()
        while rclpy.ok():
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("Camera stopped producing frames")
            stamp = node.get_clock().now().to_msg()
            raw.publish(encode(frame, stamp))
            count += 1
            if net:
                out, n = people(net, frame)
                hud.publish(encode(out, stamp))
            elapsed = time.monotonic() - mark
            if elapsed >= 2:
                print(f"{device} {frame.shape[1]}x{frame.shape[0]} {count/elapsed:.1f} fps",
                      f"people={n}" if net else "", " /camera/image_raw")
                mark, count = time.monotonic(), 0
    finally:
        cap.release()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except KeyboardInterrupt:
        pass

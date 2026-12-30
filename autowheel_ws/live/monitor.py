"""Loopback-only ROS 2 viewer. No commands, file recordings or network dependencies."""
import asyncio
import base64
import json
import math
from collections import defaultdict, deque
from pathlib import Path
import sys
import threading
import time

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image, LaserScan, Range
from std_msgs.msg import Bool, String
from nav_msgs.msg import Odometry, OccupancyGrid
from geometry_msgs.msg import Twist
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
import uvicorn

HERE = Path(__file__).resolve().parent
HOSTS = ("127.0.0.1:18084", "localhost:18084")
LIMITS = {"scan": .45, "raw": .6, "hud": .75, "vision": .7, "guard": .45,
          "left": .35, "right": .35, "odom": 1.2, "grid": 4, "safe": .3}


def finite(value):
    return round(float(value), 3) if math.isfinite(value) else None


def laser(msg):
    values = np.asarray(msg.ranges, dtype=float)
    angles = msg.angle_min + np.arange(len(values)) * msg.angle_increment
    good = np.isfinite(values) & (values > 0) & (values >= msg.range_min) & (values <= msg.range_max)
    forward = values[good & (np.cos(angles) > math.cos(math.pi / 6))]
    xy = np.column_stack((np.cos(angles[good]), np.sin(angles[good]))) * values[good, None]
    return {"points": np.round(xy, 3).tolist(), "bins": len(values),
            "near": finite(forward.min()) if len(forward) else None,
            "frame": msg.header.frame_id}


def encode(pic, suffix):
    ok, encoded = cv2.imencode(suffix, pic, [cv2.IMWRITE_JPEG_QUALITY, 73] if suffix == ".jpg" else [])
    return base64.b64encode(encoded).decode("ascii") if ok else None


def occupancy(msg):
    w, h = msg.info.width, msg.info.height
    if w * h == 0 or len(msg.data) != w * h:
        return None
    grid = np.frombuffer(msg.data, np.int8).reshape(h, w)[::-1]
    img = np.full((h, w, 3), [47, 36, 23], np.uint8)
    img[(grid >= 0) & (grid < 45)] = [108, 92, 61]
    img[(grid >= 45) & (grid < 65)] = [160, 161, 120]
    img[grid >= 65] = [193, 241, 89]
    if max(w, h) > 1000:
        scale = 1000 / max(w, h)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return {"png": encode(img, ".png"), "w": w, "h": h, "res": round(msg.info.resolution, 4),
            "known": int((grid >= 0).sum())}


class Streams(Node):
    def __init__(self):
        super().__init__("aw_live_monitor")
        self.lock = threading.Lock()
        self.events = defaultdict(lambda: deque(maxlen=100))
        self.counts = defaultdict(int)
        self.latest = {}
        self.viewers = 0
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        def listen(kind, topic, key, fn):
            def update(m):
                stamp = time.monotonic()
                if hasattr(m, "header") and key != "grid":
                    ts = m.header.stamp
                    age = (self.get_clock().now().nanoseconds - ts.sec * 10**9 - ts.nanosec) / 1e9
                    if age > LIMITS.get(key, 1.0) or age < -.1:
                        return
                try:
                    data = fn(m)
                except (ValueError, TypeError, IndexError, cv2.error):
                    return
                with self.lock:
                    self.latest[key] = data
                    self.counts[key] += 1
                    self.events[key].append(stamp)
            self.create_subscription(kind, topic, update, qos)
        listen(LaserScan, "/scan", "scan", laser)
        listen(Image, "/camera/image_raw", "raw", lambda m: [m.width, m.height])
        listen(Image, "/vision/hud_image", "hud", self.frame)
        listen(OccupancyGrid, "/map", "grid", occupancy)
        listen(Odometry, "/odom", "odom", lambda m: [
            finite(m.pose.pose.position.x), finite(m.pose.pose.position.y),
            finite(2 * math.atan2(m.pose.pose.orientation.z, m.pose.pose.orientation.w))])
        listen(Bool, "/aw/scan_ok", "guard", lambda m: m.data)
        listen(Bool, "/cliff_estop", "cliff", lambda m: m.data)
        listen(Range, "/tof/cliff_left", "left", lambda m: finite(m.range))
        listen(Range, "/tof/cliff_right", "right", lambda m: finite(m.range))
        listen(Twist, "/cmd_vel_safe", "safe", lambda m: [finite(m.linear.x), finite(m.angular.z)])
        for name in ("status", "wheels", "vision"):
            listen(String, "/aw/" + name, name, lambda m: json.loads(m.data))

    def frame(self, m):
        if self.viewers == 0 or m.encoding != "bgr8":
            return None
        arr = np.frombuffer(m.data, np.uint8).reshape(m.height, m.step)
        return encode(arr[:, :m.width*3].reshape(m.height, m.width, 3), ".jpg")

    def snapshot(self, seen, preview):
        now = time.monotonic()
        state = dict(hz={}, count={}, ages={}, mode=sys.argv[1], tof=sys.argv[2])
        with self.lock:
            for key, samples in self.events.items():
                if not samples:
                    continue
                age = now - samples[-1]
                state["count"][key] = self.counts[key]
                state["ages"][key] = round(age, 3)
                if age > LIMITS.get(key, .8):
                    continue
                times = [t for t in samples if now - t < 3.0]
                state["hz"][key] = round((len(times)-1) / max(.001, times[-1]-times[0]), 1) if len(times)>1 else 0
                if key in ("hud", "grid"):
                    if not preview or seen.get(key) == self.counts[key]:
                        continue
                    seen[key] = self.counts[key]
                state[key] = self.latest.get(key)
        return state


def build_app(node):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/")
    async def index():
        return FileResponse(HERE / "index.html", headers={
            "Cache-Control":"no-store", "X-Frame-Options":"DENY", "Referrer-Policy":"no-referrer",
            "Content-Security-Policy": "default-src 'self'; connect-src 'self' ws://127.0.0.1:18084 ws://localhost:18084; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'"})

    @app.websocket("/ws")
    async def socket(ws: WebSocket):
        host = ws.headers.get("host")
        if host not in HOSTS or ws.headers.get("origin") != "http://" + host:
            await ws.close()
            return
        preview = ws.query_params.get("preview") == "1"
        await ws.accept()
        if preview:
            node.viewers += 1
        seen = {}
        try:
            while True:
                data = node.snapshot(seen, preview)
                await asyncio.wait_for(ws.send_text(json.dumps(data, allow_nan=False,
                                                              separators=(",", ":"))), 1.5)
                await asyncio.sleep(.115 if preview else .25)
        except (OSError, RuntimeError, asyncio.TimeoutError, ValueError, WebSocketDisconnect):
            pass
        finally:
            if preview:
                node.viewers -= 1
                if not node.viewers:
                    with node.lock:
                        node.latest.pop("hud", None)

    return app


if __name__ == "__main__":
    cv2.setNumThreads(1)
    rclpy.init(args=[])
    bridge = Streams()
    thread = threading.Thread(target=rclpy.spin, args=(bridge,), daemon=True)
    thread.start()
    try:
        uvicorn.run(build_app(bridge), host="127.0.0.1", port=18084, access_log=False)
    finally:
        rclpy.try_shutdown()
        thread.join(2)
        bridge.destroy_node()

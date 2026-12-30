"""One control lease. Fail closed when this browser loses its connection."""

import asyncio
import hmac
import json
import math
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
import secrets
import os
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Bool, String
from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse
from ament_index_python.packages import get_package_share_directory
import uvicorn

SCENES = {"clear", "person", "stairs", "drop", "obstacle", "lost"}


class Bridge(Node):
    def __init__(self):
        super().__init__("web_server")
        self.profile = self.declare_parameter("profile", "demo").value
        self.port = self.declare_parameter("port", 8080).value
        self.lan = self.declare_parameter("lan", False).value
        self.token = secrets.token_urlsafe(8) if self.lan else ""
        self.owner = None
        self.state = {"profile": self.profile}
        self.times = {}
        self.control = self.create_publisher(String, "/aw/control", 10)
        self.heartbeat = self.create_publisher(Bool, "/aw/heartbeat", 1)
        self.manual = self.create_publisher(Twist, "/cmd_vel_web", 1)
        self.target = self.create_publisher(String, "/aw/station", 5)
        if self.profile == "demo":
            self.scene = self.create_publisher(String, "/aw/scene", 5)
        for name in ["status", "wheels", "route", "ground", "vision", "lights"]:
            self.create_subscription(String, "/aw/" + name, lambda m, k=name: self.read(k, m), 1)

    def read(self, name, msg):
        self.state[name] = json.loads(msg.data)
        self.times[name] = time.monotonic()

    def snapshot(self):
        now = time.monotonic()
        row = self.state.copy()
        for k in list(row):
            if k != "profile" and now - self.times.get(k, 0) > 0.65:
                del row[k]
        return row

    def send(self, m):
        if not isinstance(m, dict):
            raise ValueError("bad message")
        op = m.get("op")
        if op == "pulse":
            self.heartbeat.publish(Bool(data=True))
        elif op in ("cancel", "stop", "reset", "web"):
            self.control.publish(String(data=op))
        elif op == "drive":
            v, w = m.get("v"), m.get("w")
            if not all(
                type(x) in (float, int) and math.isfinite(x) and abs(x) <= 1 for x in (v, w)
            ):
                raise ValueError("Invalid joystick")
            t = Twist()
            t.linear.x = v * 0.4
            t.angular.z = w * 0.8
            self.manual.publish(t)
        elif op == "station" and self.profile in ("demo", "navigation"):
            name = m["name"]
            if name == "relocalize" or name in self.state.get("route", {}).get("stations", {}):
                self.target.publish(String(data=name))
        elif op == "scene" and self.profile == "demo" and m["name"] in SCENES:
            self.scene.publish(String(data=m["name"]))
        else:
            raise ValueError("Unknown operation")


def make_app(node):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    static = Path(get_package_share_directory("autowheel_webui")) / "static"

    @app.get("/")
    async def index():
        return FileResponse(
            str(static / "index.html"),
            headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"},
        )

    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        host = socket.headers.get("host", "")
        origin = urlsplit(socket.headers.get("origin", ""))
        if (
            origin.netloc != host
            or origin.scheme != "http"
            or (not node.lan and origin.hostname not in ("localhost", "127.0.0.1", "::1"))
        ):
            await socket.close()
            return
        await socket.accept()
        await socket.send_json({"auth": bool(node.token)})
        try:
            msg = await asyncio.wait_for(socket.receive_json(), 35)
            if msg.get("op") != "login" or not hmac.compare_digest(
                str(msg.get("key", "")), node.token
            ):
                await asyncio.sleep(0.5)
                await socket.close(code=4001)
                return
            if node.owner is not None:
                await socket.close(code=4002)
                return
            node.owner = socket
            last = time.monotonic()
            while True:
                await socket.send_json(node.snapshot())
                deadline = time.monotonic() + 0.085
                while time.monotonic() < deadline:
                    try:
                        event = await asyncio.wait_for(
                            socket.receive_json(), max(0.001, deadline - time.monotonic())
                        )
                    except asyncio.TimeoutError:
                        break
                    node.send(event)
                    if event.get("op") == "pulse":
                        last = time.monotonic()
                if time.monotonic() - last > 0.45:
                    await socket.close(code=4003)
                    return
        except Exception as exc:
            node.get_logger().info("Panel disconnected: " + type(exc).__name__)
        finally:
            if node.owner is socket:
                node.owner = None
                if rclpy.ok():
                    node.manual.publish(Twist())
                    node.heartbeat.publish(Bool(data=False))

    return app


def main():
    rclpy.init()
    node = Bridge()
    if node.lan:
        # Print once to the operator terminal; no URL parameters or saved passwords.
        print("AutoWheel LAN key  " + node.token, flush=True)
    thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
    thread.start()
    try:
        uvicorn.run(
            make_app(node),
            host="0.0.0.0" if node.lan else "127.0.0.1",
            port=node.port,
            access_log=False,
            log_level="warning",
            ws="websockets",
        )
    finally:
        rclpy.try_shutdown()
        thread.join(timeout=2.0)
        node.destroy_node()

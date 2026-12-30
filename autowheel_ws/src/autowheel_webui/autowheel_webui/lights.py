"""Preview only. Nothing drives a strip until hardware has been qualified."""

import time, json
import rclpy
from std_msgs.msg import String
from geometry_msgs.msg import Twist


def pattern(state, v, w, t):
    if state == "stop":
        return "stop", ["#ff2222" if int(t * 2) % 2 else "#9f1919"] * 12
    if abs(w) > 0.08:
        p = int(t * 9) % 6
        led = ["#ffab21" if i >= 5 - p else "#33475a" for i in range(6)] + ["#33475a"] * 6
        return ("left", led) if w > 0 else ("right", led[::-1])
    if v < 0:
        return "reverse", ["#ffffff"] * 12
    return state, ["#ffaa00" if state == "slow" else "#00ff88"] * 12


def main():
    rclpy.init()
    node = rclpy.create_node("led_strip_node")
    pub = node.create_publisher(String, "/aw/lights", 1)
    cache = {}

    def tick():
        now = time.monotonic()
        safe, t = cache.get("twist", (Twist(), 0))
        status, s = cache.get("state", ("stop", 0))
        mode, colors = pattern(
            status if now - max(0, min(t, s)) < 0.30 else "stop", safe.linear.x, safe.angular.z, now
        )
        pub.publish(String(data=json.dumps(dict(mode=mode, colors=colors))))

    def state(m):
        cache["state"] = (json.loads(m.data)["state"], time.monotonic())

    def command(m):
        cache["twist"] = (m, time.monotonic())

    node.create_subscription(String, "/aw/status", state, 1)
    node.create_subscription(Twist, "/cmd_vel_safe", command, 1)
    node.create_timer(0.1, tick)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

"""Record virtual commands, faults and geometry only. No images or identities."""

from datetime import datetime
from pathlib import Path
import csv, json, time
import rclpy
from std_msgs.msg import String


def main():
    rclpy.init()
    node = rclpy.create_node("logger_node")
    profile = node.declare_parameter("profile", "demo").value
    folder = Path.home() / "reports"
    folder.mkdir(exist_ok=True, parents=True)
    cache = {}
    start = time.monotonic()
    with (folder / datetime.now().strftime("bench_%Y%m%d_%H%M%S_%f.csv")).open(
        "x", newline=""
    ) as file:
        writer = csv.writer(file)
        writer.writerow(
            "time_s,profile,event,mode,state,reason,v,w,left_m,right_m,wheel_l,wheel_r,watchdog,target,phase,x,y".split(
                ","
            )
        )

        def save(key, msg):
            row = json.loads(msg.data)
            last = cache.get(key, {})
            cache[key] = row
            if (
                key == "status"
                or (key == "wheels" and row.get("watchdog") != last.get("watchdog"))
                or (key == "ground" and row.get("fault") != last.get("fault"))
            ):
                s, g, w, r = (cache.get(k, {}) for k in ("status", "ground", "wheels", "route"))
                writer.writerow(
                    [
                        round(time.monotonic() - start, 5),
                        profile,
                        key,
                        s.get("mode"),
                        s.get("state"),
                        g.get("fault") or s.get("reason"),
                        s.get("v"),
                        s.get("w"),
                        g.get("left"),
                        g.get("right"),
                        w.get("left"),
                        w.get("right"),
                        w.get("watchdog"),
                        r.get("target"),
                        r.get("phase"),
                        *(r.get("pose") or [None, None])[:2],
                    ]
                )

        for key in ("status", "wheels", "ground", "route"):
            node.create_subscription(String, "/aw/" + key, lambda m, k=key: save(k, m), 5)
        node.create_timer(2.0, file.flush)
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
            rclpy.try_shutdown()

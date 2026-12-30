"""Station dispatcher for the 10/F mock or Nav2. No artificial odometry TF."""

from math import cos, sin, atan2, hypot, isfinite
import time, json
from pathlib import Path
import yaml
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String
from geometry_msgs.msg import Twist, PoseWithCovarianceStamped


class Stations(Node):
    def __init__(self):
        super().__init__("stations_node")
        self.demo = self.declare_parameter("demo", True).value
        from ament_index_python.packages import get_package_share_directory
        ref = Path(get_package_share_directory("autowheel_nav2")) / "maps/hkuspace_10f_map.yaml"
        actual = self.declare_parameter("map_file", "").value
        self.map_id = "hkuspace_10f" if self.demo or Path(actual).resolve() == ref.resolve() else "custom"
        self.previews, self.path, self.preview_at = {}, [], None
        self.plan_time = 0.0
        self.boundary = False
        self.stations = yaml.safe_load(
            Path(self.declare_parameter("stations", "").value).read_text()
        )["demo" if self.demo else "campus"]
        if not all(len(v) == 3 and all(isfinite(n) for n in v) for v in self.stations.values()):
            raise ValueError("Each station needs x,y,yaw")
        self.goal = None
        self.goal_handle = None
        self.run_id = 0
        self.mode = "idle"
        self.label = "idle"
        self.pose = [0.0, 0.0, 0.0]
        self.wheels = (0.0, 0.0)
        self.last = time.monotonic()
        self.local = False
        self.pose_time = self.wheel_time = self.status_time = 0.0
        self.nav = None
        if self.demo:
            from .campus import Campus, START
            self.campus = Campus(ref, self.stations)
            self.pose = list(START)
            self.nav = self.create_publisher(Twist, "/cmd_vel_nav", 1)
            self.create_subscription(String, "/aw/wheels", self.receive_wheels, 1)
        else:
            from nav2_msgs.action import NavigateToPose
            from nav_msgs.msg import Path as Plan
            from std_srvs.srv import Empty
            from tf2_ros import Buffer, TransformListener

            self.action = ActionClient(self, NavigateToPose, "/navigate_to_pose")
            self.create_subscription(Plan, "/plan", self.on_plan, qos_profile_sensor_data)
            self.global_loc = self.create_client(Empty, "/reinitialize_global_localization")
            self.refresh = self.create_client(Empty, "/request_nomotion_update")
            self.create_timer(1.0, self.refresh_stationary)
            self.tf = Buffer()
            self.listener = TransformListener(self.tf, self)
            self.create_subscription(
                PoseWithCovarianceStamped, "/amcl_pose", self.amcl, qos_profile_sensor_data
            )
        self.ctl = self.create_publisher(String, "/aw/control", 5)
        self.pub = self.create_publisher(String, "/aw/route", 1)
        self.create_subscription(String, "/aw/station", self.request, 5)
        self.create_subscription(String, "/aw/status", self.status, 1)
        self.create_timer(0.08, self.tick)

    def on_plan(self, m):
        if self.goal and self.active and m.header.frame_id == "map":
            pts = [(p.pose.position.x, p.pose.position.y) for p in m.poses]
            if pts and all(isfinite(x) and isfinite(y) for x, y in pts):
                self.path = pts[::max(1, len(pts) // 250)] + [pts[-1]]
                self.plan_time = time.monotonic()

    def status(self, m):
        s = json.loads(m.data)
        self.mode = s["mode"]
        self.status_time = time.monotonic()
        if self.goal and (s["reason"] or (self.active and self.mode != "nav")):
            self.finish("cancelled")

    def refresh_stationary(self):
        if self.refresh.service_is_ready() and time.monotonic() - self.pose_time > 1.0:
            from std_srvs.srv import Empty
            if not hasattr(self, "pending_refresh") or self.pending_refresh.done():
                self.pending_refresh = self.refresh.call_async(Empty.Request())

    def amcl(self, m):
        cov = m.pose.covariance
        self.local = m.header.frame_id == "map" and all(
            0 <= cov[i] <= limit for i, limit in [(0, 0.09), (7, 0.09), (35, 0.12)]
        )
        self.pose_time = time.monotonic()

    def localized(self):
        if self.demo:
            return True
        if not self.local or time.monotonic() - self.pose_time > 3.0:
            return False
        from rclpy.time import Time
        from tf2_ros import TransformException

        try:
            t = self.tf.lookup_transform("map", "base_link", Time())
        except TransformException:
            return False
        age = (
            self.get_clock().now().nanoseconds * 1e-9
            - t.header.stamp.sec
            - t.header.stamp.nanosec * 1e-9
        )
        p = t.transform.translation
        q = t.transform.rotation
        self.pose = [p.x, p.y, 2 * atan2(q.z, q.w)]
        return -0.7 <= age < 0.55 and all(isfinite(n) for n in self.pose)

    def receive_wheels(self, m):
        s = json.loads(m.data)
        self.wheels = (s["v"], s["w"])
        self.wheel_time = time.monotonic()

    def request(self, msg):
        name = msg.data
        if self.goal or self.mode != "idle":
            return
        if name == "relocalize" and not self.demo:
            if self.global_loc.service_is_ready():
                from std_srvs.srv import Empty

                self.local = False
                self.global_loc.call_async(Empty.Request())
                self.label = "localizing"
            return
        if name not in self.stations or not self.localized():
            self.label = "unlocalized"
            return
        if not self.demo and not self.action.server_is_ready():
            self.label = "server_offline"
            return
        if self.demo:
            path = self.campus.routes(self.pose).get(name)
            if not path:
                self.label = "blocked"
                return
            self.path = path[1:] or [path[0]]
        self.goal = name
        self.started = time.monotonic()
        self.label = "pending"
        self.active = False
        self.ctl.publish(String(data="nav"))

    def start_action(self):
        from nav2_msgs.action import NavigateToPose

        request = NavigateToPose.Goal()
        x, y, yaw = self.stations[self.goal]
        request.pose.header.frame_id = "map"
        request.pose.header.stamp = self.get_clock().now().to_msg()
        pose = request.pose.pose
        pose.position.x, pose.position.y = float(x), float(y)
        pose.orientation.z, pose.orientation.w = sin(yaw / 2), cos(yaw / 2)
        gen = self.run_id

        def done(future):
            if gen == self.run_id:
                self.finish("arrived" if future.result().status == 4 else "cancelled")

        def accepted(future):
            h = future.result()
            if gen != self.run_id:
                if h.accepted:
                    h.cancel_goal_async()
            elif not h.accepted:
                self.finish("rejected")
            else:
                self.goal_handle = h
                h.get_result_async().add_done_callback(done)

        self.action.send_goal_async(request).add_done_callback(accepted)

    def finish(self, reason):
        self.run_id += 1
        if self.goal_handle and reason != "arrived":
            self.goal_handle.cancel_goal_async()
        self.goal_handle = self.goal = None
        self.path = []
        self.label = reason
        if self.demo:
            self.nav.publish(Twist())
        self.ctl.publish(String(data="cancel"))

    def simulate(self):
        x, y, theta = self.pose
        tx, ty = self.path[0]
        yaw = self.stations[self.goal][2]
        d = hypot(tx - x, ty - y)
        if len(self.path) > 1 and d <= 0.08:
            self.path.pop(0)
            self.nav.publish(Twist())
            return
        a = (atan2(ty - y, tx - x) if d > 0.06 else yaw) - theta
        error = atan2(sin(a), cos(a))
        if d <= 0.06 and abs(error) < 0.06:
            self.finish("arrived")
            return
        m = Twist()
        m.angular.z = max(-0.80, min(0.80, 2 * error))
        m.linear.x = min(0.4, d) if d > 0.06 and abs(error) < 0.28 else 0.0
        self.nav.publish(m)

    def tick(self):
        now = time.monotonic()
        dt = min(now - self.last, 0.15)
        self.last = now
        if self.demo and now - self.wheel_time < 0.2:
            x, y, a = self.pose
            v, w = self.wheels
            nxt = [x + dt * v * cos(a), y + dt * v * sin(a)]
            if self.campus.clear((x, y), nxt):
                self.pose = [*nxt, a + dt * w]
                if v or w:
                    self.boundary = False
            else:
                self.boundary = True
                if self.goal:
                    self.finish("blocked")
                elif self.mode == "web":
                    self.ctl.publish(String(data="cancel"))
        valid = self.localized()
        if self.goal:
            if (
                not valid
                or now - self.status_time > 0.4
                or (not self.active and now - self.started > 1.0)
            ):
                self.finish("cancelled")
            elif self.mode == "nav":
                if not self.active:
                    self.active = True
                    self.label = "running"
                    if not self.demo:
                        self.start_action()
                if self.demo:
                    self.simulate()
        if self.demo and not self.goal and self.preview_at != self.pose[:2]:
            self.previews = self.campus.routes(self.pose)
            self.preview_at = self.pose[:2]
        if not self.demo and now - self.plan_time > 3:
            self.path = []
        self.pub.publish(
            String(
                data=json.dumps(
                    dict(
                        stations=self.stations,
                        map_id=self.map_id,
                        boundary=self.boundary,
                        previews={} if self.goal else self.previews,
                        path=([self.pose[:2]] + self.path) if self.demo and self.goal else self.path,
                        target=self.goal,
                        phase=self.label,
                        pose=self.pose if valid else None,
                        localized=valid,
                    )
                )
            )
        )


def main():
    rclpy.init()
    n = Stations()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    finally:
        n.destroy_node()
        rclpy.try_shutdown()

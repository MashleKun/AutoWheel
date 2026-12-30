import sys, math, unittest
from pathlib import Path

src = Path(__file__).resolve().parents[2] / "src"
sys.path[:0] = [str(p) for p in src.glob("autowheel_*")]
from autowheel_safety.policy import Ground, Arbitration
from autowheel_chassis.driver import Driver, MockChassisBackend
from autowheel_bringup.tof import Port


class GateTests(unittest.TestCase):
    def setUp(self):
        self.g = Arbitration()
        self.ready(0.0)

    def ready(self, t):
        for key, value in (("vision", 1.0), ("scan", True), ("cliff", False), ("heartbeat", True)):
            self.g.sense(key, value, t)

    def drive(self):
        self.g.request("web", 0)
        self.g.command("web", 0.45, 0.3, 0)

    def test_cold_start(self):
        g = Arbitration()
        g.request("web", 0)
        g.command("web", 0.5, 0.25, 0)
        self.assertEqual(g.step(0)["v"], 0)

    def test_exclusive_sources_and_scaling(self):
        self.drive()
        self.g.request("nav", 0.1)
        self.g.command("nav", -0.3, 0, 0.1)
        self.g.sense("vision", 0.5, 0.1)
        s = self.g.step(0.12)
        self.assertEqual((s["v"], s["w"]), (0.225, 0.15))

    def test_latched_even_for_one_frame(self):
        self.drive()
        self.g.sense("cliff", True, 0.01)
        self.g.request("reset", 0.02)
        self.ready(0.03)
        self.assertTrue(self.g.step(0.04)["latched"])
        self.g.request("reset", 0.05)
        s = self.g.step(0.06)
        self.assertEqual((s["mode"], s["v"], s["latched"]), ("idle", 0, False))

    def test_expired_command(self):
        self.drive()
        self.ready(0.21)
        self.assertEqual(self.g.step(0.25)["reason"], "command_lost")

    def test_heartbeat(self):
        self.drive()
        self.g.command("web", 0.5, 0.1, 0.2)
        self.g.sense("cliff", False, 0.2)
        self.assertEqual(self.g.step(0.30)["reason"], "link_lost")

    def test_invalid_and_stale(self):
        self.drive()
        self.g.command("web", math.nan, 0.4, 0.1)
        self.assertEqual(self.g.step(0.11)["v"], 0)
        self.assertTrue(self.g.step(0.27)["reason"].endswith("lost"))

    def test_ground(self):
        g = Ground()
        for side in ("left", "right"):
            g.update(side, 0.68, 0)
        self.assertFalse(g.reason(0))
        g.update("right", 0.681, 0.1)
        self.assertEqual(g.reason(0.1), "drop_right")
        g.update("right", math.nan, 0.2)
        self.assertEqual(g.reason(0.2), "tof_right_invalid")
        self.assertEqual(g.reason(0.30), "tof_left_lost")

    def test_watchdog(self):
        d = Driver(MockChassisBackend())
        d.receive(0.4, 0.5, 0.0)
        self.assertAlmostEqual(d.step(0.299)["left"], 0.26)
        self.assertTrue(d.step(0.300)["watchdog"])
        self.assertEqual(d.step(0.301)["right"], 0)
        self.assertFalse(d.step(0.301)["relay"])

    def test_tca_single_channel(self):
        class Bus:
            writes = []

            def write_byte(self, a, n):
                self.writes.append((a, n))

        b = Bus()
        Port(b).select()
        Port(b, 0).select()
        Port(b, 1).select()
        Port(b, 1).close()
        self.assertEqual(b.writes, [(112, 1), (112, 2), (112, 0)])
        with self.assertRaises(ValueError):
            Port(b, 8)

    def test_vision(self):
        import cv2, numpy
        from autowheel_safety.vision import analyze, scale_for

        self.assertEqual(scale_for([(1, 1, 2, 150)], 480, False), 0.5)
        self.assertEqual(scale_for([(1, 1, 2, 360)], 480, False), 0)
        self.assertEqual(scale_for([], 480, True), 0)
        model = src / "autowheel_bringup/config/aw-person-320.onnx"
        frame = numpy.zeros((480, 640, 3), numpy.uint8)
        hud, result = analyze(frame, cv2.dnn.readNetFromONNX(str(model)))
        self.assertEqual(hud.shape, frame.shape)
        self.assertEqual(result["scale"], 1.0)


if __name__ == "__main__":
    unittest.main()

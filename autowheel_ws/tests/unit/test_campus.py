from pathlib import Path
import sys
import unittest
import yaml

pkg = Path(__file__).resolve().parents[2] / "src/autowheel_nav2"
sys.path.insert(0, str(pkg))
from autowheel_nav2.campus import Campus, START


class CampusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stations = yaml.safe_load((pkg / "config/stations.yaml").read_text())["demo"]
        cls.campus = Campus(pkg / "maps/hkuspace_10f_map.yaml", stations)

    def test_complete_graph(self):
        c = self.campus
        self.assertEqual(len(c.targets), 10)
        for origin in [START[:2], *c.targets.values(), (-5.96, -6.3)]:
            paths = c.routes(origin)
            self.assertEqual(c.targets.keys(), paths.keys())
            for name, steps in paths.items():
                self.assertEqual(origin, steps[0])
                self.assertEqual(c.targets[name], steps[-1])
                self.assertTrue(all(c.clear(a, b) for a, b in zip(steps, steps[1:])))

    def test_walls_and_unknown(self):
        c = self.campus
        self.assertFalse(c.inside(0, 0))
        self.assertFalse(c.inside(4.8, -8.25))
        self.assertFalse(c.clear(START[:2], c.targets["room1003"]))
        self.assertFalse(c.routes([1, -24, 0]))
        self.assertFalse(c.routes([80, 30, 0]))


if __name__ == "__main__":
    unittest.main()

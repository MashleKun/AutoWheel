"""Generate offline panels. Only stdlib and PyYAML required. No CDN or runtime build."""
import json
from pathlib import Path
import yaml

here = Path(__file__).resolve().parent
root = here.parents[1]
src = here.parent / "src"
nav = src / "autowheel_nav2"


def read(name):
    return name.read_text(encoding="utf-8")


def build():
    assets = json.loads(read(root / "assets_coords.json"))
    maps = [nav / "maps", root / "ros2_ws/src/wheelchair_slam_nav/maps"]
    for ext in ("pgm", "yaml"):
        files = [p / ("hkuspace_10f_map." + ext) for p in maps]
        if files[1].exists() and files[0].read_bytes() != files[1].read_bytes():
            raise ValueError("Reference map mismatch between the two workspaces")
    stations = yaml.safe_load(read(nav / "config/stations.yaml"))["demo"]
    for key, item in assets["rooms_and_landmarks"].items():
        for source, target in [("room_100", "room" + key.split("_")[1] if "_" in key else ""),
                               ("consultation_room", "consult"),
                               ("student_development_counselling", "counselling")]:
            if key.startswith(source) and stations[target][:2] != item["approach_waypoint"][:2]:
                raise ValueError(key + " approach waypoint changed")
    campus = dict(stations=stations,
                  zones={z["name"]: z["bounds_xy"] for z in assets["walkable_corridor_zones_xy"]},
                  walls={w["name"]: w["aabb"][:4] for w in assets["wall_collision_aabbs"]})
    page = read(here / "panel.html").replace("/*CSS*/", read(here / "panel.css"))
    page = page.replace("/*MAP*/", json.dumps(campus, separators=(",", ":")))
    page = page.replace("/*APP*/", "\n".join(read(here / n) for n in ["icons.js", "map.js", "panel.js"]))
    for directory in (src / "autowheel_webui/static", root / "ros2_ws/src/wheelchair_web_ui/static"):
        if directory.is_dir():
            output = directory / "index.html"
            output.write_bytes(page.encode("utf-8"))
            print(output.relative_to(root))


if __name__ == "__main__":
    build()

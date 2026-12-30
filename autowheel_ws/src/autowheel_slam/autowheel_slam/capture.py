"""Save an occupancy grid only after a live mapping node supplies /map."""

from pathlib import Path
from datetime import datetime
import subprocess, sys


def main():
    folder = Path.home() / "maps"
    folder.mkdir(exist_ok=True, parents=True)
    dest = folder / datetime.now().strftime("floor_%Y%m%d_%H%M%S_%f")
    subprocess.run(
        [
            "ros2",
            "run",
            "nav2_map_server",
            "map_saver_cli",
            "-f",
            str(dest),
            "--fmt",
            "pgm",
            "--ros-args",
            "-p",
            "save_map_timeout:=15.0",
        ],
        check=True,
    )
    for suffix in (".yaml", ".pgm"):
        if not dest.with_suffix(suffix).is_file():
            sys.exit("Map was not saved")
    print(dest.with_suffix(".yaml"))

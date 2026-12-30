"""Build an offline *source* snapshot on the PC. No network calls or device access."""

from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED


HERE = Path(__file__).resolve().parents[2]
PROJECT = HERE.parent
REV = "34300099fadfc772965962dec837bf436706188f"
DRIVER = HERE / "offline" / "sources" / ("sllidar_ros2-" + REV + ".zip")
EXPECTED = "5b858ca2f53b26641fed7ea8bb071de00649142c0e99c645dfc2d95db60d910f"
OUT = HERE / "offline" / "archives" / "AutoWheel-sources.zip"


def main():
    if sha256(DRIVER.read_bytes()).hexdigest() != EXPECTED:
        raise SystemExit("Unexpected C1 driver archive, please review before updating.")
    files = {}
    with ZipFile(DRIVER) as source:
        for item in source.infolist():
            if item.is_dir():
                continue
            path = PurePosixPath(item.filename).relative_to(DRIVER.stem)
            if ".." in path.parts or "\\" in str(path) or ":" in str(path):
                raise ValueError(item.filename)
            files["src/sllidar_ros2/" + str(path)] = source.read(item)
    rf = PROJECT / "ros2_ws" / "src" / "rf2o_laser_odometry"
    for path in sorted(rf.rglob("*")):
        relative = path.relative_to(rf)
        if {".git", "__pycache__"}.intersection(relative.parts) or not path.is_file():
            continue
        files["src/rf2o_laser_odometry/" + relative.as_posix()] = path.read_bytes()
    files["models/yolo11n.pt"] = (PROJECT / "yolo11n.pt").read_bytes()
    for name in ("check.py", "README.txt"):
        files["AutoWheel/diagnostics/" + name] = (HERE / "pi5" / "diagnostics" / name).read_bytes()
    files["CONTENTS.txt"] = (
        "AutoWheel / OFFLINE SOURCE SNAPSHOT ONLY / No installers or motor control.\n"
        "The target is Raspberry Pi OS arm64 with ROS 2 Humble in a Jammy arm64 container.\n"
        "Slamtec C1 driver source from https://github.com/Slamtec/sllidar_ros2/tree/" + REV +
        "\nRF2O and YOLO11n from this project's local workspace.\n"
        "The model is data for a separate inference runtime. No new weights were fetched.\n"
        "Run sha256sum -c SHA256SUMS after extraction.\n"
        "The C1 launch file defaults to frame laser. Set frame_id:=lidar_link and use measured TF.\n"
        "Keep this snapshot off the Pi boot partition.\n"
    ).encode()
    files["SHA256SUMS"] = "".join(
        sha256(data).hexdigest() + "  " + name + "\n" for name, data in sorted(files.items())
    ).encode()
    with ZipFile(OUT, "w", compression=ZIP_DEFLATED) as target:
        for name, data in sorted(files.items()):
            target.writestr(name, data)
    with ZipFile(OUT) as target:
        if target.testzip() is not None:
            raise SystemExit("Archive verification failed")
    print(OUT.name, len(files), "files,", OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()

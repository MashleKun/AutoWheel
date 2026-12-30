from glob import glob
from setuptools import setup

name = "autowheel_bringup"
data = [
    ("share/ament_index/resource_index/packages", ["resource/" + name]),
    ("share/" + name, ["package.xml"]),
]
for folder in ("config", "launch", "static", "maps"):
    paths = [f for f in glob(folder + "/*.*") if not f.endswith(".pyc")]
    if paths:
        data.append(("share/" + name + "/" + folder, paths))

setup(
    name=name,
    version="0.2.0",
    packages=[name],
    data_files=data,
    install_requires=["setuptools"],
    zip_safe=False,
    entry_points={
        "console_scripts": [
            "demo_scene = autowheel_bringup.demo:main",
            "static_frames = autowheel_bringup.frames:main",
            "usb_camera = autowheel_bringup.camera:main",
            "tof_reader = autowheel_bringup.tof:main",
            "scan_guard = autowheel_bringup.scan:main",
        ]
    },
)

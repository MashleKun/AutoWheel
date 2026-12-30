from glob import glob
from setuptools import setup

name = "autowheel_webui"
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
            "web_server = autowheel_webui.server:main",
            "led_strip_node = autowheel_webui.lights:main",
            "logger_node = autowheel_webui.recorder:main",
        ]
    },
)

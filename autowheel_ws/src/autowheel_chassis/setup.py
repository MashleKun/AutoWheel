from glob import glob
from setuptools import setup

name = "autowheel_chassis"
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
    entry_points={"console_scripts": ["chassis_driver_node = autowheel_chassis.driver:main"]},
)

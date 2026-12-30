#!/usr/bin/env python3
"""One VL53L1X per user-selected I2C controller. No probing other addresses."""
import fcntl
import signal
import sys
import time
from contextlib import suppress
import adafruit_vl53l1x
from smbus2 import SMBus, i2c_msg
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Range


class Bus:
    def __init__(self, dev):
        self.dev = dev

    def try_lock(self):
        return True  # One reader per adapter, serialized by the process lock.

    def unlock(self):
        pass

    @staticmethod
    def validate(address):
        if address != 0x29:
            raise ValueError("Only VL53L1X at 0x29 is supported")

    def writeto(self, address, buf, *, start=0, end=None):
        self.validate(address)
        data = bytes(buf[start:end])
        if data:  # Model ID is checked next, omit the zero-length address probe.
            self.dev.i2c_rdwr(i2c_msg.write(address, data))

    def readfrom_into(self, address, buf, *, start=0, end=None):
        self.validate(address)
        msg = i2c_msg.read(address, len(buf[start:end]))
        self.dev.i2c_rdwr(msg)
        buf[start:end] = bytes(msg)


def timed_out(*_):
    raise TimeoutError("ToF not ready. Check bus, 3.3 V compatibility and wiring.")


def sample(side, cm, stamp):
    if side not in ("left", "right") or cm is None or not (4 <= cm <= 400):
        return None
    msg = Range(radiation_type=Range.INFRARED, field_of_view=0.47124,
                min_range=0.04, max_range=4.0, range=float(cm) / 100.0)
    msg.header.stamp = stamp
    msg.header.frame_id = f"tof_{side}_link"
    return msg


def main(side, bus):
    if side not in ("left", "right") or bus not in ("1", "2"):
        raise ValueError("Expected left/right and I2C adapter 1 or 2")
    signal.signal(signal.SIGALRM, timed_out)
    rclpy.init(args=[])
    node = rclpy.create_node("aw_tof_" + side)
    topic = "/tof/cliff_" + side
    pub = node.create_publisher(Range, topic, qos_profile_sensor_data)
    sensor = None
    try:
        with open(f"/work/ros/aw-i2c-{bus}.lock", "a") as lock, SMBus(int(bus)) as dev:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                signal.alarm(4)
                sensor = adafruit_vl53l1x.VL53L1X(Bus(dev))
                sensor.start_ranging()
                misses = 0
                while rclpy.ok():
                    signal.alarm(2)
                    while not sensor.data_ready:
                        time.sleep(.005)
                    cm = sensor.distance
                    sensor.clear_interrupt()
                    msg = sample(side, cm, node.get_clock().now().to_msg())
                    if msg is None:
                        misses += 1
                        if misses >= 10:
                            raise RuntimeError("10 invalid ranges, check target or wiring")
                        print(topic, "invalid")
                        continue
                    misses = 0
                    pub.publish(msg)
                    print(topic, f"{msg.range:.3f} m")
            finally:
                signal.alarm(0)
                if sensor is not None:
                    with suppress(OSError, TimeoutError):
                        signal.alarm(1)
                        sensor.stop_ranging()
                    signal.alarm(0)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except KeyboardInterrupt:
        pass

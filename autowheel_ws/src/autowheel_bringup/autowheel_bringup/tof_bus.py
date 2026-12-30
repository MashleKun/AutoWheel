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
    msg = Range(
        radiation_type=Range.INFRARED,
        field_of_view=0.47124,
        min_range=0.04,
        max_range=4.0,
        range=float(cm) / 100.0,
    )
    msg.header.stamp = stamp
    msg.header.frame_id = f"tof_{side}_link"
    return msg

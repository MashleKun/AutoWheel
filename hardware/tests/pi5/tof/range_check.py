"""Timed standalone ranging test, same driver as the Pi but no ROS topics."""
import json
import time
import fcntl
import signal
from pathlib import Path
from contextlib import ExitStack
from collections import Counter

from smbus2 import SMBus, i2c_msg
from adafruit_vl53l1x import VL53L1X
from compare_reads import read, MODEL


class Port:
    def __init__(self, bus):
        self.bus = bus

    def try_lock(self):
        return True

    def unlock(self):
        pass

    def writeto(self, addr, data, *, start=0, end=None):
        if addr != 0x29:
            raise ValueError(addr)
        payload = bytes(data[start:end])
        if payload:
            self.bus.i2c_rdwr(i2c_msg.write(addr, payload))

    def readfrom_into(self, addr, data, *, start=0, end=None):
        if addr != 0x29:
            raise ValueError(addr)
        msg = i2c_msg.read(addr, len(data[start:end]))
        self.bus.i2c_rdwr(msg)
        data[start:end] = bytes(msg)


def timeout(*_):
    raise TimeoutError("sensor timeout")


def check():
    signal.signal(signal.SIGALRM, timeout)
    counts = {n:Counter() for n in (1,2)}
    start = time.monotonic()
    last = {}
    maxgap = {1:0, 2:0}
    with ExitStack() as stack:
        sensors = {}
        for n in counts:
            fd = stack.enter_context((Path.home()/f"AutoWheel/ros/aw-i2c-{n}.lock").open("a"))
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            bus = stack.enter_context(SMBus(n))
            if read(bus,True)!=MODEL:
                raise RuntimeError(f"Unexpected ID on {n}")
            signal.alarm(4)
            sensor = VL53L1X(Port(bus))
            stack.callback(sensor.stop_ranging)
            sensor.start_ranging()
            sensors[n] = (bus,sensor)
            last[n] = time.monotonic()
            signal.alarm(0)
        next_report = 15
        while time.monotonic()-start < 120:
            for n,(bus,sensor) in sensors.items():
                c = counts[n]
                try:
                    signal.alarm(2)
                    if sensor.data_ready:
                        cm = sensor.distance
                        sensor.clear_interrupt()
                        c["valid" if cm is not None else "invalid"] += 1
                        now = time.monotonic()
                        maxgap[n] = max(maxgap[n],round(now-last[n],3))
                        last[n] = now
                    if time.monotonic()-last[n] > .65:
                        c["stalled"] += 1
                    if c["polls"] % 10 == 0 or time.monotonic()-last[n] > .65:
                        for combined in (False, True):
                            val = read(bus,combined)
                            key = "combined" if combined else "split"
                            c[key + ("_ok" if val==MODEL else "_bad")] += 1
                            if val!=MODEL and c[key+"_bad"]<=3:
                                print(json.dumps(dict(bus=n,method=key,raw=val.hex())),flush=True)
                    c["polls"] += 1
                except OSError as exc:
                    c[str(exc)] += 1
                finally:
                    signal.alarm(0)
            if time.monotonic()-start >= next_report:
                print(json.dumps(dict(seconds=next_report,stats=counts,maxgap=maxgap)),flush=True)
                next_report += 15
            time.sleep(.012)
        print(json.dumps(dict(seconds=120,stats=counts,maxgap=maxgap)),flush=True)


if __name__ == "__main__":
    check()

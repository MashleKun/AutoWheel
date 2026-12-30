"""Direct-wired VL53L1X only. Compare ID reads without touching mode or calibration."""
from collections import Counter
from contextlib import ExitStack
import fcntl
import json
from pathlib import Path
import time
from smbus2 import SMBus, i2c_msg

MODEL = bytes.fromhex("eacc10")


def read(bus, combined):
    # Select the first read-only ID register. No configuration payload.
    select = i2c_msg.write(0x29, [1, 15])
    reply = i2c_msg.read(0x29, 3)
    if combined:
        bus.i2c_rdwr(select, reply)
    else:
        bus.i2c_rdwr(select)
        bus.i2c_rdwr(reply)
    return bytes(reply)


def main():
    with ExitStack() as stack:
        devices = {}
        for num in (1, 2):
            lock = stack.enter_context((Path.home() / f"AutoWheel/ros/aw-i2c-{num}.lock").open("a"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            devices[num] = stack.enter_context(SMBus(num))
        result = {f"{n}-{m}": Counter() for n in devices for m in ("split", "combined")}
        examples = []
        started = time.monotonic()
        for i in range(6000):
            for n in ((1, 2) if i % 2 else (2, 1)):
                for method in (("split", "combined") if i % 4 < 2 else ("combined", "split")):
                    try:
                        raw = read(devices[n], method == "combined")
                        key = "ok" if raw == MODEL else "bad_id"
                        detail = raw.hex()
                    except OSError as exc:
                        key = "error"
                        detail = str(exc)
                    result[f"{n}-{method}"][key] += 1
                    if key != "ok" and len(examples) < 20:
                        examples.append([round(time.monotonic()-started, 3), n, method, detail])
            if i % 1000 == 999:
                print(json.dumps(dict(pairs=i+1, seconds=round(time.monotonic()-started, 2),
                                      counts=result, errors=examples)), flush=True)
            time.sleep(.010)


if __name__ == "__main__":
    main()

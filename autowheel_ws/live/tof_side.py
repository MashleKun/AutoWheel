"""One independent bench reader per physical bus, without a multiplexer."""
import fcntl
from pathlib import Path
import signal
import sys
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Range
from autowheel_bringup.tof_bus import Bus, SMBus, adafruit_vl53l1x, i2c_msg, sample, timed_out


def fault_snapshot(bus):
    """Read the ID again before any restart. Neither read configures the chip."""
    result = []
    for name, combined in (("combined", True), ("split", False)):
        try:
            reg = i2c_msg.write(0x29, [1, 15])
            data = i2c_msg.read(0x29, 3)
            if combined:
                bus.i2c_rdwr(reg, data)
            else:
                bus.i2c_rdwr(reg)
                bus.i2c_rdwr(data)
            result.append(f"{name}={bytes(data).hex()}")
        except TimeoutError:
            raise
        except OSError as error:
            result.append(f"{name}=errno:{error.errno}")
    return " ".join(result)


def wait_for_id(bus):
    # During an outage only check the ID. Never configure an unrecognised part.
    stable = 0
    for _ in range(30):
        try:
            msg = i2c_msg.read(0x29, 3)
            bus.i2c_rdwr(i2c_msg.write(0x29, [1, 15]), msg)
            stable = stable + 1 if bytes(msg) == bytes.fromhex("eacc10") else 0
        except OSError:
            stable = 0
        if stable >= 3:
            return
        time.sleep(.1 if stable else 1.0)
    raise TimeoutError("No stable VL53L1X ID")


def read_side(node, side, bus_id, publisher):
    failures = 0
    while rclpy.ok():
        try:
            with SMBus(bus_id) as bus:
                device = None
                if failures:
                    wait_for_id(bus)
                phase = "init"
                polls = 0
                last = time.monotonic()
                signal.alarm(4)
                try:
                    device = adafruit_vl53l1x.VL53L1X(Bus(bus))
                    phase = "start"
                    device.start_ranging()
                    signal.alarm(2)
                    last = time.monotonic()
                    healthy = 0
                    while rclpy.ok():
                        phase = "ready"
                        polls += 1
                        if device.data_ready:
                            phase = "distance"
                            cm = device.distance
                            phase = "clear"
                            device.clear_interrupt()
                            phase = "publish"
                            stamp = node.get_clock().now().to_msg()
                            msg = sample(side, cm, stamp)
                            if msg is None:
                                msg = Range(range=float("nan"))
                                msg.header.stamp = stamp
                                msg.header.frame_id = "tof_" + side + "_link"
                            publisher.publish(msg)
                            last = time.monotonic()
                            polls = 0
                            signal.alarm(2)
                            healthy += 1
                            if healthy == 1:
                                node.get_logger().info(f"{side} ranging on I2C-{bus_id}")
                            if healthy >= 100:
                                failures = 0
                        if time.monotonic() - last > .65:
                            raise TimeoutError("No data-ready event for 650 ms")
                        time.sleep(.012)
                except (OSError, RuntimeError, ValueError):
                    elapsed = time.monotonic() - last
                    if rclpy.ok():
                        signal.alarm(1)
                        try:
                            details = fault_snapshot(bus)
                        except TimeoutError:
                            details = "ID check timed out"
                        finally:
                            signal.alarm(0)
                        node.get_logger().error(
                            f"{side} I2C-{bus_id} snapshot phase={phase} "
                            f"gap={elapsed:.3f}s polls={polls} {details}")
                    raise
                finally:
                    signal.alarm(0)
                    if device is not None:
                        try:
                            signal.alarm(1)
                            device.stop_ranging()
                        except OSError as exc:
                            node.get_logger().warning(f"{side} stop: {exc}")
                        finally:
                            signal.alarm(0)
        except (OSError, RuntimeError, ValueError) as exc:
            if not rclpy.ok():
                return
            failures += 1
            node.get_logger().error(f"{side} I2C-{bus_id} failure {failures}: {exc}")
            if failures > 4:
                raise
            # Never replay old samples or synthesize a normal range on failure.
            time.sleep(min(2.0, .25 * 2 ** (failures-1)))


def main(side):
    bus_id = {"left": 1, "right": 2}[side]
    with (Path.home() / "ros" / f"aw-i2c-{bus_id}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rclpy.init(args=[])
        node = rclpy.create_node("tof_reader_" + side)
        signal.signal(signal.SIGALRM, timed_out)
        try:
            pub = node.create_publisher(Range, "/tof/cliff_" + side, qos_profile_sensor_data)
            read_side(node, side, bus_id, pub)
        except KeyboardInterrupt:
            pass
        finally:
            signal.alarm(0)
            node.destroy_node()
            rclpy.try_shutdown()


if __name__ == "__main__":
    main(sys.argv[1])

"""One owner for both VL53L1X devices. Keep channel selection and transfer together."""

from contextlib import ExitStack
import fcntl
from pathlib import Path
import signal
import time


class Port:
    def __init__(self, bus, channel=None, address=0x70):
        if channel is not None and not 0 <= channel <= 7:
            raise ValueError("Channel must be 0..7")
        if not 0x70 <= address <= 0x77:
            raise ValueError("TCA address must be 0x70..0x77")
        self.bus, self.channel, self.address = bus, channel, address

    def select(self):
        if self.channel is not None:
            self.bus.write_byte(self.address, 1 << self.channel)

    def close(self):
        if self.channel is not None:
            self.bus.write_byte(self.address, 0)


def main():
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Range
    from .tof_bus import Bus, SMBus, adafruit_vl53l1x, sample, timed_out

    rclpy.init()
    node = rclpy.create_node("tof_reader")
    mode = node.declare_parameter("topology", "dual").value
    address = node.declare_parameter("mux_address", 0x70).value
    channels = node.declare_parameter("channels", [0, 1]).value
    if mode not in ("dual", "tca") or len(set(channels)) != 2 or len(channels) != 2:
        raise ValueError("Use dual or tca with two different channels")
    signal.signal(signal.SIGALRM, timed_out)
    with ExitStack() as stack:
        paths = {}
        for n in [1] if mode == "tca" else [1, 2]:
            folder = Path.home() / "ros"
            folder.mkdir(exist_ok=True)
            lock = stack.enter_context((folder / f"aw-i2c-{n}.lock").open("a"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            paths[n] = stack.enter_context(SMBus(n))
        sensors = []
        try:
            for i, side in enumerate(("left", "right")):
                port = Port(paths[1], channels[i], address) if mode == "tca" else Port(paths[i + 1])
                signal.alarm(4)
                port.select()
                stack.callback(port.close)
                device = adafruit_vl53l1x.VL53L1X(Bus(port.bus))
                device.start_ranging()
                pub = node.create_publisher(Range, "/tof/cliff_" + side, qos_profile_sensor_data)
                sensors.append((side, port, device, pub))
                signal.alarm(0)
            last = {side: time.monotonic() for side, *_ in sensors}
            while rclpy.ok():
                for side, port, device, pub in sensors:
                    signal.alarm(2)
                    port.select()
                    if device.data_ready:
                        cm = device.distance
                        device.clear_interrupt()
                        msg = sample(side, cm, node.get_clock().now().to_msg())
                        if msg is None:
                            msg = Range(range=float("nan"))
                            msg.header.stamp = node.get_clock().now().to_msg()
                        pub.publish(msg)
                        last[side] = time.monotonic()
                    if time.monotonic() - last[side] > 0.6:
                        raise TimeoutError(side + " sensor stalled")
                    signal.alarm(0)
                time.sleep(0.008)
        except KeyboardInterrupt:
            pass
        finally:
            signal.alarm(0)
            for _, port, device, _ in sensors:
                try:
                    signal.alarm(1)
                    port.select()
                    device.stop_ranging()
                except OSError:
                    pass
                finally:
                    signal.alarm(0)
            node.destroy_node()
            rclpy.try_shutdown()

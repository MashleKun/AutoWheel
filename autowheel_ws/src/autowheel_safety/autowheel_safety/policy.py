"""Deterministic mock-only policy. All deadlines are monotonic seconds."""

from dataclasses import dataclass, field
from math import isfinite

ZERO = (0.0, 0.0)
LIMIT_V, LIMIT_W = 0.50, 0.85
COMMAND_AGE = 0.25


def bounded(value, limit):
    return max(-limit, min(limit, value))


def valid_pair(v, w):
    return all(type(x) in (float, int) and isfinite(x) for x in (v, w))


@dataclass
class Ground:
    baseline: tuple = (0.56, 0.56)
    threshold: float = 0.12
    data: dict = field(default_factory=dict)

    def update(self, side, distance, now):
        self.data[side] = (distance, now)

    def reason(self, now):
        for i, side in enumerate(("left", "right")):
            d, stamp = self.data.get(side, (0, -1e9))
            if not 0 <= now - stamp < 0.30:
                return "tof_" + side + "_lost"
            if not isfinite(d) or not 0.04 <= d <= 4.0:
                return "tof_" + side + "_invalid"
            if d - self.baseline[i] > self.threshold + 1e-9:
                return "drop_" + side
        return ""


class Arbitration:
    # No fallback between sources. A hazard resets the intent and must be acknowledged.
    def __init__(self):
        self.inputs = {}
        self.intent = None
        self.mode = "idle"
        self.latch = ""
        self.started = 0.0
        self.last_request = -1e9

    def sense(self, key, value, now):
        self.inputs[key] = (value, now)
        if self.mode == "idle":
            return
        if key == "cliff" and value:
            self.trip("cliff")
        if key == "vision" and value not in (0.5, 1.0):
            self.trip("vision_stop")
        if key == "scan" and not value:
            self.trip("lidar_stop")

    def fresh(self, key, limit, now):
        return 0 <= now - self.inputs.get(key, (0, -1e9))[1] < limit

    def hazard(self, now):
        for key, limit in (("cliff", 0.25), ("vision", 0.65), ("scan", 0.4)):
            if not self.fresh(key, limit, now):
                return key + "_lost"
        if self.inputs["cliff"][0]:
            return "cliff"
        if self.inputs["vision"][0] not in (0.5, 1.0):
            return "vision_stop"
        if not self.inputs["scan"][0]:
            return "lidar_stop"
        return ""

    def cancel(self):
        self.mode = "idle"
        self.intent = None

    def trip(self, reason):
        self.cancel()
        self.latch = self.latch or reason

    def request(self, op, now):
        if op == "stop":
            self.trip("soft_stop")
        elif op == "cancel":
            self.cancel()
        elif op == "reset":
            self.cancel()
            if not self.hazard(now):
                self.latch = ""
        elif op in ("web", "nav") and not self.latch and not self.hazard(now):
            if self.mode == "idle" and self.fresh("heartbeat", 0.25, now):
                self.mode, self.started = op, now

    def command(self, source, v, w, now):
        if self.mode != source or source not in ("web", "nav"):
            return
        if not valid_pair(v, w):
            self.trip("bad_command")
            return
        self.intent = bounded(v, LIMIT_V), bounded(w, LIMIT_W)
        self.last_request = now

    def step(self, now):
        fault = self.hazard(now)
        if self.mode != "idle":
            if fault:
                self.trip(fault)
            elif not self.fresh("heartbeat", 0.30, now):
                self.trip("link_lost")
            elif self.intent is not None and not 0 <= now - self.last_request < COMMAND_AGE:
                self.trip("command_lost")
            elif self.intent is None and now - self.started > (4 if self.mode == "nav" else 0.4):
                self.trip("no_command")
        reason = fault or self.latch
        scale = 0.0 if reason else self.inputs["vision"][0]
        v, w = self.intent or ZERO
        return dict(
            v=v * scale,
            w=w * scale,
            mode=self.mode,
            scale=scale,
            reason=reason,
            latched=bool(self.latch),
            can_reset=not fault,
            state=(
                "stop"
                if reason
                else "slow" if scale == 0.5 else "ready" if self.mode == "idle" else "cruise"
            ),
        )

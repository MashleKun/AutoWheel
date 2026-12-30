"""Small visibility graph for the mock drive only. Never publishes TF or physical commands."""
from heapq import heappop, heappush
from math import ceil, dist, floor
from pathlib import Path

import cv2
import numpy as np
import yaml

START = (-5.85, -4.60, 3.141592653589793)
# Junctions, the two sides of the SE pillar, and the garden threshold.
JUNCTIONS = [START[:2], (-5.85, -7.86), (3.49, -7.86), (3.49, -9.92),
             (5.87, -9.92), (5.87, 7.56), (-5.85, 7.56), (3.49, -18.6)]


class Campus:
    def __init__(self, filename, stations):
        filename = Path(filename)
        cfg = yaml.safe_load(filename.read_text())
        self.res = cfg["resolution"]
        self.ox, self.oy, yaw = cfg["origin"]
        if yaw != 0 or cfg["negate"]:
            raise ValueError("Expected the axis-aligned campus reference map")
        raw = np.frombuffer((filename.parent / cfg["image"]).read_bytes(), np.uint8)
        pixels = cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE)
        # Exclude unknown space as well as walls. Circular buffer for a mock point,
        # not a validated vehicle footprint or a substitute for Nav2.
        self.free = cv2.distanceTransform((pixels >= 250).astype(np.uint8),
                                         cv2.DIST_L2, cv2.DIST_MASK_PRECISE) * self.res > 0.38
        self.targets = {k: tuple(v[:2]) for k, v in stations.items()}
        nodes = list(dict.fromkeys([*JUNCTIONS, *self.targets.values()]))
        self.graph = {a: {} for a in nodes}
        for i, a in enumerate(nodes):
            for b in nodes[:i]:
                if self.clear(a, b):
                    self.graph[a][b] = self.graph[b][a] = dist(a, b)

    def inside(self, x, y):
        h, w = self.free.shape
        u = floor((x - self.ox) / self.res)
        v = h - 1 - floor((y - self.oy) / self.res)
        return 0 <= u < w and 0 <= v < h and bool(self.free[v, u])

    def clear(self, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = max(1, ceil(dist(a, b) * 2 / self.res))
        return all(self.inside(a[0] + dx * i / n, a[1] + dy * i / n) for i in range(n + 1))

    def routes(self, pose):
        """Shortest clear segments from the actual pose, including after manual steering."""
        start = tuple(pose[:2])
        edges = self.graph.get(start)
        if edges is None:
            edges = {b: dist(start, b) for b in self.graph if self.clear(start, b)}
        paths, queue = {}, [(0.0, start, [start])]
        while queue:
            cost, node, path = heappop(queue)
            if node in paths:
                continue
            paths[node] = path
            for b, d in (edges if node == start else self.graph[node]).items():
                if b not in paths:
                    heappush(queue, (cost + d, b, path + [b]))
        return {k: paths[p] for k, p in self.targets.items() if p in paths}

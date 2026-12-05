"""Measure the weighted pixel graph of a thinned binary silhouette."""

from dataclasses import dataclass
from math import hypot

import cv2
import numpy as np

Pixel = tuple[int, int]
Graph = dict[Pixel, dict[Pixel, float]]


@dataclass(frozen=True)
class SkeletonGraph:
    neighbors: Graph
    junctions: dict[Pixel, int]


def skeletonize(mask: np.ndarray) -> np.ndarray:
    """Thin the binary foreground using Zhang–Suen (OpenCV contrib)."""
    padded = np.pad((mask != 0).astype(np.uint8) * 255, 1)
    skeleton = cv2.ximgproc.thinning(padded, thinningType=cv2.ximgproc.THINNING_ZHANGSUEN)
    return skeleton[1:-1, 1:-1] != 0


def build_graph(skeleton: np.ndarray) -> SkeletonGraph:
    """Join touching pixels while omitting redundant diagonal shortcuts."""
    pixels = {tuple(point) for point in np.argwhere(skeleton).tolist()}
    neighbors = {pixel: {} for pixel in pixels}
    for row, column in sorted(pixels):
        for dy, dx in ((0, 1), (1, -1), (1, 0), (1, 1)):
            other = row + dy, column + dx
            if other not in pixels:
                continue
            if dy and dx and ((row + dy, column) in pixels or (row, column + dx) in pixels):
                continue
            weight = hypot(dy, dx)
            neighbors[row, column][other] = weight
            neighbors[other][row, column] = weight

    candidates = {pixel for pixel, adjacent in neighbors.items() if len(adjacent) >= 3}
    junctions = {}
    # Cluster candidate pixels in the image, including diagonal contacts.
    for seed in sorted(candidates):
        if seed in junctions:
            continue
        group = len(junctions)
        junctions[seed] = group
        queue = [seed]
        while queue:
            row, column = queue.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    other = row + dy, column + dx
                    if other in candidates and other not in junctions:
                        junctions[other] = group
                        queue.append(other)
    return SkeletonGraph(neighbors, junctions)


def total_length(graph: SkeletonGraph) -> float:
    """Sum each undirected edge once, including edges inside junctions."""
    return sum(sum(adjacent.values()) for adjacent in graph.neighbors.values()) / 2


def endpoint_count(graph: SkeletonGraph) -> int:
    """Count vertices of degree one."""
    return sum(len(adjacent) == 1 for adjacent in graph.neighbors.values())


def junction_count(graph: SkeletonGraph) -> int:
    """Count spatial groups of adjacent junction pixels."""
    return len(set(graph.junctions.values()))


def mean_branch_length(graph: SkeletonGraph) -> float:
    """Average maximal paths between endpoints or junctions, including cycles."""
    adjacency = graph.neighbors
    junctions = graph.junctions
    seen = set()
    lengths = []
    # Start with path boundaries, then visit any remaining closed cycles.
    ordered = sorted(adjacency, key=lambda pixel: (len(adjacency[pixel]) == 2, pixel))
    for start in ordered:
        for end, weight in adjacency[start].items():
            edge = frozenset((start, end))
            if edge in seen:
                continue
            seen.add(edge)
            if start in junctions and junctions[start] == junctions.get(end):
                continue
            length = weight
            previous, current = start, end
            while len(adjacency[current]) == 2:
                following = next(pixel for pixel in adjacency[current] if pixel != previous)
                edge = frozenset((current, following))
                if edge in seen:
                    break
                seen.add(edge)
                length += adjacency[current][following]
                previous, current = current, following
            lengths.append(length)
    return sum(lengths) / len(lengths) if lengths else 0.0

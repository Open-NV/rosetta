"""Small interval helpers shared by typed DHCP validation."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable


def has_overlap(intervals: Iterable[tuple[int, int]]) -> bool:
    """Return whether inclusive intervals intersect, including shared endpoints."""
    ordered = sorted(intervals)
    return any(left[1] >= right[0] for left, right in zip(ordered, ordered[1:]))


def interval_index(intervals: Iterable[tuple[int, int]]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Prepare sorted, disjoint intervals for repeated point-containment checks."""
    ordered = sorted(intervals)
    return tuple(item[0] for item in ordered), tuple(item[1] for item in ordered)


def contains(index: tuple[tuple[int, ...], tuple[int, ...]], value: int) -> bool:
    starts, ends = index
    position = bisect_right(starts, value) - 1
    return position >= 0 and value <= ends[position]

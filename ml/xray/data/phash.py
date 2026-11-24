"""Perceptual hashing and duplicate removal (protocol v1 Section 3 item 1).

The 64-bit pHash: grayscale, resize to 32 x 32, 2-D DCT-II, keep the top-left 8 x 8
coefficients, and set each bit where the coefficient exceeds the median of those 64 (the DC term
included). Two images are duplicates when their hashes differ in at most 4 bits.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray
from PIL import Image

HASH_SIDE: Final = 32
KEEP: Final = 8
DUPLICATE_MAX_DISTANCE: Final = 4
_CHUNK: Final = 2048


def _dct_matrix(n: int) -> NDArray[np.float64]:
    k = np.arange(n)[:, None]
    i = np.arange(n)[None, :]
    matrix: NDArray[np.float64] = np.sqrt(2.0 / n) * np.cos(np.pi * (2 * i + 1) * k / (2 * n))
    matrix[0, :] = np.sqrt(1.0 / n)
    return matrix


_DCT: Final = _dct_matrix(HASH_SIDE)


def phash_array(pixels: NDArray[np.floating] | NDArray[np.integer]) -> int:
    """pHash of a 2-D grayscale array of any size."""
    if pixels.ndim != 2:
        raise ValueError("expected a 2-D grayscale array")
    image = Image.fromarray(np.asarray(pixels, dtype=np.float32))  # 32-bit float: mode "F"
    small = np.asarray(image.resize((HASH_SIDE, HASH_SIDE), Image.Resampling.LANCZOS))
    coefficients = (_DCT @ small.astype(np.float64) @ _DCT.T)[:KEEP, :KEEP].ravel()
    bits = coefficients > np.median(coefficients)
    return int(sum(1 << index for index, bit in enumerate(bits) if bit))


def phash_file(path: Path) -> int:
    with Image.open(path) as image:
        return phash_array(np.asarray(image.convert("L"), dtype=np.float32))


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def _as_array(hashes: Sequence[int]) -> NDArray[np.uint64]:
    return np.asarray(hashes, dtype=np.uint64)


def duplicate_groups(
    hashes: Sequence[int], max_distance: int = DUPLICATE_MAX_DISTANCE
) -> list[list[int]]:
    """Groups (indices, sorted) of two or more images linked by near-duplicate pairs."""
    values = _as_array(hashes)
    parent = list(range(len(values)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for start in range(0, len(values), _CHUNK):
        block = values[start : start + _CHUNK]
        distances = np.bitwise_count(block[:, None] ^ values[None, :])
        rows, cols = np.nonzero(distances <= max_distance)
        for row, col in zip(rows.tolist(), cols.tolist(), strict=True):
            i = start + row
            if col > i:
                a, b = root(i), root(col)
                if a != b:
                    parent[max(a, b)] = min(a, b)

    groups: dict[int, list[int]] = {}
    for index in range(len(values)):
        groups.setdefault(root(index), []).append(index)
    return sorted(group for group in groups.values() if len(group) > 1)


def matches_any(
    candidates: Sequence[int],
    reference: Sequence[int],
    max_distance: int = DUPLICATE_MAX_DISTANCE,
) -> list[int]:
    """Indices of ``candidates`` that duplicate any ``reference`` hash (cross-set removal)."""
    if not candidates or not reference:
        return []
    ref = _as_array(reference)
    found = []
    values = _as_array(candidates)
    for start in range(0, len(values), _CHUNK):
        block = values[start : start + _CHUNK]
        close = (np.bitwise_count(block[:, None] ^ ref[None, :]) <= max_distance).any(axis=1)
        found.extend((start + np.nonzero(close)[0]).tolist())
    return found

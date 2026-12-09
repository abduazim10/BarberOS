"""UUIDv7 (RFC 9562): упорядочен по времени, поэтому индексы не фрагментируются,
а ID нельзя перебрать, как последовательные числа."""

import os
import time
import uuid

_MASK_48 = (1 << 48) - 1
_MASK_12 = (1 << 12) - 1
_MASK_62 = (1 << 62) - 1


def uuid7() -> uuid.UUID:
    unix_ms = time.time_ns() // 1_000_000
    rand = int.from_bytes(os.urandom(10), "big")
    rand_a = (rand >> 62) & _MASK_12
    rand_b = rand & _MASK_62
    value = ((unix_ms & _MASK_48) << 80) | (0x7 << 76) | (rand_a << 64) | (0b10 << 62) | rand_b
    return uuid.UUID(int=value)

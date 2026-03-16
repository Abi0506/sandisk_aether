"""Roaring Hierarchical Bitmap — compressed bad-block ground-truth store."""
from __future__ import annotations
import bisect


class RoaringBitmap:
    SPARSE_THRESHOLD = 4096

    def __init__(self):
        self.chunks: dict[int, dict] = {}

    def insert(self, pba: int) -> None:
        chunk_key = pba >> 16
        local_id = pba & 0xFFFF

        if chunk_key not in self.chunks:
            self.chunks[chunk_key] = {'type': 'array', 'data': []}

        chunk = self.chunks[chunk_key]

        if chunk['type'] == 'array':
            data = chunk['data']
            pos = bisect.bisect_left(data, local_id)
            if pos < len(data) and data[pos] == local_id:
                return  # already present
            bisect.insort(data, local_id)
            if len(data) > self.SPARSE_THRESHOLD:
                self._promote_to_bitmap(chunk_key)
        else:
            chunk['data'][local_id // 8] |= (1 << (local_id % 8))

    def contains(self, pba: int) -> bool:
        chunk_key = pba >> 16
        if chunk_key not in self.chunks:
            return False
        local_id = pba & 0xFFFF
        chunk = self.chunks[chunk_key]

        if chunk['type'] == 'array':
            data = chunk['data']
            pos = bisect.bisect_left(data, local_id)
            return pos < len(data) and data[pos] == local_id
        else:
            return bool(chunk['data'][local_id // 8] & (1 << (local_id % 8)))

    def _promote_to_bitmap(self, chunk_key: int) -> None:
        old_data = self.chunks[chunk_key]['data']
        new_data = bytearray(8192)
        for local_id in old_data:
            new_data[local_id // 8] |= (1 << (local_id % 8))
        self.chunks[chunk_key] = {'type': 'bitmap', 'data': new_data}

    @property
    def memory_bytes(self) -> int:
        total = 0
        for chunk in self.chunks.values():
            if chunk['type'] == 'array':
                total += 8 + 2 * len(chunk['data'])
            else:
                total += 8 + 8192
        return total

    def to_dict(self) -> dict:
        result = {}
        for key, chunk in self.chunks.items():
            if chunk['type'] == 'array':
                result[str(key)] = {'type': 'array', 'data': chunk['data']}
            else:
                result[str(key)] = {'type': 'bitmap', 'data': list(chunk['data'])}
        return result

    @classmethod
    def from_dict(cls, d: dict) -> 'RoaringBitmap':
        rb = cls()
        for key_str, chunk in d.items():
            key = int(key_str)
            if chunk['type'] == 'array':
                rb.chunks[key] = {'type': 'array', 'data': chunk['data']}
            else:
                rb.chunks[key] = {'type': 'bitmap', 'data': bytearray(chunk['data'])}
        return rb

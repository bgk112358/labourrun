import threading
import time

from app.core.config import settings


class SnowflakeGenerator:
    """Twitter Snowflake 风格 ID：41 位时间戳 + 10 位机器 + 12 位序列。"""

    EPOCH = 1704067200000  # 2024-01-01T00:00:00Z
    WORKER_BITS = 10
    SEQUENCE_BITS = 12
    MAX_WORKER = (1 << WORKER_BITS) - 1
    MAX_SEQUENCE = (1 << SEQUENCE_BITS) - 1
    WORKER_SHIFT = SEQUENCE_BITS
    TIMESTAMP_SHIFT = SEQUENCE_BITS + WORKER_BITS

    def __init__(self, worker_id: int) -> None:
        if not 0 <= worker_id <= self.MAX_WORKER:
            raise ValueError(f"worker_id must be 0..{self.MAX_WORKER}")
        self.worker_id = worker_id
        self.sequence = 0
        self.last_timestamp = -1
        self.lock = threading.Lock()

    @staticmethod
    def _now_ms() -> int:
        return int(time.time() * 1000)

    def next_id(self) -> int:
        with self.lock:
            timestamp = self._now_ms()

            # 时钟回拨时等待，避免生成重复 ID
            while timestamp < self.last_timestamp:
                time.sleep(0.001)
                timestamp = self._now_ms()

            if timestamp == self.last_timestamp:
                self.sequence = (self.sequence + 1) & self.MAX_SEQUENCE
                if self.sequence == 0:
                    while timestamp <= self.last_timestamp:
                        timestamp = self._now_ms()
            else:
                self.sequence = 0

            self.last_timestamp = timestamp
            return (
                ((timestamp - self.EPOCH) << self.TIMESTAMP_SHIFT)
                | (self.worker_id << self.WORKER_SHIFT)
                | self.sequence
            )


generator = SnowflakeGenerator(settings.snowflake_worker_id)


def next_id() -> int:
    return generator.next_id()

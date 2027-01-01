import math
import threading
import time
from collections import defaultdict

RETENTION_SECONDS = 86400


class LoginLimiter:
    def __init__(self) -> None:
        self._failures: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        recent = [t for t in self._failures.get(key, []) if now - t < RETENTION_SECONDS]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def retry_after(self, key: str, max_failures: int, window_seconds: int) -> int | None:
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._recent(key, now) if now - t < window_seconds]
            if len(recent) < max_failures:
                return None
            release_at = recent[len(recent) - max_failures] + window_seconds
            return max(1, math.ceil(release_at - now))

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._recent(key, now)
            self._failures[key].append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


login_limiter = LoginLimiter()

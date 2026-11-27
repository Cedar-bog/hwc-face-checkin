import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: int):
        self.limit = max(1, int(limit))
        self.window_seconds = max(1, int(window_seconds))
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            queue = self._events[key]
            while queue and now - queue[0] > self.window_seconds:
                queue.popleft()
            if len(queue) >= self.limit:
                return False
            queue.append(now)
            return True

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


class LoginLimiter:
    def __init__(self, max_failures: int = 5, window_seconds: int = 300):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _key(self, ip: str, username: str) -> str:
        return f"{ip}|{username.lower()}"

    def _prune(self, queue: deque[float], now: float) -> None:
        while queue and now - queue[0] > self.window_seconds:
            queue.popleft()

    def allow(self, ip: str, username: str) -> bool:
        key = self._key(ip, username)
        now = time.monotonic()
        with self._lock:
            queue = self._failures[key]
            self._prune(queue, now)
            return len(queue) < self.max_failures

    def record_failure(self, ip: str, username: str) -> None:
        key = self._key(ip, username)
        now = time.monotonic()
        with self._lock:
            queue = self._failures[key]
            self._prune(queue, now)
            queue.append(now)

    def reset(self, ip: str, username: str) -> None:
        with self._lock:
            self._failures.pop(self._key(ip, username), None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


login_limiter = LoginLimiter()


def get_checkin_limiter() -> SlidingWindowLimiter:
    from flask import current_app

    return current_app.extensions["checkin_limiter"]

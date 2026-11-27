import threading
from contextlib import contextmanager

from flask import current_app


class BusyError(Exception):
    pass


class ConcurrencyLimiter:
    def __init__(self, limit: int):
        self._semaphore = threading.BoundedSemaphore(max(1, int(limit)))

    def try_acquire(self) -> bool:
        return self._semaphore.acquire(blocking=False)

    def release(self) -> None:
        self._semaphore.release()

    @contextmanager
    def slot(self):
        if not self.try_acquire():
            raise BusyError()
        try:
            yield
        finally:
            self.release()


def get_frs_limiter() -> ConcurrencyLimiter:
    return current_app.extensions["frs_limiter"]

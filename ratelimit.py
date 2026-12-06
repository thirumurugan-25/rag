import threading
import time
from collections import defaultdict, deque

MAX_KEYS_BEFORE_CLEANUP = 5000


class RateLimiter:
    """Allow at most `limit` events per `window` seconds for each key."""

    def __init__(self, limit, window=60.0, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self.clock = clock
        self._events = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key="all"):
        now = self.clock()
        with self._lock:
            if len(self._events) > MAX_KEYS_BEFORE_CLEANUP:
                self._forget_idle_keys(now)
            events = self._events[key]
            while events and now - events[0] >= self.window:
                events.popleft()
            if len(events) >= self.limit:
                return False
            events.append(now)
            return True

    def _forget_idle_keys(self, now):
        for key in list(self._events):
            events = self._events[key]
            while events and now - events[0] >= self.window:
                events.popleft()
            if not events:
                del self._events[key]
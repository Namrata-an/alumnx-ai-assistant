"""Rate limits that protect the shared Gemini budget."""
import threading
import time
from collections import defaultdict, deque


class SlidingWindow:
    """Allows `limit` events in any `seconds` long window, for each key."""

    def __init__(self, limit, seconds):
        self.limit, self.seconds = limit, seconds
        self.events = defaultdict(deque)
        self.lock = threading.Lock()

    def wait_time(self, key="all"):
        """Record the event and return 0, or return how long to wait."""
        now = time.monotonic()
        with self.lock:
            events = self.events[key]
            while events and events[0] <= now - self.seconds:
                events.popleft()
            if len(events) < self.limit:
                events.append(now)
                return 0
            return events[0] + self.seconds - now

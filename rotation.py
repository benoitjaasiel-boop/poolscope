"""One per process. Only the credentialed adapter refreshes historical results."""
import threading
import time
from provider import Study, TTL

REFRESH_AT = TTL - 3600
DENIALS = {"HTTP 401", "HTTP 403", "Analyst configuration missing"}


class Rotation:
    def __init__(self, mode, factory=Study):
        self.mode = mode
        self.factory = factory
        self.active = factory(mode)
        self.lock = threading.Lock()
        self.stage = "initial"
        self.failures = 0
        self.next_at = None
        self.stop = threading.Event()

    def run(self):
        # First collection publishes the two featured comparisons immediately.
        self.collect(initial=True)
        while not self.stop.is_set():
            with self.lock:
                due = self.next_at
                expiry = self.active.born + TTL
            if due is None:
                if not self.stop.wait(max(0, expiry - time.monotonic())):
                    self.view("/api/status")  # release in-memory outputs even if idle
                return
            if expiry < due and time.monotonic() < expiry:
                if self.stop.wait(expiry - time.monotonic()):
                    return
                self.view("/api/status")
            if self.stop.wait(max(0, due - time.monotonic())):
                return
            self.collect()

    def collect(self, initial=False):
        # No browser request enters this method. A single worker performs all I/O.
        with self.lock:
            if not initial and (self.mode != "analyst" or self.stage in ("initial","checking","blocked")):
                return
            candidate = self.active if initial else self.factory(self.mode)
            self.next_at = None
            if not initial:
                self.stage = "checking"
        candidate.run()
        ready = candidate.readiness(full=True)
        with self.lock:
            if self.mode != "analyst":
                self.stage = "once"
                return
            statuses = {item["status"] for item in candidate.calls}
            if statuses & DENIALS:
                # A rejected key must not keep a previous result accessible.
                with candidate.mutex:
                    candidate.results.clear()
                    candidate.phase = "failed"
                    candidate.notice = "Source access unavailable"
                self.active = candidate
                self.stage = "blocked"
            elif ready:
                self.active = candidate
                self.stage = "current"
                self.failures = 0
                self.next_at = candidate.born + REFRESH_AT
            else:
                self.failures += 1
                # Preserve the last usable generation with its original expiration.
                # Never combine pools or assign a new timestamp to that generation.
                self.stage = "delayed"
                delay = (600,1200,3600)[min(self.failures-1,2)]
                if "HTTP 429" in statuses:
                    hint = candidate.rate_wait or 75
                    if hint > 86400 or hint == 301:
                        self.stage = "blocked"
                        return
                    delay = max(3600, hint, delay)
                self.next_at = time.monotonic() + delay

    def readiness(self, full=False):
        with self.lock:
            return self.active.readiness(full=full)

    def view(self, path):
        with self.lock:
            result = self.active.view(path)
            if path in ("/api/status","/api/study"):
                result["refresh"] = self.stage
                result["expiresIn"] = max(0, int(self.active.born + TTL - time.monotonic()))
            return result

"""Tiny in-process scheduler for reminders and the proactive loop."""

from __future__ import annotations

import heapq
import itertools
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(order=True)
class Job:
    due: float
    seq: int
    callback: Callable[[], None] = field(compare=False)
    label: str = field(default="", compare=False)
    every: float | None = field(default=None, compare=False)


class Scheduler:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._heap: list[Job] = []
        self._seq = itertools.count()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.clock = clock

    def at(self, when: float, callback: Callable[[], None], label: str = "") -> Job:
        job = Job(when, next(self._seq), callback, label)
        with self._lock:
            heapq.heappush(self._heap, job)
        return job

    def every(self, seconds: float, callback: Callable[[], None], label: str = "") -> Job:
        job = Job(self.clock() + seconds, next(self._seq), callback, label, every=seconds)
        with self._lock:
            heapq.heappush(self._heap, job)
        return job

    def pending(self) -> list[Job]:
        with self._lock:
            return sorted(self._heap)

    def run_due(self) -> int:
        """Run every job that is due now. Returns how many ran."""
        ran = 0
        now = self.clock()
        while True:
            with self._lock:
                if not self._heap or self._heap[0].due > now:
                    break
                job = heapq.heappop(self._heap)
                if job.every:
                    heapq.heappush(self._heap, Job(now + job.every, next(self._seq),
                                                   job.callback, job.label, job.every))
            job.callback()
            ran += 1
        return ran

    def start(self, tick: float = 1.0) -> None:
        if self._thread:
            return

        def loop() -> None:
            while not self._stop.wait(tick):
                self.run_due()

        self._thread = threading.Thread(target=loop, daemon=True, name="vision-scheduler")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

"""Compressed time: decouple sim ticks from real time."""
import time
from datetime import datetime, timedelta

# Mapping: 1 sim tick = COMPRESSED_SECONDS of real-world? We define conversion.
SECONDS_PER_TICK = 0.0  # sim runs as fast as possible; real elapsed tracked separately

class TimeCompression:
    def __init__(self):
        self.start_real = time.time()
        self.start_tick = 0

    def tick_to_real_date(self, tick, base_year=0):
        # 1 tick = 1 hour sim time? Let's say 24 ticks = 1 day, 365 days = 1 year
        hours = tick
        days = hours / 24.0
        years = days / 365.0
        # map to a calendar starting year 0 (genesis)
        total_days = int(days)
        y = base_year + total_days // 365
        rem = total_days % 365
        m = rem // 30 + 1
        d = rem % 30 + 1
        return f"Year {y}, month {m}, day {d}"

    def real_elapsed(self):
        return time.time() - self.start_real

    def sim_speed(self, current_tick):
        real = self.real_elapsed()
        if real <= 0:
            return 0.0
        return current_tick / real  # ticks per real second

    def generation_boundary(self, tick, ticks_per_gen=2000):
        return tick // ticks_per_gen
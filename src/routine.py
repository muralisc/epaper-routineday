"""The day model shared by every routine display.

Keep this in step with the other copies:
  - muralisc.github.io  day/index.html
  - routine-watch       Sources/RoutineCore/Schedule.swift
  - private             bin/tmux_status.sh

Six blocks, back to back round the clock. Defaults:
  sleep     22:00 - 05:30   counts down to wake
  exercise  05:30 - 06:00   move until 06:00
  morning   06:00 - 09:30   work starts 09:30
  work      09:30 - 18:30   stop work at 18:30
  evening   18:30 - 21:00   wind-down at 21:00
  wind down 21:00 - 22:00   lights out 22:00
Bed is wake minus sleep; wind-down starts `wind` before bed.
"""
import datetime
from dataclasses import dataclass

DAY = 24 * 60


@dataclass(frozen=True)
class Phase:
    id: str
    name: str
    start: int      # minutes after midnight
    end: int        # may be smaller than start (sleep wraps midnight)
    target: str     # what the countdown runs to, e.g. "stop work at"
    short: str      # one word, e.g. "stop"

    @property
    def minutes(self):
        return (self.end - self.start) % DAY

    def contains(self, minute):
        return (minute - self.start) % DAY < self.minutes


@dataclass(frozen=True)
class Schedule:
    wake: int = 5 * 60 + 30
    exercise: int = 30          # minutes
    start: int = 9 * 60 + 30    # work start
    end: int = 18 * 60 + 30     # work end
    wind: int = 60              # minutes of wind-down before bed
    sleep: int = 450            # minutes

    @property
    def bed(self):
        return (self.wake - self.sleep) % DAY

    @property
    def wind_down(self):
        return (self.bed - self.wind) % DAY

    @property
    def phases(self):
        ex_end = (self.wake + self.exercise) % DAY
        return [
            Phase('sleep', 'sleep', self.bed, self.wake, 'wake at', 'wake'),
            Phase('exercise', 'exercise', self.wake, ex_end, 'move until', 'done'),
            Phase('morning', 'morning', ex_end, self.start, 'work starts', 'work'),
            Phase('work', 'work', self.start, self.end, 'stop work at', 'stop'),
            Phase('evening', 'evening', self.end, self.wind_down, 'wind-down at', 'wind-down'),
            Phase('wind', 'wind down', self.wind_down, self.bed, 'lights out', 'bed'),
        ]

    def is_valid(self):
        """True when the blocks follow each other without overlapping."""
        ps = self.phases
        return (sum(p.minutes for p in ps) == DAY
                and all(p.minutes > 0 for p in ps if p.id in ('sleep', 'work')))

    def phase_at(self, minute):
        minute %= DAY
        return next((p for p in self.phases if p.contains(minute)), self.phases[0])

    def status(self, now):
        """(phase, seconds left, seconds elapsed) at datetime `now`."""
        secs = now.hour * 3600 + now.minute * 60 + now.second
        p = self.phase_at(secs // 60)
        into = ((secs // 60 - p.start) % DAY) * 60 + secs % 60
        return p, p.minutes * 60 - into, into


def label(minutes):
    m = minutes % DAY
    return f"{m // 60:02d}:{m % 60:02d}"


def duration(seconds):
    """'4h 07m', or '37m' under an hour."""
    m = max(0, int(seconds)) // 60
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def parse_hhmm(s):
    """'0930', '930' or '09:30' -> minutes after midnight."""
    t = s.replace(':', '', 1).zfill(4)
    if not (len(t) == 4 and t.isdigit() and int(t[:2]) < 24 and int(t[2:]) < 60):
        raise ValueError(f"bad time {s!r}: use HHMM, e.g. 0930")
    return int(t[:2]) * 60 + int(t[2:])


if __name__ == '__main__':
    s = Schedule()
    now = datetime.datetime.now()
    p, left, _ = s.status(now)
    print(f"{p.name}: {duration(left)} until {p.target} {label(p.end)}")

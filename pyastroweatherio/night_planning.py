"""Plans the coming night: the best imaging window and when dew becomes a risk.

The functions work on hourly samples. A sample at time t stands for the hour
[t, t + 1h). Only the part of an hour that lies within astronomical darkness counts,
so a window can start or end at dusk or dawn instead of on the full hour.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

SAMPLE_DURATION = timedelta(hours=1)


@dataclass(frozen=True)
class HourlySample:
    """Forecast values for one hour."""

    time: datetime
    condition: int
    dew_spread: float


@dataclass(frozen=True)
class ImagingWindow:
    """A contiguous period of good conditions during astronomical darkness."""

    start: datetime
    end: datetime
    condition: int  # average condition percentage of the hours in the window

    @property
    def duration(self) -> timedelta:
        return self.end - self.start


def _clip(sample: HourlySample, night_start: datetime, night_end: datetime, now: datetime):
    """Returns the part of the sample's hour within the night and not in the past."""

    start = max(sample.time, night_start, now)
    end = min(sample.time + SAMPLE_DURATION, night_end)
    if start >= end:
        return None
    return start, end


def find_imaging_window(
    samples: list[HourlySample],
    night_start: datetime,
    night_end: datetime,
    threshold: int,
    now: datetime,
) -> ImagingWindow | None:
    """Returns the longest period from now until the end of the night with conditions of
    at least threshold. Of two equally long periods the earlier one wins."""

    best = None
    run = []  # (start, end, condition) of consecutive good hours

    def close_run():
        nonlocal best, run
        if run:
            window = ImagingWindow(
                start=run[0][0],
                end=run[-1][1],
                condition=round(sum(c for _, _, c in run) / len(run)),
            )
            if best is None or window.duration > best.duration:
                best = window
        run = []

    for sample in sorted(samples, key=lambda s: s.time):
        clipped = _clip(sample, night_start, night_end, now)
        if clipped is None:
            continue
        start, end = clipped
        contiguous = run and run[-1][1] == start
        if sample.condition >= threshold:
            if run and not contiguous:
                close_run()
            run.append((start, end, sample.condition))
        else:
            close_run()
    close_run()

    return best


def keep_window_start(
    previous: ImagingWindow | None,
    current: ImagingWindow | None,
    now: datetime,
) -> ImagingWindow | None:
    """Keeps the start of a window that is already running.

    The forecast starts at the current hour, so the hours of a running window that lie
    in the past are missing. Without this, the start of a running window would move
    forward with every update.
    """

    if previous is None or current is None:
        return current
    if previous.start <= now < previous.end and previous.start < current.start <= now:
        return ImagingWindow(start=previous.start, end=current.end, condition=current.condition)
    return current


def find_dew_risk_from(
    samples: list[HourlySample],
    night_start: datetime,
    night_end: datetime,
    threshold: float,
    now: datetime,
) -> datetime | None:
    """Returns when the spread between temperature and dew point first drops below
    threshold during the rest of the night."""

    for sample in sorted(samples, key=lambda s: s.time):
        clipped = _clip(sample, night_start, night_end, now)
        if clipped is not None and sample.dew_spread < threshold:
            return clipped[0]
    return None

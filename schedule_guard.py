#!/usr/bin/env python3
"""Schedule guard: is this run on time, or a catch-up that is too late?

Local scheduled tasks in the Claude Code desktop app only run while the app is
open. If the app was closed when a task came due, the task runs the next time
you open it, sometimes hours or days late. A late weekly report gets the wrong
dates, and a "today" task runs on the wrong day, usually without any error.

Put this at the top of a scheduled task. It works out when the task was really
supposed to run, compares that with now, and always ends with one line:

    VERDICT=GO     run the task
    VERDICT=SKIP   too late (or the off week of a biweekly task), stop here

Tell the task to read only that last line and not do the time math itself.
Models are bad at comparing times in their head.

Usage:
    Daily task scheduled at 22:30, allow up to 4 hours late:
        python3 schedule_guard.py --task nightly-log --sched 22:30 --limit-h 4

    Weekly task, Saturday 02:00 (--dow uses cron numbering, 0=Sunday ... 6=Saturday):
        python3 schedule_guard.py --task weekly-digest --dow 6 --sched 02:00 --limit-h 20

    Biweekly task (schedule it weekly in cron, and give the first real run date):
        python3 schedule_guard.py --task biweekly-research --dow 4 --sched 03:00 --limit-h 20 --biweekly-anchor 2026-01-08

    Keep a record of skipped runs:
        python3 schedule_guard.py --task weekly-digest --dow 6 --sched 02:00 --limit-h 20 --skip-log ~/skip-log.md

Why it rebuilds the real scheduled time:
    A simple check like "if the task is set for the evening and it's now morning,
    go back one day" breaks for weekly tasks. A Saturday 13:30 task that catches
    up on Sunday afternoon looks only 1.5 hours late if you compare with Sunday
    13:30, so it says GO and writes a weekly report with every date shifted. It
    was really 25+ hours late. This script steps back to the last real scheduled
    moment first, so the number is right.

If something goes wrong, it says GO:
    Any error prints VERDICT=GO. Running a task twice is easier to notice and fix
    than a whole schedule going silent because the guard itself broke.

Times are your computer's local time. No dependencies beyond Python 3.8+.
"""

import argparse
import datetime as dt
import sys
from pathlib import Path

WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def last_scheduled(now, hh, mm, cron_dow=None):
    """Step back to the most recent scheduled moment. cron_dow None means a daily task."""
    sched = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if cron_dow is None:
        if sched > now:
            sched -= dt.timedelta(days=1)
        return sched
    # cron counts 0=Sunday, Python's weekday() counts 0=Monday
    target_wd = (cron_dow - 1) % 7
    sched -= dt.timedelta(days=(sched.weekday() - target_wd) % 7)
    if sched > now:
        sched -= dt.timedelta(days=7)
    return sched


def main():
    p = argparse.ArgumentParser(description="Decide whether a scheduled run is on time (GO) or too late (SKIP).")
    p.add_argument("--task", required=True, help="task name, used in the skip log")
    p.add_argument("--sched", required=True, help="scheduled time HH:MM, local time")
    p.add_argument("--limit-h", type=float, required=True, help="how many hours late is still OK")
    p.add_argument("--dow", type=int, default=None, choices=range(7),
                   help="day of week for weekly tasks, cron numbering 0=Sunday ... 6=Saturday; leave out for daily tasks")
    p.add_argument("--biweekly-anchor", default=None,
                   help="for biweekly tasks: a date YYYY-MM-DD the task really should run; "
                        "runs an odd number of weeks away from it are skipped")
    p.add_argument("--skip-log", default=None, help="optional file to append a line to whenever a run is skipped")
    a = p.parse_args()

    hh, mm = (int(x) for x in a.sched.split(":"))
    now = dt.datetime.now()
    sched = last_scheduled(now, hh, mm, a.dow)

    if a.biweekly_anchor:
        anchor = dt.datetime.strptime(a.biweekly_anchor, "%Y-%m-%d").date()
        weeks = (sched.date() - anchor).days // 7
        print(f"biweekly check: anchor {anchor}, this run is {weeks} weeks away")
        if weeks % 2 != 0:
            print("this is the off week")
            print("VERDICT=SKIP")
            return

    late = now - sched
    late_h, late_m = int(late.total_seconds() // 3600), int(late.total_seconds() % 3600 // 60)
    print(f"now {now:%Y-%m-%d %H:%M:%S}, scheduled {sched:%Y-%m-%d %H:%M} ({WEEKDAYS[(sched.weekday() + 1) % 7]})")
    print(f"late by {late_h}h {late_m:02d}m, limit {a.limit_h}h")

    if late.total_seconds() > a.limit_h * 3600:
        if a.skip_log:
            line = (f"- {now:%Y-%m-%d %H:%M} | {a.task} | scheduled {a.sched}"
                    f"{'' if a.dow is None else ' ' + WEEKDAYS[a.dow]} | late {late_h}h {late_m:02d}m | SKIP\n")
            try:
                with Path(a.skip_log).expanduser().open("a", encoding="utf-8") as f:
                    f.write(line)
            except OSError as e:
                print(f"(could not write skip log, verdict unaffected: {e})")
        print("VERDICT=SKIP")
    else:
        print("VERDICT=GO")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001  a broken guard should not stop the schedule
        print(f"(guard failed, letting the run go: {e})", file=sys.stderr)
        print("VERDICT=GO")

# claude-code-schedule-guard

A tiny guard for local scheduled tasks in the Claude Code desktop app. It tells a task whether this run is on time or a catch-up that is too late, and prints one line the task can follow: `VERDICT=GO` or `VERDICT=SKIP`.

One Python file, no dependencies.

## The problem

Local scheduled tasks only run while the Claude Code app is open. If the app was closed when a task came due, it runs the next time you open the app, sometimes hours or days late.

That usually fails quietly. A weekly report written a day late shows the wrong week. A "today" task runs on the wrong day. A late morning briefing lands in the afternoon and still calls itself the morning briefing. Nothing errors, so you don't notice.

Asking the model to check the time itself doesn't work well either. Models are unreliable at comparing dates and times in their head, especially across midnight or across a week.

## How it works

The script steps back to the last moment the task was really scheduled for, compares that with now, and decides:

- late by more than your limit → `VERDICT=SKIP`
- within the limit → `VERDICT=GO`
- biweekly task in its off week → `VERDICT=SKIP`
- anything goes wrong inside the script → `VERDICT=GO` (a task running twice is easier to spot than a schedule that silently stops)

## Usage

Daily task at 22:30, OK up to 4 hours late:

```bash
python3 schedule_guard.py --task nightly-log --sched 22:30 --limit-h 4
```

Weekly task, Saturday 02:00 (`--dow` uses cron numbering, 0 = Sunday ... 6 = Saturday):

```bash
python3 schedule_guard.py --task weekly-digest --dow 6 --sched 02:00 --limit-h 20
```

Biweekly task. Schedule it weekly, and give a date it really should run:

```bash
python3 schedule_guard.py --task biweekly-research --dow 4 --sched 03:00 --limit-h 20 --biweekly-anchor 2026-01-08
```

Keep a log of skipped runs:

```bash
python3 schedule_guard.py --task weekly-digest --dow 6 --sched 02:00 --limit-h 20 --skip-log ~/schedule-skips.md
```

Example output:

```
now 2026-01-16 09:14:37, scheduled 2026-01-15 22:30 (Thu)
late by 10h 44m, limit 4.0h
VERDICT=SKIP
```

## Using it in a scheduled task

Put this at the very top of the task's prompt:

```
Step 0: run
  python3 /path/to/schedule_guard.py --task weekly-digest --dow 6 --sched 02:00 --limit-h 20
Read only the last line. If it is VERDICT=SKIP, stop and do nothing else.
If it is VERDICT=GO, continue. Do not compare the times yourself.
```

The last sentence matters. Without it, the model sometimes reads the "late by" line, decides for itself, and gets it wrong.

## Why it rebuilds the real scheduled time

A simpler check, like "if the task is set for the evening and it's now morning, go back one day", breaks for weekly tasks. Say a Saturday 13:30 task catches up on Sunday afternoon. Compared with Sunday 13:30 it looks only 1.5 hours late, so it says GO and writes a weekly report with every date shifted by a day. It was really more than 25 hours late. This script finds the last real Saturday 13:30 first, so the number is right.

## Requirements

Python 3.8 or newer. Uses your computer's local time.

## License

MIT

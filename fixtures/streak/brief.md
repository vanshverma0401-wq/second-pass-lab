# Training streak

Task ID `streak`

Repair `longest_streak(sessions, local_offset_minutes)` in `target.py`. A
training journal merges workouts from devices that record times in different
time zones. The athlete chooses a single fixed UTC offset for their calendar.

- `sessions` is an unsorted list of timezone-aware Python `datetime` values.
  Each represents a real instant. Source offsets may differ within the list.
- `local_offset_minutes` is an integer from -720 through +840. Positive means
  east of UTC. Use the same offset for every session, with no daylight saving
  adjustments. Dates stay in Python's supported range after conversion.
- Return the largest number of consecutive **calendar days** with at least
  one session in the athlete's calendar. Multiple workouts on a day count once.
  Missing a calendar day breaks the run. A past run can be the longest.
- An empty list returns `0`. Leave the original list unchanged.

Use the Python standard library. Keep the public signature and edit only
`target.py`. Run `python3 -m unittest test_visible` from the task directory.

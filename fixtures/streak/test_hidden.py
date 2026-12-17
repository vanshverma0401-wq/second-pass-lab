"""Independent checks for calendar continuity and timestamp conversion."""

import unittest
from datetime import datetime

from target import longest_streak


def workouts(*timestamps):
    return [datetime.fromisoformat(stamp) for stamp in timestamps]


class StreakChecks(unittest.TestCase):
    def test_two_workouts_in_middle_of_run(self):
        sessions = workouts("2024-04-10T10:00+00:00", "2024-04-09T16:00+00:00",
                            "2024-04-11T06:00+00:00", "2024-04-10T20:30+00:00")
        original = sessions.copy()
        self.assertEqual(longest_streak(sessions, 0), 3)
        self.assertEqual(sessions, original)

    def test_same_instant_from_two_devices(self):
        sessions = workouts("2024-07-01T22:00-04:00", "2024-07-02T02:00+00:00")
        self.assertEqual(longest_streak(sessions, 0), 1)

    def test_mixed_offsets_span_midnight(self):
        sessions = workouts("2024-09-04T03:30+04:00", "2024-09-04T04:30+04:00",
                            "2024-09-05T09:00+02:00")
        self.assertEqual(longest_streak(sessions, 0), 3)

    def test_forty_five_minute_offset_across_new_year(self):
        sessions = workouts("2023-12-31T19:14+01:00", "2023-12-31T19:15+01:00")
        self.assertEqual(longest_streak(sessions, 345), 2)

    def test_westward_shift_crosses_leap_day(self):
        sessions = workouts("2024-02-29T04:30+00:00", "2024-02-29T06:30+00:00",
                            "2024-03-01T07:30+00:00")
        self.assertEqual(longest_streak(sessions, -300), 3)

    def test_elapsed_time_does_not_define_a_calendar_streak(self):
        sessions = workouts("2024-12-01T23:59+00:00", "2024-12-02T00:01+00:00",
                            "2024-12-04T00:00+00:00")
        self.assertEqual(longest_streak(sessions, 0), 2)

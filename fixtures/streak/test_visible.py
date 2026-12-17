"""Public examples for the training calendar."""

import unittest
from datetime import datetime, timezone

from target import longest_streak


class StreakExamples(unittest.TestCase):
    def test_no_sessions(self):
        self.assertEqual(longest_streak([], 0), 0)

    def test_one_workout(self):
        sessions = [datetime(2024, 6, 1, 11, tzinfo=timezone.utc)]
        self.assertEqual(longest_streak(sessions, 0), 1)

    def test_best_run_precedes_a_gap(self):
        sessions = [datetime(2024, 6, d, 9, tzinfo=timezone.utc)
                    for d in (8, 1, 3, 2)]
        self.assertEqual(longest_streak(sessions, 0), 3)

    def test_local_midnight_splits_two_utc_workouts(self):
        sessions = [datetime(2024, 6, 1, h, tzinfo=timezone.utc)
                    for h in (17, 19)]
        self.assertEqual(longest_streak(sessions, 330), 2)

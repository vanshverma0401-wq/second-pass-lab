"""Public examples for timeline navigation."""

import unittest

from target import seek_frame


class SeekExamples(unittest.TestCase):
    def test_empty_recording(self):
        self.assertIsNone(seek_frame([], 0))

    def test_before_first_frame(self):
        self.assertIsNone(seek_frame([2, 5, 9], -1))

    def test_between_rendered_frames(self):
        self.assertEqual(seek_frame([2, 5, 9], 7), 1)

    def test_after_recording(self):
        self.assertEqual(seek_frame([2, 5, 9], 20), 2)

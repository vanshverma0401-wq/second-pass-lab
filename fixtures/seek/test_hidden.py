"""Independent boundary checks for frame lookup."""

import unittest

from target import seek_frame


class SeekChecks(unittest.TestCase):
    def test_origin(self):
        self.assertEqual(seek_frame([0, 4], 0), 0)

    def test_exact_middle(self):
        self.assertEqual(seek_frame([2, 6, 12], 6), 1)

    def test_last_frame_inclusive(self):
        self.assertEqual(seek_frame([2, 6, 12], 12), 2)

    def test_overlapping_frames_in_middle(self):
        ticks = [1, 3, 3, 3, 8]
        self.assertEqual(seek_frame(ticks, 3), 3)
        self.assertEqual(ticks, [1, 3, 3, 3, 8])

    def test_entire_recording_is_one_timestamp(self):
        self.assertEqual(seek_frame([10] * 64, 10), 63)

    def test_last_frame_of_final_burst(self):
        self.assertEqual(seek_frame([2, 5, 5], 5), 2)

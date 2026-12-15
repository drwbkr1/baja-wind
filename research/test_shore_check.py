"""Synthetic coastline cases. No roster, osmium or download required."""
import unittest

from shore_check import screen, segments


class ShoreTest(unittest.TestCase):
    def test_direction_and_projection(self):
        # A northbound segment has land to the west, including at southern Baja latitudes.
        coast = [((29, -115), (31, -115))]
        self.assertEqual(screen(30, -115.001, coast), ("land", 96))
        self.assertEqual(screen(30, -114.999, coast), ("water", 96))
        self.assertEqual(screen(30, -115.001, [(coast[0][1], coast[0][0])]), ("water", 96))
        self.assertEqual(screen(30, -115, coast), ("near", 0))

    def test_protect_short_gaps_and_clipped_ends(self):
        a, b = (30, -115), (31, -115)
        self.assertEqual(list(segments([a, a, None, b, a])), [(b, a)])
        self.assertEqual(screen(29.999, -115, [(a, b)]), ("vertex", 111))
        self.assertEqual(screen(30, -115, [(a, a)]), ("unmatched", None))
        self.assertEqual(screen(30, -115.03, [(a, b)]), ("unmatched", None))

    def test_near_line_and_conflicting_sides(self):
        west = ((29, -115.001), (31, -115.001))
        east = ((29, -114.999), (31, -114.999))
        closer = ((29, -114.9996), (31, -114.9996))
        for lines in ([west, east], [east, west]):
            self.assertEqual(screen(30, -115, lines), ("ambiguous", 96))
            self.assertEqual(screen(30, -115, [*lines, closer]), ("near", 39))
            self.assertEqual(screen(30, -115, [closer, *lines]), ("near", 39))

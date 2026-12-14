"""The display programs' log: each program its own file, and a line of code that repeats is held back."""

import logging
import os
import tempfile
import unittest

from fmofp_display.app import RepeatLimit, limit_fmofp_logging


def record(line=1, level=logging.WARNING, message="rain at %s", args=("here",)):
    return logging.LogRecord("root", level, "frozen.py", line, message, args, None)


class RepeatLimitTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.limit = RepeatLimit(limit=3, period_s=60.0, clock=lambda: self.now)

    def passed(self, count, **kwargs):
        return sum(self.limit.filter(record(**kwargs)) for _ in range(count))

    def test_a_line_is_held_to_its_limit_a_period(self):
        self.assertEqual(3, self.passed(1000))
        self.assertEqual(3, self.passed(1000, line=2), "another line has its own count")
        self.now += 60.0
        later = record()
        self.assertTrue(self.limit.filter(later))
        self.assertEqual("rain at here [997 more from this line were not logged]", later.getMessage())

    def test_errors_are_never_held_back(self):
        self.assertEqual(50, self.passed(50, level=logging.ERROR))

    def test_a_record_counts_once_however_many_handlers_see_it(self):
        records = [record() for _ in range(5)]
        for handler in range(2):
            self.assertEqual([True] * 3 + [False] * 2, [self.limit.filter(r) for r in records], handler)


class LimitLoggingTest(unittest.TestCase):
    def test_each_display_writes_its_own_file_and_the_shared_one_is_not_left_empty(self):
        folder = tempfile.mkdtemp(prefix="fmofp_log_")
        shared = os.path.join(folder, "DEBUG_20261213_000000.log")
        root = logging.Logger("test_root")
        handler = logging.FileHandler(shared, encoding="utf-8")
        root.addHandler(handler)
        self.addCleanup(handler.close)

        limit_fmofp_logging("radar", root)
        for _ in range(100):
            root.handle(record())

        self.assertFalse(os.path.exists(shared))
        with open(os.path.join(folder, "DEBUG_20261213_000000_radar.log"), encoding="utf-8") as f:
            self.assertEqual(5, len(f.read().splitlines()))


if __name__ == "__main__":
    unittest.main()

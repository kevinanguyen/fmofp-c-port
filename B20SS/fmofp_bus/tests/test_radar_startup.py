"""The radar computer's start-up report.

The real fmofp_radar, started with --quiet as the demo starts it, prints which radars start-up brought online
before anything else, and one line more when all five are; then, under the real fmofp_bc for a little over a
second, every radar reports NORMAL. A radar the report leaves out would stay INITIALIZING until its first mode
command (ofp/README.md, the radar computer).

Needs FMOFP_BC and FMOFP_RADAR (CI sets them).
"""

import os
import subprocess
import tempfile
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import TerminalState
from fmofp_bus.monitor import Monitor
from fmofp_bus.status import Status
from fmofp_bus.tests._support import STRICT, binary_env, free_port_base, needs

PORT_BASE = free_port_base(50600)
RADAR_RT = m.RdrWxStatus.RT
FRAMES = 60
SYNC_MODE_CODE = 17

STARTUP_LINES = [
    "radar: weather radar initialized",
    "radar: targeting radar initialized",
    "radar: SAR radar initialized",
    "radar: terrain-following radar initialized",
    "radar: AEWC radar initialized",
    "radar: all radars initialized",
]

STATUSES = (m.RdrWxStatus, m.RdrTgtStatus, m.RdrSarStatus, m.RdrTfrStatus, m.RdrAewcStatus)


@needs("FMOFP_BC", "FMOFP_RADAR")
class RadarStartupTest(unittest.TestCase):
    radar = None
    log = None
    monitor = None

    @classmethod
    def setUpClass(cls):
        cls.log_path = os.path.join(tempfile.mkdtemp(prefix="fmofp_radar_startup_"), "radar.log")
        try:
            cls.monitor = Monitor(PORT_BASE)
            assert cls.monitor.open() == Status.OK, "monitor port in use?"
            cls.log = open(cls.log_path, "w", encoding="utf-8")
            cls.radar = subprocess.Popen([os.environ["FMOFP_RADAR"], "--port-base", str(PORT_BASE), "--quiet"],
                                         stdout=cls.log, stderr=subprocess.STDOUT, env=binary_env())
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        if cls.radar is not None:
            cls.radar.kill()
            cls.radar.wait(timeout=10)
            cls.radar = None
        if cls.log is not None:
            cls.log.close()
            cls.log = None
        if cls.monitor is not None:
            cls.monitor.close()
            cls.monitor = None

    def lines_so_far(self):
        with open(self.log_path, encoding="utf-8", errors="replace") as f:
            return [line.rstrip() for line in f if line.strip()]

    def wait_for_lines(self, count, seconds=10.0):
        deadline = time.monotonic() + seconds
        lines = self.lines_so_far()
        while len(lines) < count and time.monotonic() < deadline and self.radar.poll() is None:
            time.sleep(0.05)
            lines = self.lines_so_far()
        return lines

    def test_1_the_report_comes_first_even_with_quiet(self):
        # The process flushes the report at once: it is in the file while the radar computer still runs.
        lines = self.wait_for_lines(len(STARTUP_LINES))
        self.assertIsNone(self.radar.poll(), lines)
        self.assertEqual(STARTUP_LINES, lines[:len(STARTUP_LINES)])

    def test_2_every_radar_is_normal_under_the_bus_controller(self):
        self.wait_for_lines(len(STARTUP_LINES))
        self.monitor.drain()
        bc = subprocess.Popen(
            [os.environ["FMOFP_BC"], "--rt", str(RADAR_RT), "--port-base", str(PORT_BASE), "--frames", str(FRAMES),
             *STRICT, "--timeout-ms", "20"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        records = self.monitor.read_until(lambda: bc.poll() is not None)
        output = bc.stdout.read()
        bc.stdout.close()
        self.assertEqual(0, bc.wait(timeout=60), output)
        frame = -1
        latest = {}
        for record in records:
            cw = record.command
            if cw.is_mode_code and cw.count_or_mode == SYNC_MODE_CODE:
                frame += 1
                continue
            if frame < 10 or not cw.transmit or cw.is_mode_code or cw.rt != RADAR_RT or not record.answered:
                continue
            for cls in STATUSES:
                if cw.subaddress == cls.SUBADDRESS:
                    status, msg = cls.decode(record.received)
                    self.assertEqual(Status.OK, status)
                    latest[cls.__name__] = msg.state
        self.assertEqual({cls.__name__: TerminalState.NORMAL for cls in STATUSES}, latest)


if __name__ == "__main__":
    unittest.main()

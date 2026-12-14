"""A partition that outlives its bus controller takes the next one's commands.

One fmofp_comms stays up while two controllers run one after the other, each sending a command under the same
number: the case that, until 2026-12-13, one time in a hundred lost the second controller's first command.

Needs FMOFP_BC and FMOFP_COMMS.
"""

import os
import subprocess
import tempfile
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import CommsCommand
from fmofp_bus.monitor import Monitor
from fmofp_bus.status import Status
from fmofp_bus.tests._support import STRICT, binary_env, free_port_base, needs

PORT_BASE = free_port_base(61750)
COMMS_RT = m.ComStatus.RT


@needs("FMOFP_BC", "FMOFP_COMMS")
class ControllerRestartTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="fmofp_restart_bc_")
        self.monitor = Monitor(PORT_BASE)
        self.assertEqual(Status.OK, self.monitor.open(), "monitor port in use?")
        self.addCleanup(self.monitor.close)
        comms = subprocess.Popen([os.environ["FMOFP_COMMS"], "--port-base", str(PORT_BASE), "--quiet"],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=binary_env())
        self.addCleanup(comms.stdout.close)
        self.addCleanup(comms.wait, 10)
        self.addCleanup(comms.kill)
        time.sleep(0.3)

    def run_controller(self, frequency):
        """One controller's life: tune the radio under command number 101, and the frequency the terminal then reports."""
        status, words = m.ComCmd(cmd_seq=101, command=CommsCommand.SET_RADIO_FREQUENCY, frequency=frequency).encode()
        self.assertEqual(Status.OK, status)
        script = os.path.join(self.folder, f"{int(frequency)}.txt")
        with open(script, "w", encoding="utf-8") as f:
            f.write(f"5 {COMMS_RT} {m.ComCmd.SUBADDRESS} " + " ".join(f"{w:04X}" for w in words) + "\n")
        bc = subprocess.Popen(
            [os.environ["FMOFP_BC"], "--rt", str(COMMS_RT), "--port-base", str(PORT_BASE), "--frames", "100",
             "--free-run", *STRICT, "--timeout-ms", "40", "--script", script],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        records = self.monitor.read_until(lambda: bc.poll() is not None)
        output = bc.communicate(timeout=60)[0]
        self.assertEqual(0, bc.returncode, output)
        reports = [r for r in records if r.command.transmit and not r.command.is_mode_code and r.command.rt == COMMS_RT
                   and r.command.subaddress == m.ComLinkStatus.SUBADDRESS and r.answered]
        self.assertTrue(reports)
        status, report = m.ComLinkStatus.decode(reports[-1].received)
        self.assertEqual(Status.OK, status)
        return report.frequency

    def test_the_second_controllers_command_is_taken_though_it_has_the_same_number(self):
        first = self.run_controller(243.0)
        self.assertEqual(243.0, first)
        second = self.run_controller(251.0)
        self.assertEqual(251.0, second)


if __name__ == "__main__":
    unittest.main()

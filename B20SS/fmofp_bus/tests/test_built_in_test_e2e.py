"""Every partition's built-in test can fail, end to end (production punch list H1).

The eighteen real partitions under the real fmofp_bc, with no plant: every one of them waits for its inputs and is
healthy, since missing inputs are not a fault. Then each is sent three datagrams it cannot use, which latches a
link fault: every one must say so in its TERM_STATUS, whatever state it is in.

Needs FMOFP_BC and the eighteen partitions (verify.sh and CI set them).
"""

import os
import socket
import subprocess
import time
import unittest

from fmofp_bus.icd import messages as m
from fmofp_bus.monitor import Monitor
from fmofp_bus.status import Status
from fmofp_bus.tests._support import STRICT, binary_env, free_port_base, needs

PORT_BASE = free_port_base(57500)
PARTITIONS = {
    "FMOFP_AVIONICS": m.AvnStatus.RT, "FMOFP_COMMS": m.ComStatus.RT, "FMOFP_ENGINE": m.EngStatus.RT,
    "FMOFP_ECS": m.EcsStatus.RT, "FMOFP_FCS": m.FcsStatus.RT, "FMOFP_MISSION": m.MsnStatus.RT,
    "FMOFP_NAV": m.NavSolution.RT, "FMOFP_POWER": m.PwrStatus.RT, "FMOFP_RADAR": m.RdrWxStatus.RT,
    "FMOFP_SENSOR": m.SnsStatus.RT, "FMOFP_FMS": m.FmsStatus.RT, "FMOFP_HYDRAULICS": m.HydStatus.RT,
    "FMOFP_AIRFRAME": m.AfrStatus.RT, "FMOFP_SURFACES": m.FsfStatus.RT, "FMOFP_DEFENSIVE": m.DefStatus.RT,
    "FMOFP_FDM": m.FdmStatus.RT, "FMOFP_CAS": m.CasAlerts.RT, "FMOFP_STORES": m.SmsStatus.RT,
}


@needs("FMOFP_BC", *PARTITIONS)
class EveryPartitionsBuiltInTest(unittest.TestCase):
    def setUp(self):
        self.monitor = Monitor(PORT_BASE)
        self.assertEqual(Status.OK, self.monitor.open(), "monitor port in use?")
        self.addCleanup(self.monitor.close)
        for name in PARTITIONS:
            process = subprocess.Popen([os.environ[name], "--port-base", str(PORT_BASE), "--quiet"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=binary_env())
            self.addCleanup(self._stop, process)
        time.sleep(0.6)

    @staticmethod
    def _stop(process):
        process.kill()
        process.wait(timeout=10)

    def health(self):
        """(healthy, bit_failed) of each terminal's last TERM_STATUS in a run of 120 frames."""
        self.monitor.drain()
        command = [os.environ["FMOFP_BC"], "--port-base", str(PORT_BASE), "--frames", "120", "--free-run", *STRICT,
                   "--timeout-ms", "40"]
        for rt in PARTITIONS.values():
            command += ["--rt", str(rt)]
        bc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=binary_env())
        records = self.monitor.read_until(lambda: bc.poll() is not None)
        output = bc.stdout.read()
        bc.stdout.close()
        self.assertEqual(0, bc.wait(timeout=60), output)
        last = {}
        for record in records:
            cw = record.command
            if (cw.transmit and not cw.is_mode_code and cw.subaddress == m.TermStatus.SUBADDRESS and record.answered):
                status, term = m.TermStatus.decode(record.received)
                self.assertEqual(Status.OK, status)
                last[cw.rt] = (term.healthy, term.bit_failed)
        return {name: last.get(rt) for name, rt in PARTITIONS.items()}

    def test_each_is_healthy_without_inputs_and_unhealthy_once_its_test_fails(self):
        self.assertEqual(len(PARTITIONS), len(set(PARTITIONS.values())), "eighteen terminals")
        self.assertEqual({name: (True, False) for name in PARTITIONS}, self.health())
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as junk:
            for rt in PARTITIONS.values():
                for _ in range(3):
                    junk.sendto(b"\x01\x02\x03", ("127.0.0.1", PORT_BASE + rt))
        time.sleep(0.2)
        self.assertEqual({name: (False, True) for name in PARTITIONS}, self.health())


if __name__ == "__main__":
    unittest.main()

"""The test monitor's read_until: every record datagram is kept, however slowly they are decoded."""

import socket
import unittest

from fmofp_bus.command_word import CommandWord, encode_command_word
from fmofp_bus.monitor import Monitor
from fmofp_bus.rt_process import LOOPBACK
from fmofp_bus.status import Status
from fmofp_bus.tests._support import free_port_base
from fmofp_bus.transport import Frame, FrameType, encode_frame

PORT_BASE = free_port_base(61250)


class ReadUntilTest(unittest.TestCase):
    def setUp(self):
        self.monitor = Monitor(PORT_BASE)
        self.assertEqual(Status.OK, self.monitor.open(), "monitor port in use?")
        self.sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(self.monitor.close)
        self.addCleanup(self.sender.close)

    def send(self, data):
        self.sender.sendto(data, (LOOPBACK, self.monitor.port))

    def record(self, transaction):
        status, word = encode_command_word(CommandWord(rt=5, transmit=True, subaddress=1, count_or_mode=1))
        self.assertEqual(Status.OK, status)
        status, data = encode_frame(Frame(FrameType.MONITOR, 0, transaction, [word]))
        self.assertEqual(Status.OK, status)
        return data

    def test_records_come_back_in_order_and_junk_between_them_stops_nothing(self):
        for transaction in range(1, 41):
            self.send(self.record(transaction))
            if transaction == 20:
                self.send(b"not a frame")
        records = self.monitor.read_until(lambda: True)
        self.assertEqual(list(range(1, 41)), [r.transaction for r in records])

    def test_what_arrives_while_the_bus_runs_is_kept(self):
        sent = []

        def done():
            if len(sent) == 5:
                return True
            sent.append(len(sent) + 1)
            self.send(self.record(sent[-1]))
            return False

        self.assertEqual([1, 2, 3, 4, 5], [r.transaction for r in self.monitor.read_until(done)])


if __name__ == "__main__":
    unittest.main()

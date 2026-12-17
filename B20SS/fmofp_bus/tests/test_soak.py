"""The soak test's bookkeeping (punch list C6): the process tree, the program names, the leak verdict, the
controller's closing line. The soak itself runs for hours (`py -m fmofp_demo.soak`) and is not part of the suite."""

import os
import tempfile
import unittest

from fmofp_demo import soak


class SoakBookkeepingTest(unittest.TestCase):
    def test_the_process_table_holds_this_process(self):
        table = soak.process_table()
        me = [row for row in table if row["pid"] == os.getpid()]
        self.assertEqual(1, len(me))
        self.assertGreater(me[0]["rss"], 1 << 20)
        self.assertGreater(me[0]["handles"], 0)

    def test_descendants_walk_the_tree_below_the_root_only(self):
        table = [{"pid": 1, "ppid": 0}, {"pid": 10, "ppid": 1}, {"pid": 11, "ppid": 10}, {"pid": 12, "ppid": 11},
                 {"pid": 20, "ppid": 2}]
        self.assertEqual({10, 11, 12}, {row["pid"] for row in soak.descendants(table, 1)})
        self.assertEqual([], soak.descendants(table, 12))

    def test_programs_are_named_by_executable_or_module(self):
        self.assertEqual("fmofp_fms", soak.label(r'"C:\b\partitions\fmofp_fms.exe" --port-base 51000 --quiet'))
        self.assertEqual("fmofp_bc", soak.label("/b/bc/fmofp_bc --rt 1 --report"))
        self.assertEqual("fmofp_nav", soak.label(r'"C:\my work\partitions\fmofp_nav.exe" --port-base 51000'))
        self.assertEqual("fmofp_nav", soak.label(r"C:\my work\partitions\fmofp_nav.exe --port-base 51000"))
        self.assertEqual("fmofp_plant", soak.label("python -m fmofp_plant --port-base 51000"))
        self.assertEqual("fmofp_display mfd", soak.label("python.exe -m fmofp_display mfd --port-base 51000"))
        self.assertEqual("python helper",
                         soak.label('python -c "from multiprocessing.spawn import spawn_main; spawn_main(1)"'))

    def test_a_flat_program_passes_and_a_growing_one_is_flagged(self):
        samples = []
        for minute in range(0, 61, 5):
            t = minute * 60.0
            samples.append({"t": t, "program": "flat", "rss": (50 << 20) + (minute % 3) * (1 << 20), "handles": 90})
            samples.append({"t": t, "program": "leaky", "rss": (50 << 20) + minute * (1 << 20), "handles": 90})
            samples.append({"t": t, "program": "handles", "rss": 50 << 20, "handles": 100 + minute * 10})
        verdict = soak.judge(samples, warmup_s=600.0)
        self.assertFalse(verdict["flat"]["leak"])
        self.assertTrue(verdict["leaky"]["leak"])
        self.assertTrue(verdict["handles"]["leak"])
        self.assertEqual(11, verdict["flat"]["samples"], "the warm-up's samples are left out")

    def test_two_processes_of_one_program_are_summed(self):
        samples = [{"t": 0.0, "program": "fmofp_display mfd", "rss": 30 << 20, "handles": 10},
                   {"t": 0.0, "program": "fmofp_display mfd", "rss": 20 << 20, "handles": 5}]
        verdict = soak.judge(samples, warmup_s=0.0)
        self.assertEqual(50 << 20, verdict["fmofp_display mfd"]["rss_start"])
        self.assertEqual(15, verdict["fmofp_display mfd"]["handles_start"])

    def test_the_controllers_closing_line_is_read(self):
        folder = tempfile.mkdtemp()
        self.assertIsNone(soak.controller_summary(folder))
        with open(os.path.join(folder, "bc.log"), "w", encoding="utf-8") as f:
            f.write("bc: frames=100 overruns=3 worst_frame_us=9000 aperiodic_sent=0\n"
                    "bc: frames=7500 overruns=4 worst_frame_us=12000 aperiodic_sent=5 monitor_failures=0\n")
        self.assertEqual({"frames": 7500, "overruns": 4, "worst_frame_us": 12000}, soak.controller_summary(folder))


if __name__ == "__main__":
    unittest.main()

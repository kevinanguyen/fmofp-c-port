"""The generated Python messages, pinned to the same ICD bit patterns as the C++ tests."""

import unittest

from fmofp_bus import word as w
from fmofp_bus.icd import blocks as b
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import ControlSurface, Ssm, TerminalState, WeatherMode
from fmofp_bus.status import Status


class GeneratedMessagesTest(unittest.TestCase):
    def test_version_and_table(self):
        self.assertEqual(1, m.ICD_MAJOR)
        self.assertEqual(40, m.ICD_MINOR)
        self.assertEqual(62, len(m.RELAYS))
        self.assertEqual(("PLANT_SENSORS", "BCAST_PLANT_SENSORS", 27, 1, 31, 20, 11, 50, (5, 7, 9, 12, 20, 21)),
                         tuple(m.RELAYS[0]))
        broadcast = [r for r in m.RELAYS if r.to_rt == 31]
        self.assertEqual(16, len(broadcast), "minus the energy maneuverability (v1.15), plus the mission status (v1.16)")
        self.assertEqual((9, 12, 13, 16), next(r.listeners for r in broadcast if r.to_id == "BCAST_MSN_STATUS"),
                         "the radar computer follows the mission phase (v1.29)")
        self.assertEqual(("PLANT_RF", "COM_RF", 27, 12, 2, 11, 7, 1, ()),
                         tuple(next(r for r in m.RELAYS if r.to_id == "COM_RF")))
        self.assertEqual(("PLANT_ESM", "DEF_ESM", 27, 13, 22, 11, 26, 5, ()),
                         tuple(next(r for r in m.RELAYS if r.to_id == "DEF_ESM")))
        self.assertEqual((22, 10, 14, 1), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                              for r in m.RELAYS if r.to_id == "EICAS_DEF_STATUS"),
                         "one consumer: the EICAS's own relay (v1.17)")
        self.assertEqual((11, 14, 16, 26), next(r.listeners for r in b.BLOCK_RELAYS if r.to_id == "BCAST_DEF_RWR_CONTACTS"),
                         "the PFD hears the contacts for the holographic threat ring (v1.27)")
        self.assertEqual((14, 16, 22, 26), next(r.listeners for r in b.BLOCK_RELAYS if r.to_id == "BCAST_RDR_FUSED_TRACKS"),
                         "the defensive systems terminal hears the fused tracks too (v1.17)")
        self.assertEqual(("PLANT_ESM", "SNS_ESM", 27, 13, 10, 11, 26, 5, ()),
                         tuple(next(r for r in m.RELAYS if r.to_id == "SNS_ESM")), "the intercepts' second consumer (v1.18)")
        self.assertEqual((10, 10, 14, 3), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                              for r in m.RELAYS if r.to_id == "EICAS_SNS_STATUS"))
        self.assertEqual({("SNS_SCAN", 13, 14)}, {(r.to_id, r.to_descriptor_subaddress, r.to_segment_subaddress)
                                                   for r in b.BLOCK_RELAYS if r.to_rt == 10})
        self.assertEqual(("PLANT_ELECTRICAL", "PWR_ELECTRICAL", 27, 16, 8, 11, 7, 1, ()),
                         tuple(next(r for r in m.RELAYS if r.to_id == "PWR_ELECTRICAL")), "the readings to the power terminal (v1.19)")
        self.assertEqual((8, 12, 27, 17), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                               for r in m.RELAYS if r.to_id == "PLANT_GEN_CMD"), "the generator hold to the plant")
        self.assertEqual((8, 10, 14, 4), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                              for r in m.RELAYS if r.to_id == "EICAS_PWR_STATUS"))
        self.assertEqual((2, 13, 13, 17), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                               for r in m.RELAYS if r.to_id == "MFD_COM_LINK_STATUS"))
        self.assertEqual(("FMS_ENERGY", "TSD_FMS_ENERGY", 12, 22, 16, 1, 6, 1, ()),
                         tuple(next(r for r in m.RELAYS if r.to_id == "TSD_FMS_ENERGY")))
        self.assertEqual((13, 15), next(r.listeners for r in broadcast if r.to_id == "BCAST_RDR_WX_STATUS"))
        self.assertEqual((11, 14, 16, 17, 26, 28), next(r.listeners for r in broadcast if r.to_id == "BCAST_FMS_STATUS"),
                         "the PFD, the EICAS, the TSD and, from v1.14, the SMS; the crew alerting (v1.25) and the "
                         "stores management (v1.26)")
        self.assertEqual((28, 10, 17, 1), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                               for r in m.RELAYS if r.to_id == "DSP_SMS_STORES"),
                         "the SMS display's own relay (v1.26)")
        self.assertEqual((28, 10, 13, 16), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                                for r in m.RELAYS if r.to_id == "MFD_SMS_STORES"),
                         "a second relay to the MFD for the holographic weapons pages (v1.27)")
        self.assertEqual((11, 13, 14, 26), next(r.listeners for r in broadcast if r.to_id == "BCAST_ENG_FUEL_STATUS"),
                         "the PFD hears the fuel for the holographic fuel state (v1.27)")
        self.assertEqual((3, 6, 9, 11, 13, 14, 16, 23), next(r.listeners for r in broadcast if r.to_id == "BCAST_FMS_FLIGHT_DATA"),
                         "the engine computer, the radar computer, the EICAS and the TSD listen too")
        self.assertEqual((5, 13, 14, 26), next(r.listeners for r in broadcast if r.to_id == "BCAST_ENG_ENGINE_STATUS"))
        self.assertEqual((13, 14, 15, 26), next(r.listeners for r in broadcast if r.to_id == "BCAST_RDR_WX_SCAN"))
        # The crew alerting terminal (v1.25): the second relay of four statuses, and its list to the EICAS alone.
        self.assertEqual({("CAS_DEF_STATUS", 22, 1), ("CAS_SNS_STATUS", 10, 3), ("CAS_PWR_STATUS", 8, 4),
                          ("CAS_HYD_STATUS", 19, 6)},
                         {(r.to_id, r.from_rt, r.to_subaddress) for r in m.RELAYS if r.to_rt == 26})
        self.assertEqual((26, 10, 14, 9), next((r.from_rt, r.from_subaddress, r.to_rt, r.to_subaddress)
                                               for r in m.RELAYS if r.to_id == "EICAS_CAS_ALERTS"))
        self.assertEqual(11, m.CasModeCmd.SUBADDRESS, "not 10: the terminal hears the envelope broadcast at 31/10")
        self.assertEqual(5, len([r for r in b.BLOCK_RELAYS if r.to_rt == 31]))
        self.assertEqual((13, 16), next(r.listeners for r in b.BLOCK_RELAYS if r.to_id == "BCAST_MSN_PLAN"))
        self.assertEqual({("MFD_RDR_TGT_TRACKS", 20, 21), ("MFD_RDR_AEWC_TRACKS", 22, 23), ("MFD_RDR_SAR_IMAGE", 26, 27)},
                         {(r.to_id, r.to_descriptor_subaddress, r.to_segment_subaddress)
                          for r in b.BLOCK_RELAYS if r.to_rt == 13})
        self.assertEqual(172, len(m.MESSAGES))
        self.assertIs(m.FcsAttitude, m.MESSAGE_CLASSES["FCS_ATTITUDE"])
        self.assertEqual(m.EVERY_TERMINAL, m.TermStatus.RT)

    def test_fcs_attitude_lands_where_the_table_says(self):
        msg = m.FcsAttitude(roll_ssm=Ssm.NORMAL, pitch_ssm=Ssm.NORMAL, yaw_ssm=Ssm.NORMAL, roll=45.0, pitch=-90.0)
        self.assertEqual((Status.OK, [0xFC00, 0x2000, 0xC000, 0x0000]), msg.encode())
        self.assertEqual((5, 12, "T", 4, 50), (m.FcsAttitude.RT, m.FcsAttitude.SUBADDRESS, m.FcsAttitude.DIRECTION,
                                               m.FcsAttitude.WORDS, m.FcsAttitude.RATE_HZ))

    def test_out_of_range_is_clamped_and_reported(self):
        status, words = m.FcsAttitude(roll=200.0).encode()
        self.assertEqual(Status.CLAMPED, status)
        self.assertEqual(0x7FFF, words[1])

    def test_defaults_are_fail_safe(self):
        status, words = m.FcsAttitude().encode()
        self.assertEqual(Status.OK, status)
        self.assertEqual([0, 0, 0, 0], words)
        self.assertEqual(Ssm.FAILURE_WARNING, m.FcsAttitude().roll_ssm)

    def test_term_status(self):
        msg = m.TermStatus(state=TerminalState.INITIALIZING, last_cmd_seq=0x42, healthy=True, icd_major=1)
        status, words = msg.encode()
        self.assertEqual(Status.OK, status)
        self.assertEqual([0xF042, 0x0001, 0x0000, 0x0100, 0x0000], words)
        status, back = m.TermStatus.decode(words)
        self.assertEqual(Status.OK, status)
        self.assertEqual(msg, back)

    def test_undefined_enum_is_rejected_both_ways(self):
        words = [(1 << 12) | (9 << 8), 0]
        self.assertEqual((Status.INVALID_ENUM, None), m.RdrWxStatus.decode(words))
        words = [(1 << 12) | (1 << 8), 0]
        status, back = m.RdrWxStatus.decode(words)
        self.assertEqual(Status.OK, status)
        self.assertEqual(WeatherMode.SURVEILLANCE, back.mode)
        self.assertEqual(Status.INVALID_ARGUMENT, m.RdrWxStatus(mode=9).encode()[0])
        self.assertEqual((Status.BAD_LENGTH, None), m.RdrWxStatus.decode([0]))

    def test_surface_command_in_hundredths_of_percent(self):
        msg = m.FcsSurfaceCmd(surface=ControlSurface.ELEVATOR, cmd_seq=3, position=-12.34)
        status, words = msg.encode()
        self.assertEqual(Status.OK, status)
        self.assertEqual([0x0203, w.to_twos(-1234, 16)], words)
        status, back = m.FcsSurfaceCmd.decode(words)
        self.assertAlmostEqual(-12.34, back.position)

    def test_nav_update_present_bits_and_unsigned_scales(self):
        msg = m.FmsNavUpdateCmd(altitude_present=True, heading_present=True, cmd_seq=0xAB, altitude=35000.0,
                                heading=270.0)
        self.assertEqual((Status.OK, [0xA0AB, 35000, 0, 0xC000, 0]), msg.encode())

    def test_layout_of_shares_words_not_address(self):
        cmd = m.DspRdrWxCmd()
        cmd.payload.requested_mode = WeatherMode.PRECIPITATION
        cmd.payload.cmd_seq = 9
        cmd.payload.range_km = 80.0
        cmd.payload.tilt = 2.5
        status, words = cmd.encode()
        self.assertEqual(Status.OK, status)
        self.assertEqual((15, 20, "T", 10), (m.DspRdrWxCmd.RT, m.DspRdrWxCmd.SUBADDRESS, m.DspRdrWxCmd.DIRECTION,
                                             m.DspRdrWxCmd.RATE_HZ))
        self.assertEqual((9, "R"), (m.RdrWxModeCmd.RT, m.RdrWxModeCmd.DIRECTION))
        status, as_radar = m.RdrWxModeCmd.decode(words)
        self.assertEqual(9, as_radar.cmd_seq)
        self.assertEqual(80.0, as_radar.range_km)
        self.assertEqual(Status.CLAMPED, m.RdrWxModeCmd().encode()[0])  # range_km min is 10

    def test_every_message_round_trips_and_decodes_zero_words(self):
        for info in m.MESSAGES:
            with self.subTest(message=info.id):
                status, back = info.cls.decode([0] * info.words)
                self.assertEqual(Status.OK, status)
                status, words = back.encode()
                self.assertIn(status, (Status.OK, Status.CLAMPED))
                self.assertEqual(info.words, len(words))
                status, again = info.cls.decode(words)
                self.assertEqual(Status.OK, status)
                self.assertEqual(words, again.encode()[1])


if __name__ == "__main__":
    unittest.main()

"""The display windows paint bus data with the real Python display classes, offscreen.

Skipped where PyQt6 or the FMOFP display code cannot be imported. The feeds
are given sample bus data through a fake terminal; the windows' pictures are
rendered to an image and must light up more than their standby pictures, with
no paint error.
"""

import logging
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:  # pragma: no cover - depends on the machine
    HAVE_QT = False

from fmofp_bus.icd import blocks as b
from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import (AewcMode, BitStatus, SarMode, ClearanceLevel, CountermeasuresState, FmsFlightMode, GcasStatus, ShearSeverity,
                                 Ssm, TargetingMode, TargetingState, TerminalState, TfrMode, WeaponsState, WeatherMode,
                                 DeliveryMode, MasterArm, ReleaseMode, StoreKind, StoreState)
from fmofp_bus.tests.test_display_feeds import (FakeTerminal, flight_payload, sample_aewc, sample_elevation, sample_fused, sample_sar_image,
                                                sample_link, sample_mission_status, sample_plan, sample_products,
                                                sample_tracks, sample_def_status, sample_rwr_contacts,
                                                sample_sns_status, sample_pwr_status, sample_hyd_status,
                                                sample_ecs_status, sample_avn_status)
from fmofp_display.flight_feed import FlightDataFeed
from fmofp_display.radar_feed import RadarFeed
from fmofp_display.systems_feed import SystemsFeed


def lit_pixels(image, step=2):
    n = 0
    for y in range(0, image.height(), step):
        for x in range(0, image.width(), step):
            if image.pixel(x, y) & 0xFFFFFF:
                n += 1
    return n


class StubTerminal(FakeTerminal):
    """A FakeTerminal with the few attributes the windows show in their status line."""
    rt = 15
    state = TerminalState.NORMAL
    syncs = 0

    def take_mode_request(self):
        return None

    def send(self, message):
        self.sent = getattr(self, "sent", []) + [message]

    def next_command_seq(self):
        return 1


@unittest.skipUnless(HAVE_QT, "PyQt6 is not installed")
class DisplayWindowsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fmofp_display import app
        app.bootstrap()
        try:
            from FMOFP.Interfaces.userInterface.displays.radar.radar_display_data_coordinator import (
                get_radar_display_data_coordinator)
        except Exception as exc:  # pragma: no cover - depends on the machine
            raise unittest.SkipTest(f"FMOFP display code not importable here: {exc}")
        cls.app = QApplication.instance() or QApplication([])
        cls.app_module = app
        cls.coordinator = get_radar_display_data_coordinator()

    def test_a_display_program_drops_the_display_codes_info_lines(self):
        """quiet_fmofp_logging (unit 30): the frozen display code logs every item it draws at INFO, 2 MB in three
        minutes for the MFD. The FMOFP logger is imported by now (setUpClass) and has put the root logger at DEBUG;
        the process-wide threshold is above it all the same, and warnings still pass."""
        root = logging.getLogger()
        self.assertTrue(root.isEnabledFor(logging.INFO), "FMOFP's logger leaves INFO on")
        try:
            self.app_module.quiet_fmofp_logging()
            self.assertFalse(root.isEnabledFor(logging.INFO))
            self.assertFalse(logging.getLogger("system").isEnabledFor(logging.DEBUG))
            self.assertTrue(root.isEnabledFor(logging.WARNING))
        finally:
            logging.disable(logging.NOTSET)
        self.assertTrue(root.isEnabledFor(logging.INFO), "the test process itself is left as it was")

    def test_the_radar_window_draws_both_radars_from_the_bus_data(self):
        terminal = StubTerminal()
        feed = RadarFeed(terminal, self.coordinator)
        window = self.app_module.RadarWindow(terminal, feed)
        window.resize(1200, 700)
        window.show()
        self.app.processEvents()
        window.tick()
        standby = lit_pixels(window.picture.grab().toImage())
        self.assertEqual(0, window.picture.paint_errors)

        terminal.put(m.BcastRdrWxStatus(payload=m.RdrWxStatus(state=TerminalState.NORMAL, mode=WeatherMode.SURVEILLANCE)))
        terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=3, mode=WeatherMode.SURVEILLANCE, range_km=200.0,
                                                        max_reflectivity=55.0)))
        terminal.put_block(b.BcastRdrWxProducts, sample_products(), 1)
        terminal.put(m.BcastRdrTfrStatus(payload=m.RdrTfrStatus(state=TerminalState.NORMAL, mode=TfrMode.TERRAIN_FOLLOWING)))
        terminal.put(m.BcastRdrTfrGuidance(payload=m.RdrTfrGuidance(
            clearance_ssm=Ssm.NORMAL, level=ClearanceLevel.CAUTION, mode=TfrMode.TERRAIN_FOLLOWING, commands_valid=True,
            min_clearance=600.0, commanded_altitude=4000.0, set_clearance=984.0)))
        terminal.put_block(b.BcastRdrTfrElevation, sample_elevation(), 2)
        terminal.put(m.BcastRdrTgtStatus(payload=m.RdrTgtStatus(state=TerminalState.NORMAL,
                                                              mode=TargetingMode.TARGET_SEARCH, track_count=4)))
        terminal.put(m.BcastRdrAewcStatus(payload=m.RdrAewcStatus(state=TerminalState.NORMAL, mode=AewcMode.AEWC_SEARCH,
                                                                track_count=9, stealth_tracks=2)))
        terminal.put(m.BcastRdrSarStatus(payload=m.RdrSarStatus(state=TerminalState.NORMAL, mode=SarMode.STRIPMAP,
                                                              scene_valid=True, nav_valid=True, image_seq=2)))
        window.tick()
        self.app.processEvents()
        active = lit_pixels(window.picture.grab().toImage())
        self.assertEqual(0, window.picture.paint_errors)
        self.assertGreater(active, standby * 2, f"standby {standby}, active {active}")
        self.assertEqual("SURVEILLANCE", window.picture._weather_mode_name)
        self.assertAlmostEqual(200.0 / 1.852, window.picture.weather.range_scale)
        self.assertIn("WX NORMAL SURVEILLANCE", window.status.text())
        self.assertIn("TFR NORMAL TERRAIN_FOLLOWING", window.status.text())
        self.assertIn("TGT NORMAL TARGET_SEARCH  4 tracks", window.status.text())
        self.assertIn("AEWC NORMAL AEWC_SEARCH  9 tracks (2 stealth)", window.status.text())
        self.assertIn("SAR NORMAL STRIPMAP  image 2", window.status.text())
        # The control panel sends commands through the terminal.
        window.findChildren(type(window.clearance))  # the spin box exists
        buttons = {button.text(): button for button in window.findChildren(self.app_module.QPushButton)}
        buttons["WINDSHEAR"].click()
        buttons["TFR_SEARCH"].click()
        buttons["TARGET_SEARCH"].click()
        window.lock_track.setValue(3)
        buttons["TARGET_TRACK"].click()
        buttons["AEWC_SEARCH"].click()
        window.sar_resolution.setValue(0.3)
        buttons["SPOTLIGHT"].click()
        sent = getattr(terminal, "sent", [])
        self.assertEqual(6, len(sent))
        self.assertEqual((WeatherMode.WINDSHEAR, TerminalState.NORMAL), (sent[0].payload.requested_mode,
                                                                          sent[0].payload.requested_state))
        self.assertEqual((TfrMode.TFR_SEARCH, 1000.0), (sent[1].payload.requested_mode, sent[1].payload.set_clearance))
        self.assertEqual((m.DspRdrTgtCmd, TargetingMode.TARGET_SEARCH, 0), (type(sent[2]), sent[2].payload.requested_mode,
                                                                          sent[2].payload.lock_track_id))
        self.assertEqual((TargetingMode.TARGET_TRACK, 3), (sent[3].payload.requested_mode, sent[3].payload.lock_track_id))
        self.assertEqual((m.DspRdrAewcCmd, AewcMode.AEWC_SEARCH, 90.0), (type(sent[4]), sent[4].payload.requested_mode,
                                                                      sent[4].payload.azimuth_end))
        self.assertEqual((m.DspRdrSarCmd, SarMode.SPOTLIGHT, 0.3), (type(sent[5]), sent[5].payload.requested_mode,
                                                                round(sent[5].payload.resolution, 6)))
        window.timer.stop()
        window.close()

    def test_the_pfd_window_draws_the_flight_data(self):
        terminal = StubTerminal()
        terminal.rt = 11
        feed = FlightDataFeed(terminal)
        window = self.app_module.PfdWindow(terminal, feed)
        window.show()
        self.app.processEvents()
        window.pfd.update_flight_data()
        empty = lit_pixels(window.pfd.grab().toImage())
        self.assertFalse(window.pfd.validity.is_valid("heading"), "nothing from the bus yet: every field invalid")
        terminal.put(m.BcastFmsFlightData(payload=m.FmsFlightData(
            roll_ssm=Ssm.NORMAL, pitch_ssm=Ssm.NORMAL, heading_ssm=Ssm.NORMAL, airspeed_ssm=Ssm.NORMAL,
            altitude_ssm=Ssm.NORMAL, vertical_speed_ssm=Ssm.NORMAL, g_ssm=Ssm.NORMAL, aoa_ssm=Ssm.NORMAL,
            mach_ssm=Ssm.NORMAL, energy_ssm=Ssm.NORMAL, flight_mode=FmsFlightMode.COMBAT, roll=-12.0, pitch=3.5,
            heading=275.0, airspeed=420.0, altitude=12345.0, vertical_speed=800.0, mach=0.71, g_force=1.3,
            angle_of_attack=4.0, energy_state=61.0)))
        terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(state=TerminalState.NORMAL, flight_mode=FmsFlightMode.COMBAT)))
        terminal.put(m.BcastFmsAttitudeStatus(payload=m.FmsAttitudeStatus(bank_limited=True)))
        window.pfd.update_flight_data()
        window.tick()
        self.app.processEvents()
        full = lit_pixels(window.pfd.grab().toImage())
        self.assertEqual(275.0, window.pfd.heading)
        self.assertEqual(12345.0, window.pfd.altitude)
        self.assertEqual("COMBAT", window.pfd.flight_mode)
        self.assertEqual(["BANK_ANGLE"], window.pfd.envelope_warnings)
        self.assertTrue(window.pfd.validity.is_valid("heading"))
        self.assertFalse(getattr(window.pfd, "_paint_error", False))
        self.assertNotEqual(empty, full)
        self.assertIn("FMS COMBAT", window.status.text())
        window.timer.stop()
        window.close()

    def test_the_mfd_window_draws_every_page_from_the_bus_data(self):
        from PyQt6.QtCore import QPoint, Qt
        from PyQt6.QtTest import QTest
        terminal = StubTerminal()
        terminal.rt = 13
        systems = SystemsFeed(terminal)
        radar = RadarFeed(terminal, self.coordinator)
        window = self.app_module.MfdWindow(terminal, radar, systems)
        try:
            window.show()
            self.app.processEvents()
            mfd = window.mfd
            pages = window._pages
            kinds = window._radar_types
            # The getters the pages import answer with the feed's stand-ins; the real module is still there for
            # anything else that asks.
            from FMOFP.Systems.flightControlSys.groundCollisionAvoidanceSys.groundCollisionAvoidanceSys import (
                GCAS, get_gcas)
            self.assertIs(systems.gcas, get_gcas())
            self.assertTrue(hasattr(GCAS, "_evaluate"))
            self.assertEqual((0.0, "UNKNOWN"), mfd._read_tfr_clearance())

            terminal.put(m.BcastFcsGcasAlerts(payload=m.FcsGcasAlerts(
                status=GcasStatus.WARNING, sink_rate=True, vertical_speed=-2500.0, altitude=1800.0,
                vertical_speed_ssm=Ssm.NORMAL, altitude_ssm=Ssm.NORMAL)))
            terminal.put(m.BcastFcsPerfStatus(payload=m.FcsPerfStatus(exceed_roll=True, g_ssm=Ssm.NORMAL, aoa_ssm=Ssm.NORMAL)))
            terminal.put(m.BcastFmsFlightData(payload=m.FmsFlightData(
                position_ssm=Ssm.NORMAL, roll_ssm=Ssm.NORMAL, altitude_ssm=Ssm.NORMAL, latitude=1.5, longitude=-2.25,
                altitude=5000.0, roll=-70.0)))
            for page in (pages.NAV, pages.SYSTEMS, pages.WEAPONS, pages.COMMS, pages.MISSION, pages.SETTINGS):
                mfd.current_page = page
                window.tick()
                mfd.update()
                self.app.processEvents()
                self.assertGreater(lit_pixels(mfd.grab().toImage()), 0, page.name)
                self.assertFalse(mfd._paint_error, page.name)
            self.assertIn("GCAS WARNING SINK RATE", window.status.text())
            self.assertIn("exceed roll", window.status.text())
            self.assertIn("pos 1.5000 -2.2500", window.status.text())

            # The Radar menu item, clicked as the pilot would: the weather picture, standby until the radar reports.
            title_height = mfd.height() / 12
            item_height = min((mfd.height() - title_height - 20) / len(mfd.pages), 40)
            QTest.mouseClick(mfd, Qt.MouseButton.LeftButton,
                             pos=QPoint(int(mfd.width() / 10), int(title_height + 10 + item_height * 1.5)))
            self.app.processEvents()
            self.assertEqual((pages.RADAR, kinds.WEATHER), (mfd.current_page, mfd.current_radar_type))
            window.tick()
            mfd.update()
            self.app.processEvents()
            standby = lit_pixels(mfd.grab().toImage())
            self.assertEqual("STANDBY", mfd.radar_data.mode.name)
            terminal.put(m.BcastRdrWxStatus(payload=m.RdrWxStatus(state=TerminalState.NORMAL, mode=WeatherMode.SURVEILLANCE)))
            terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=3, mode=WeatherMode.SURVEILLANCE, range_km=200.0,
                                                            max_reflectivity=55.0)))
            terminal.put_block(b.BcastRdrWxProducts, sample_products(), 1)
            window.tick()
            mfd.update()
            self.app.processEvents()
            active = lit_pixels(mfd.grab().toImage())
            self.assertFalse(mfd._paint_error)
            self.assertGreater(active, standby, f"standby {standby}, active {active}")
            self.assertEqual("SURVEILLANCE", mfd.radar_data.mode.name)
            self.assertAlmostEqual(200.0 / 1.852, mfd._current_radar_display.range_scale)
            applied = radar.blocks_applied

            # The terrain picture through the sub-menu's switch: the MFD empties the coordinator and builds a new
            # picture; the profile, mode and clearance come from the bus.
            terminal.put(m.BcastRdrTfrStatus(payload=m.RdrTfrStatus(state=TerminalState.NORMAL,
                                                                  mode=TfrMode.TERRAIN_FOLLOWING)))
            terminal.put(m.BcastRdrTfrGuidance(payload=m.RdrTfrGuidance(
                clearance_ssm=Ssm.NORMAL, level=ClearanceLevel.CAUTION, mode=TfrMode.TERRAIN_FOLLOWING,
                commands_valid=True, min_clearance=600.0, commanded_altitude=4000.0, set_clearance=984.0)))
            terminal.put_block(b.BcastRdrTfrElevation, sample_elevation(), 2)
            mfd.current_radar_type = kinds.TFR
            mfd._update_radar_type()
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual("TFRRadarDisplay", type(mfd._current_radar_display).__name__)
            self.assertEqual(window._terrain_modes["TRACK"], mfd.radar_data.mode)
            self.assertEqual(100, len(mfd.radar_data.tfr_data))
            clearance_m, level = mfd._read_tfr_clearance()
            self.assertAlmostEqual(600.0 * 0.3048, clearance_m)
            self.assertEqual("NORMAL", level, "the terrain page's health is the radar's (CAUTION is the clearance's level)")

            # The targeting picture: standby until the radar reports, then its tracks in the display's vocabulary.
            mfd.current_radar_type = kinds.TARGETING
            mfd._update_radar_type()
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual("TargetingRadarDisplay", type(mfd._current_radar_display).__name__)
            self.assertEqual("STANDBY", mfd.radar_data.mode.name)
            standby_targets = lit_pixels(mfd.grab().toImage())
            terminal.put(m.BcastRdrTgtStatus(payload=m.RdrTgtStatus(state=TerminalState.NORMAL,
                                                                  mode=TargetingMode.TARGET_SEARCH, track_count=2)))
            terminal.put_block(b.MfdRdrTgtTracks, sample_tracks(), 1)
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual(window._targeting_modes.TARGET_SEARCH, mfd.radar_data.mode)
            self.assertEqual([1, 2], [target["id"] for target in mfd.radar_data.targets])
            self.assertAlmostEqual(100.0 / 1.852, mfd._current_radar_display.range_scale)
            self.assertGreater(lit_pixels(mfd.grab().toImage()), standby_targets, "two targets and their labels")

            # The AEWC picture: standby, then its tracks (a conventional one and a stealth one) from the bus.
            mfd.current_radar_type = kinds.AEWC
            mfd._update_radar_type()
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual("AEWCRadarDisplay", type(mfd._current_radar_display).__name__)
            self.assertEqual("STANDBY", mfd.radar_data.mode.name)
            standby_aewc = lit_pixels(mfd.grab().toImage())
            terminal.put(m.BcastRdrAewcStatus(payload=m.RdrAewcStatus(state=TerminalState.NORMAL,
                                                                    mode=AewcMode.AEWC_SEARCH, track_count=2,
                                                                    stealth_tracks=1)))
            terminal.put_block(b.MfdRdrAewcTracks, sample_aewc(), 1)
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual(window._aewc_modes.AEWC_SEARCH, mfd.radar_data.mode)
            self.assertEqual([False, True], [target["is_stealth"] for target in mfd.radar_data.aewc_tracks])
            self.assertAlmostEqual(400.0 / 1.852, mfd._current_radar_display.range_scale)
            self.assertGreater(lit_pixels(mfd.grab().toImage()), standby_aewc, "two targets, one of them a stealth diamond")

            # The SAR picture: standby, then an image from the bus, which the display decodes from the PGM bytes.
            mfd.current_radar_type = kinds.SAR
            mfd._update_radar_type()
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual("SARRadarDisplay", type(mfd._current_radar_display).__name__)
            self.assertEqual("STANDBY", mfd.radar_data.mode.name)
            standby_sar = lit_pixels(mfd.grab().toImage())
            terminal.put(m.BcastRdrSarStatus(payload=m.RdrSarStatus(state=TerminalState.NORMAL, mode=SarMode.STRIPMAP,
                                                                  scene_valid=True, nav_valid=True, image_seq=4)))
            terminal.put_block(b.MfdRdrSarImage, sample_sar_image(), 1)
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertEqual(window._sar_modes.STRIPMAP, mfd.radar_data.mode)
            self.assertEqual(13 + 4096, len(mfd.radar_data.sar_data["image_data"]))
            picture = mfd._current_radar_display._current_image
            self.assertIsNotNone(picture, "QImage.fromData decoded the PGM")
            self.assertEqual((64, 64), (picture.width(), picture.height()))
            self.assertGreater(lit_pixels(mfd.grab().toImage()), standby_sar, "the picture of the ground")

            # Back to the weather: the picture returns from the bus data at once.
            mfd.current_radar_type = kinds.WEATHER
            mfd._update_radar_type()
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertGreater(radar.blocks_applied, applied, "the block was stored again after the coordinator was emptied")
            self.assertEqual("SURVEILLANCE", mfd.radar_data.mode.name)
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()
        from FMOFP.Systems.flightControlSys.groundCollisionAvoidanceSys import groundCollisionAvoidanceSys
        self.assertFalse(getattr(groundCollisionAvoidanceSys, "_fmofp_stand_in", False),
                         "after the window the real module is back for everyone else")

    def test_the_mfd_navigation_page_draws_its_letters_from_the_fms_compass_rose(self):
        """ICD v1.30: the four letters come from the rose in BCAST_FMS_FLIGHT_DATA and are absent without it. The
        page is painted into a 600 x 600 image: centre (300, 300), radius 200, each letter's 30 x 30 box 240 from the
        centre (draw_nav_page's own geometry). Offscreen glyphs are boxes, but lit all the same."""
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QColor, QImage, QPainter
        import inspect
        from fmofp_display import nav_rose
        terminal = StubTerminal()
        terminal.rt = 13
        systems = SystemsFeed(terminal)
        radar = RadarFeed(terminal, self.coordinator)
        window = self.app_module.MfdWindow(terminal, radar, systems)
        boxes = {0: (285, 45), 90: (525, 285), 180: (285, 525), 270: (45, 285)}  # clockwise from the top

        def lit_boxes():
            image = QImage(600, 600, QImage.Format.Format_RGB32)
            image.fill(QColor(0, 0, 0))
            painter = QPainter(image)
            painter.setPen(QColor(255, 255, 255))
            window.mfd.draw_nav_page(painter, QRectF(0, 0, 600, 600))
            painter.end()
            out = {}
            for angle, (x0, y0) in boxes.items():
                out[angle] = sum(1 for y in range(y0 + 3, y0 + 27) for x in range(x0 + 3, x0 + 27)
                                 if image.pixel(x, y) & 0xFFFFFF)
            return out

        try:
            mfd_module = inspect.getmodule(type(window.mfd).__mro__[1])
            self.assertIn('points = [("N", 0), ("E", 90), ("S", 180), ("W", 270)]', inspect.getsource(mfd_module),
                          "the frozen fixed list the rewrite replaces")
            self.assertEqual(1, nav_rose.count_point_lists(mfd_module.MultiFunctionDisplay))
            self.assertEqual("BusMultiFunctionDisplay", type(window.mfd).__name__)

            absent = lit_boxes()
            self.assertEqual({0: 0, 90: 0, 180: 0, 270: 0}, absent, "no rose on the bus: no letter")
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(rose_ssm=Ssm.NORMAL, rose_north=0.0,
                                                                     rose_east=90.0, rose_south=180.0,
                                                                     rose_west=270.0)))
            present = lit_boxes()
            for angle, n in present.items():
                self.assertGreater(n, 0, f"a letter at {angle} degrees")
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(rose_ssm=Ssm.FAILURE_WARNING, rose_north=0.0,
                                                                     rose_east=90.0, rose_south=180.0,
                                                                     rose_west=270.0)))
            self.assertEqual({0: 0, 90: 0, 180: 0, 270: 0}, lit_boxes(), "a rose the bus does not vouch for")
            # Turned by 45 degrees: the letters leave the four boxes.
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(rose_ssm=Ssm.NORMAL, rose_north=315.0,
                                                                     rose_east=45.0, rose_south=135.0,
                                                                     rose_west=225.0)))
            self.assertEqual({0: 0, 90: 0, 180: 0, 270: 0}, lit_boxes(), "every letter off the cardinal boxes")
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()

    def test_the_mfd_navigation_page_draws_its_range_ring_from_the_mission_computer(self):
        """ICD v1.31: the circle is the range ring, drawn with its `<N> NM` label only while BCAST_MSN_STATUS is fresh
        with nav_range above 0; nothing of it otherwise. The letters come and go with the rose alone, whatever the ring
        does: all four combinations. Same 600 x 600 geometry as the letters' test: centre (300, 300), radius 200."""
        import inspect
        import math
        from PyQt6.QtCore import QRectF, QPointF
        from PyQt6.QtGui import QColor, QImage, QPainter
        from fmofp_display import nav_rose
        terminal = StubTerminal()
        terminal.rt = 13
        systems = SystemsFeed(terminal)
        radar = RadarFeed(terminal, self.coordinator)
        window = self.app_module.MfdWindow(terminal, radar, systems)
        boxes = {0: (285, 45), 90: (525, 285), 180: (285, 525), 270: (45, 285)}
        on_circle = [(round(300 + 200 * math.cos(math.radians(a))), round(300 + 200 * math.sin(math.radians(a))))
                     for a in (20, 70, 110, 160, 200, 250, 290, 340)]
        label = nav_rose.ring_label_rect(QPointF(300, 300), 200).toAlignedRect()

        def paint():
            image = QImage(600, 600, QImage.Format.Format_RGB32)
            image.fill(QColor(0, 0, 0))
            painter = QPainter(image)
            painter.setPen(QColor(255, 255, 255))
            window.mfd.draw_nav_page(painter, QRectF(0, 0, 600, 600))
            painter.end()

            def lit(x0, x1, y0, y1):
                return sum(1 for y in range(y0, y1) for x in range(x0, x1) if image.pixel(x, y) & 0xFFFFFF)
            circle = [lit(x - 2, x + 3, y - 2, y + 3) for x, y in on_circle]
            letters = [lit(x0 + 3, x0 + 27, y0 + 3, y0 + 27) for x0, y0 in boxes.values()]
            text = lit(label.left() + 1, label.right(), label.top() + 1, label.bottom())
            return circle, letters, text

        def rose(ssm):
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(rose_ssm=ssm, rose_north=0.0, rose_east=90.0,
                                                                     rose_south=180.0, rose_west=270.0)))

        def ring(nm):
            status = sample_mission_status()
            status.payload.nav_range = nm
            terminal.put(status)

        try:
            mfd_module = inspect.getmodule(type(window.mfd).__mro__[1])
            source = inspect.getsource(mfd_module)
            self.assertIn("compass_rect = QRectF(", source, "the frozen ring the rewrite wraps")
            self.assertIn("painter.drawEllipse(compass_rect)", source)
            self.assertEqual(nav_rose.RING_STATEMENTS, nav_rose.count_ring_statements(mfd_module.MultiFunctionDisplay))
            for rose_ok in (True, False):
                for nm in (40, 0):
                    with self.subTest(rose=rose_ok, nav_range=nm):
                        rose(Ssm.NORMAL if rose_ok else Ssm.NO_COMPUTED_DATA)
                        ring(nm)
                        circle, letters, text = paint()
                        if nm:
                            self.assertTrue(all(circle), f"the ring is drawn: {circle}")
                            self.assertGreater(text, 0, "the range label is drawn")
                        else:
                            self.assertEqual([0] * len(on_circle), circle, "no ring")
                            self.assertEqual(0, text, "no label")
                        if rose_ok:
                            self.assertTrue(all(letters), f"the letters, whatever the ring: {letters}")
                        else:
                            self.assertEqual([0, 0, 0, 0], letters, "no letters, whatever the ring")
            # A stale mission status: no ring.
            rose(Ssm.NORMAL)
            status = sample_mission_status()
            status.payload.nav_range = 40
            terminal.put(status, age=600.0)
            circle, letters, text = paint()
            self.assertEqual(([0] * len(on_circle), 0), (circle, text), "stale: no ring")
            self.assertTrue(all(letters))
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()

    def test_the_nav_ring_rewrite_refuses_a_class_without_the_ring(self):
        from fmofp_display import holographic, nav_rose

        class NoRing:
            def draw_nav_page(self, painter, rect):
                points = [("N", 0)]
                return points

        self.assertEqual(1, nav_rose.count_point_lists(NoRing))
        self.assertEqual(0, nav_rose.count_ring_statements(NoRing))
        with self.assertRaises(holographic.RewriteError):
            nav_rose.bus_mfd_class(NoRing)

    def test_the_nav_rose_rewrite_refuses_a_class_without_the_fixed_list(self):
        from fmofp_display import holographic, nav_rose

        class NoNavPage:
            def draw_nav_page(self, painter, rect):
                return [("N", 0)]

        with self.assertRaises(holographic.RewriteError):
            nav_rose.bus_mfd_class(NoNavPage)

    def test_the_eicas_window_draws_the_engine_the_fuel_and_the_alerts_from_the_bus_data(self):
        terminal = StubTerminal()
        terminal.rt = 14
        systems = SystemsFeed(terminal)
        window = self.app_module.EicasWindow(terminal, systems)
        try:
            window.show()
            self.app.processEvents()
            eicas = window.eicas
            eicas._poll_data()
            window.tick()
            self.app.processEvents()
            empty = lit_pixels(eicas.grab().toImage())
            self.assertGreater(empty, 0)
            self.assertFalse(eicas.has_valid("total_kg"), "nothing from the bus yet")
            self.assertEqual(["CAS  ALERTS UNKNOWN"], [a["text"] for a in eicas._alerts],
                             "the crew alerting terminal is not heard: said so, never an empty list")

            terminal.put(m.BcastFmsFlightData(payload=flight_payload(airspeed=420.0, altitude=12345.0, g_force=1.3)))
            terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(state=TerminalState.NORMAL, flight_mode=FmsFlightMode.COMBAT)))
            terminal.put(m.BcastEngEngineStatus(payload=m.EngEngineStatus(
                engine_1_ssm=Ssm.NORMAL, engine_2_ssm=Ssm.NORMAL, thrust_1=80.0, n1_1=82.0, n2_1=82.0, egt_1=710.0,
                fuel_flow_1=3360.0, oil_pressure_1=61.2, oil_temperature_1=95.5, vibration_1=0.31)))
            terminal.put(m.BcastEngFuelStatus(payload=m.EngFuelStatus(main_left=9000.0, main_right=10000.0,
                                                                     center=20000.0, total=39000.0, burn_rate=6720.0)))
            terminal.put(m.BcastFcsGcasAlerts(payload=m.FcsGcasAlerts(
                status=GcasStatus.WARNING, sink_rate=True, vertical_speed=-2500.0, altitude=1800.0,
                vertical_speed_ssm=Ssm.NORMAL, altitude_ssm=Ssm.NORMAL)))
            terminal.put(m.BcastRdrWxScan(payload=m.RdrWxScan(scan_id=4, mode=WeatherMode.WINDSHEAR,
                                                            max_shear=ShearSeverity.SEVERE)))
            terminal.put(sample_def_status())
            terminal.put_block(b.BcastDefRwrContacts, sample_rwr_contacts(), 4)
            terminal.put(sample_sns_status())
            terminal.put_block(b.BcastRdrFusedTracks, sample_fused(), 5)
            terminal.put(sample_pwr_status())
            terminal.put(sample_hyd_status())
            terminal.put(sample_ecs_status())
            terminal.put(sample_avn_status(nav=BitStatus.FAIL))
            # The crew alerting terminal's list for these inputs (v1.25: test_cas_oracle holds its rules to eicas.py's,
            # test_cas_e2e its reading of the bus); the window draws it in place of its own rules' list.
            terminal.put(m.EicasCasAlerts(payload=m.CasAlerts(
                state=TerminalState.NORMAL, computed=True, eng_egt_caution=True, fuel_imbalance=True, hyd_c_unknown=True,
                eng_max_continuous_thrust=True, fcs_sink_rate=True, rwr_high_pri_threats=True, cmds_chaff_low=True,
                cmds_flares_depleted=True, ew_ecm_active=True, fusion_hostile_track=True, wx_severe_windshear=True,
                warning_count=4, caution_count=5, advisory_count=2, chaff_remaining=8, flares_remaining=0,
                rwr_high_priority=1, rwr_hostile=2, fused_hostile=1, gcas_vertical_speed=-2500.0, gcas_altitude=1800.0)))
            window.tick()        # the oil and fuel readings go in through set_engine_readings()
            eicas._poll_data()   # the 10 Hz poll reads the getters
            window.tick()
            self.app.processEvents()
            full = lit_pixels(eicas.grab().toImage())
            self.assertFalse(getattr(eicas, "_paint_error", False))
            self.assertNotEqual(empty, full)
            self.assertEqual((82.0, 710.0, 61.2), (eicas._engine["n1_pct"], eicas._engine["egt_c"], eicas._engine["oil_psi"]))
            self.assertEqual(100.0, eicas._engine["thrust_pct"], "COMBAT's engine power, as the Python showed")
            for field in ("oil_psi", "oil_temp_c", "vib", "total_kg", "balance_kg", "sys_a_psi"):
                self.assertTrue(eicas.has_valid(field), field)
            self.assertFalse(eicas.has_valid("sys_c_psi"), "no third system in hydrConfig.xml")
            self.assertEqual((39000.0, -1000.0), (eicas._fuel["total_kg"], eicas._fuel["balance_kg"]))
            texts = [a["text"] for a in eicas._alerts]
            self.assertEqual(["ENG  EGT CAUTION", "FUEL  IMBALANCE", "HYD C  PRESSURE UNKNOWN",
                              "ENG  MAX CONTINUOUS THRUST", "FCS  SINK RATE  -2500 fpm", "RWR  1 HIGH-PRI THREAT(S)",
                              "CMDS  CHAFF LOW (8)", "CMDS  FLARES DEPLETED", "EW   ECM ACTIVE",
                              "FUSION  1 HOSTILE TRACK(S)", "WX   SEVERE WINDSHEAR"], texts, "in eicas.py's order")
            self.assertIn("FUEL  IMBALANCE", texts)
            self.assertIn("FCS  SINK RATE  -2500 fpm", texts)
            self.assertIn("WX   SEVERE WINDSHEAR", texts)
            self.assertIn("ENG  MAX CONTINUOUS THRUST", texts)
            self.assertIn("HYD C  PRESSURE UNKNOWN", texts, "honest dashes for what has no terminal")
            self.assertNotIn("FUEL QTY UNKNOWN", texts)
            self.assertNotIn("ENG  OIL PRESS UNKNOWN", texts)
            self.assertIn("ENG  EGT CAUTION", texts, "graded on the thrust model (350 + 4.5 x 100 C at COMBAT power), which eicas.py computes before its ECU override")
            # The defensive systems terminal: the alerts and the panel's cells and ring (v1.17).
            self.assertIn("RWR  1 HIGH-PRI THREAT(S)", texts)
            self.assertIn("CMDS  CHAFF LOW (8)", texts)
            self.assertIn("CMDS  FLARES DEPLETED", texts)
            self.assertIn("EW   ECM ACTIVE", texts)
            self.assertEqual((8, 0, "ACTIVE", True, 2), (eicas._defensive["chaff_remaining"], eicas._defensive["flares_remaining"],
                                                       eicas._defensive["ecm_mode"], eicas._defensive["jamming_active"],
                                                       eicas._defensive["threat_count"]))
            self.assertEqual(["X", "X", "Ku"], [c["band"] for c in eicas._defensive["rwr_contacts"]])
            # The sensor management terminal: the SENSORS rows and the fusion's hostile count (v1.18).
            self.assertEqual(("NOMINAL", 2), (eicas._sensor_health, eicas._fused_track_count))
            self.assertIn("FUSION  1 HOSTILE TRACK(S)", texts)
            # The power management terminal: the ELECTRICAL rows through set_system_readings (v1.19); the three
            # "unknown" cautions of the electrical rows are gone.
            self.assertTrue(eicas.has_valid("main_bus_v") and eicas.has_valid("ess_bus_v") and eicas.has_valid("gen1_ok"))
            self.assertEqual((115.3, 27.4, True, True), (eicas._electrical["main_bus_v"], eicas._electrical["ess_bus_v"],
                                                       eicas._electrical["gen1_ok"], eicas._electrical["gen2_ok"]))
            self.assertNotIn("ELEC  GEN 1 UNKNOWN", texts)
            self.assertNotIn("ELEC  BUS VOLTS UNKNOWN", texts)
            # The hydraulics and environmental control terminals (v1.22): SYS A and B are the terminal's readings (the
            # display's g-load model, run in the poll above, is overwritten right after it), the cabin rows fill.
            self.assertEqual((2900.0, 2950.0), (eicas._hydraulic["sys_a_psi"], eicas._hydraulic["sys_b_psi"]))
            self.assertTrue(eicas.has_valid("cabin_temp_c") and eicas.has_valid("cabin_alt_ft"))
            self.assertFalse(eicas.has_valid("oxy_psi"), "a concentration in the Python, not a bottle pressure")
            self.assertEqual(22.4, eicas._ecs_state["cabin_temp_c"])
            self.assertTrue(80.0 < eicas._ecs_state["cabin_alt_ft"] < 100.0, eicas._ecs_state)
            self.assertIn("HYD C  PRESSURE UNKNOWN", texts, "no third hydraulic system")
            # The avionics terminal (v1.20): the BITS rows are its power-on results, not the "<id>: PASS" eicas.py
            # wrote for every test of a BuiltInTestController (the poll above found none in the stand-in's).
            self.assertEqual(["POST-FCC: PASS", "POST-NAV: FAIL"], eicas._bits_results)
            terminal.put(sample_avn_status(), age=5.0)
            window.tick()
            self.assertEqual([], eicas._bits_results, "no row from a stale status")
            self.assertIn("4 warnings 5 cautions", window.status.text())
            self.assertIn("ENG N1 82.0%", window.status.text())
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()

    def test_the_tsd_window_draws_the_fused_tracks_the_metrics_and_the_strip_from_the_bus_data(self):
        terminal = StubTerminal()
        terminal.rt = 16
        systems = SystemsFeed(terminal)
        window = self.app_module.TsdWindow(terminal, systems)
        try:
            window.show()
            self.app.processEvents()
            tsd = window.tsd
            tsd._poll_data()
            window.tick()
            self.app.processEvents()
            before = tsd.grab().toImage()
            self.assertGreater(lit_pixels(before), 0)
            self.assertEqual([], tsd._threats)
            self.assertFalse(tsd._ownship_position_known)
            self.assertIn("fusion: no data", window.status.text())

            terminal.put(m.BcastFmsFlightData(payload=flight_payload(flight_mode=FmsFlightMode.COMBAT, heading=45.0,
                                                                     g_force=3.2, angle_of_attack=8.0, energy_state=70.0)))
            terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
                state=TerminalState.NORMAL, flight_mode=FmsFlightMode.COMBAT, countermeasures=CountermeasuresState.ACTIVE,
                targeting=TargetingState.ACTIVE, weapons=WeaponsState.ARMED)))
            terminal.put(m.BcastFmsAttitudeStatus(payload=m.FmsAttitudeStatus(bank_limited=True)))
            terminal.put(m.TsdFmsEnergy(payload=m.FmsEnergy(
                ssm=Ssm.NORMAL, specific_excess_power=42.5, max_sustained_turn_rate=12.3, max_instantaneous_turn_rate=20.1,
                max_climb_rate=6000.0, energy_advantage=425.0)))
            terminal.put_block(b.BcastRdrFusedTracks, sample_fused(), 5)
            terminal.put_block(b.BcastDefRwrContacts, sample_rwr_contacts(), 4)
            tsd._poll_data()   # the 10 Hz poll reads the getters
            window.tick()
            self.app.processEvents()
            after = tsd.grab().toImage()
            self.assertFalse(getattr(tsd, "_paint_error", False))
            # The TSD paints every pixel of its dark panels, so a lit-pixel count cannot tell the two states apart
            # (it did not on Linux); the pictures themselves differ.
            self.assertNotEqual(before, after, "the data changed the picture")
            self.assertEqual(("COMBAT", 45.0, 3.2, 8.0, 70.0), (tsd._mode, tsd._heading, tsd._g_force, tsd._aoa, tsd._energy))
            self.assertTrue(tsd._ownship_position_known)
            self.assertEqual((42.5, 12.3, 20.1, 6000.0),
                             (tsd._sep, tsd._max_turn_sustained, tsd._max_turn_instant, tsd._max_climb_fpm))
            self.assertEqual(100.0, tsd._throttle, "COMBAT's engine power")
            self.assertEqual({"countermeasures": "ACTIVE", "targeting": "ACTIVE", "weapons": "ARMED", "stealth_mode": "OFF"},
                             tsd._tac)
            self.assertEqual(["BANK_ANGLE"], tsd._warnings)
            self.assertEqual([("FIGHTER", True), ("UNKNOWN", False)], [(t["type"], t["hostile"]) for t in tsd._threats])
            self.assertAlmostEqual(45.0, tsd._threats[0]["bearing"])
            self.assertEqual([], tsd._waypoints, "no mission plan in this sample")
            self.assertEqual(["SCEN-7", "FUS-3", "ESM-Ku-200"], [c["contact_id"] for c in tsd._rwr_contacts],
                             "the radar warning contacts on the ring's edge (v1.17)")
            self.assertEqual([30.0, 45.0, 200.2], [c["bearing_deg"] for c in tsd._rwr_contacts])
            self.assertIn("fused 2 (1 hostile), epoch 3", window.status.text())
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()

    def test_the_sms_window_draws_the_stations_and_its_master_arm_follows_the_fms(self):
        terminal = StubTerminal()
        terminal.rt = 17
        systems = SystemsFeed(terminal)
        window = self.app_module.SmsWindow(terminal, systems)
        try:
            window.show()
            self.app.processEvents()
            sms = window.sms
            sms._poll_data()   # the 5 Hz poll reads get_tactical_status()
            window.tick()
            self.app.processEvents()
            safe = sms.grab().toImage()
            self.assertGreater(lit_pixels(safe), 0)
            self.assertEqual(("SAFE", "UNKNOWN", "STANDBY", "INACTIVE", "OFF"),
                             (sms._master_arm, sms._flight_mode, sms._cntm, sms._ecm, sms._stealth))
            self.assertEqual(11, len(sms._stations), "the display's own loadout")
            self.assertIn("FMS status: no data", window.status.text())
            self.assertIn("MASTER ARM SAFE, 2 stations armed", window.status.text())

            terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
                state=TerminalState.NORMAL, flight_mode=FmsFlightMode.COMBAT, countermeasures=CountermeasuresState.READY,
                targeting=TargetingState.ACTIVE, weapons=WeaponsState.ARMED)))
            sms._poll_data()
            window.tick()
            self.app.processEvents()
            armed = sms.grab().toImage()
            self.assertFalse(getattr(sms, "_paint_error", False))
            self.assertEqual(("ARMED", "COMBAT", "READY", "STANDBY", "OFF"),
                             (sms._master_arm, sms._flight_mode, sms._cntm, sms._ecm, sms._stealth))
            self.assertGreater(sms._rcs, 10.0, "a conventional signature with stealth OFF")
            self.assertNotEqual(safe, armed, "the master arm changed the picture")
            self.assertIn("FMS COMBAT: weapons ARMED, countermeasures READY, stealth OFF", window.status.text())
            self.assertIn("MASTER ARM ARMED, 2 stations armed", window.status.text())

            terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
                state=TerminalState.NORMAL, flight_mode=FmsFlightMode.STEALTH, countermeasures=CountermeasuresState.PASSIVE,
                targeting=TargetingState.PASSIVE, weapons=WeaponsState.SAFE, stealth_mode=True)))
            sms._poll_data()
            self.assertEqual(("SAFE", "STEALTH", "PASSIVE", "STANDBY", "ON", 0.001, 0.05),
                             (sms._master_arm, sms._flight_mode, sms._cntm, sms._ecm, sms._stealth, sms._rcs, sms._ir_sig))
            terminal.put(m.BcastFmsStatus(payload=m.FmsStatus(
                state=TerminalState.NORMAL, flight_mode=FmsFlightMode.EMERGENCY, countermeasures=CountermeasuresState.ACTIVE,
                targeting=TargetingState.READY, weapons=WeaponsState.READY)))
            sms._poll_data()
            self.assertEqual(("TRAIN", "ACTIVE"), (sms._master_arm, sms._ecm), "READY weapons are the TRAIN master arm")
            self.assertIn("stores computer: no data", window.status.text())

            # The stores management terminal (v1.26): its table, master arm, modes and sums replace the display's own.
            terminal.put(m.DspSmsStores(payload=m.SmsStatus(
                state=TerminalState.NORMAL, master_arm=MasterArm.ARMED, release_mode=ReleaseMode.SALVO,
                delivery_mode=DeliveryMode.CCRP, selected_station=5, armed_count=1, total_weight=6000.0,
                station_1_kind=StoreKind.MK_82, station_1_state=StoreState.ARMED, station_1_qty=3,
                station_2_kind=StoreKind.JDAM, station_2_state=StoreState.EXPENDED, station_2_qty=0)))
            sms._poll_data()
            window.tick()
            self.app.processEvents()
            self.assertEqual(("ARMED", "SALVO", "CCRP", 5), (sms._master_arm, sms._release_mode, sms._delivery_mode,
                                                             sms._selected_sta))
            self.assertEqual(("MK-82", 3, "ARMED"), (sms._stations[0].store.name, sms._stations[0].store.qty,
                                                     sms._stations[0].store.state))
            self.assertEqual("EXPENDED", sms._stations[1].store.state)
            self.assertIsNone(sms._stations[2].store, "a station the computer reports with no store")
            self.assertIn("MASTER ARM ARMED, 1 stations armed, 6000 kg", window.status.text())
            self.assertNotIn("stores computer: no data", window.status.text())
            self.assertFalse(getattr(sms, "_paint_error", False))
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()

    def test_the_mfd_comms_and_mission_pages_and_the_tsd_route_draw_the_bus_data(self):
        terminal = StubTerminal()
        terminal.rt = 13
        systems = SystemsFeed(terminal)
        radar = RadarFeed(terminal, self.coordinator)
        window = self.app_module.MfdWindow(terminal, radar, systems)
        try:
            window.show()
            self.app.processEvents()
            mfd = window.mfd
            pages = window._pages
            empty = {}
            for page in (pages.COMMS, pages.MISSION):
                mfd.current_page = page
                window.tick()
                mfd.update()
                self.app.processEvents()
                empty[page] = mfd.grab().toImage()
            terminal.put(sample_link())
            terminal.put(sample_mission_status())
            terminal.put_block(b.BcastMsnPlan, sample_plan(), 3)
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(latitude=0.1, longitude=0.0)))
            mfd.current_page = pages.COMMS
            window.tick()
            mfd.update()
            self.app.processEvents()
            self.assertFalse(mfd._paint_error)
            self.assertNotEqual(empty[pages.COMMS], mfd.grab().toImage(), "the link status changed the page")
            self.assertEqual(243.0, systems.comms.get_data()["radio"]["frequency"])
            mfd.current_page = pages.MISSION
            for tab in ("ROUTE", "TARGETS", "OOB"):
                mfd._mission_tab = tab
                window.tick()
                mfd.update()
                self.app.processEvents()
                self.assertFalse(mfd._paint_error, tab)
                self.assertNotEqual(empty[pages.MISSION], mfd.grab().toImage(), tab)
            self.assertEqual("INGRESS", systems.mission.get_data()["phase"])
            self.assertEqual(["IP", "TURN"], [w["name"] for w in systems.mission.get_nav_data()["route"]])
            self.assertEqual("E001", systems.mission.get_oob()["enemy"][0]["id"])
            self.assertIn("MSN INGRESS wp 1/2", window.status.text())
            self.assertIn("COM radio ACTIVE sat connected", window.status.text())
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()

        # The TSD draws the route's names and the enemy unit as a hostile contact once it knows its own position.
        terminal = StubTerminal()
        terminal.rt = 16
        systems = SystemsFeed(terminal)
        window = self.app_module.TsdWindow(terminal, systems)
        try:
            window.show()
            self.app.processEvents()
            tsd = window.tsd
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(latitude=0.1, longitude=0.0, heading=0.0)))
            terminal.put(sample_mission_status())
            terminal.put_block(b.BcastMsnPlan, sample_plan(), 3)
            tsd._poll_data()
            window.tick()
            self.app.processEvents()
            self.assertFalse(getattr(tsd, "_paint_error", False))
            self.assertEqual(["IP", "TURN"], [w["name"] for w in tsd._waypoints])
            contacts = [t for t in tsd._threats if t.get("identity") in ("ENEMY", "FRIENDLY")]
            self.assertEqual([("SAM_SITE", True, "E001"), ("TANKER", False, "F002")],
                             [(t["type"], t["hostile"], t["name"]) for t in contacts])
            self.assertAlmostEqual(1.94, contacts[0]["range_nm"], delta=0.1)  # 1.8 nm north, 0.7 nm east
        finally:
            window.timer.stop()
            window.close()
            self.app_module.uninstall_system_sources()


if __name__ == "__main__":
    unittest.main()

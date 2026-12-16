"""Four faults of the frozen display classes, repaired from the port's side (finishing plan B6).

The ENGINE page of the MFD, the health on its terrain page, the metrics panel of the TSD and the Mach number of the
PFD: each is held against the frozen class (which shows the fault) and the port's subclass (which does not).
"""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt
    from PyQt6.QtGui import QColor, QImage, QPainter
    from PyQt6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:  # pragma: no cover - depends on the machine
    HAVE_QT = False

from fmofp_bus.icd import messages as m
from fmofp_bus.icd.enums import FmsFlightMode, Ssm
from fmofp_bus.tests.test_display_feeds import flight_payload
from fmofp_bus.tests.test_display_render import StubTerminal, lit_pixels
from fmofp_display.flight_feed import FlightDataFeed
from fmofp_display.radar_feed import RadarFeed
from fmofp_display.systems_feed import SystemsFeed


class Recorder:
    """A painter that hands every call on and remembers the text it was asked to draw."""

    def __init__(self, painter):
        self._painter = painter
        self.texts = []

    def __getattr__(self, name):
        return getattr(self._painter, name)

    def drawText(self, *args):  # noqa: N802
        if isinstance(args[-1], str):
            self.texts.append((args[0], args[-1]))
        return self._painter.drawText(*args)


@unittest.skipUnless(HAVE_QT, "PyQt6 is not installed")
class DisplayRepairsTest(unittest.TestCase):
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

    # ---- the MFD's ENGINE page -------------------------------------------------------------------------------

    def test_the_mfd_engine_page_is_in_the_menu_and_draws_the_engine(self):
        from PyQt6.QtTest import QTest
        from FMOFP.Interfaces.userInterface.displays.base_display import DisplayPage
        terminal = StubTerminal()
        terminal.rt = 13
        systems = SystemsFeed(terminal)
        window = self.app_module.MfdWindow(terminal, RadarFeed(terminal, self.coordinator), systems)
        try:
            window.show()
            self.app.processEvents()
            mfd = window.mfd
            self.assertIn(DisplayPage.ENGINE, mfd.pages, "the frozen MFD lists seven pages, none of them the engine")
            self.assertEqual(DisplayPage.SYSTEMS, mfd.pages[mfd.pages.index(DisplayPage.ENGINE) - 1])
            title_height = float(mfd.height()) / 12
            item_height = min((float(mfd.height()) - title_height - 20) / len(mfd.pages), 40)
            index = mfd.pages.index(DisplayPage.ENGINE)
            click = QPoint(5, int(title_height + 10 + (index + 0.5) * item_height))
            QTest.mouseClick(mfd, Qt.MouseButton.LeftButton, pos=click)
            self.app.processEvents()
            self.assertEqual(DisplayPage.ENGINE, mfd.current_page, "a click on its menu item reaches it")
            self.assertFalse(getattr(mfd, "_paint_error", False))
            engine_page = lit_pixels(mfd.grab().toImage())
            mfd.current_page = DisplayPage.NAV
            mfd.update()
            self.app.processEvents()
            self.assertNotEqual(engine_page, lit_pixels(mfd.grab().toImage()), "a page of its own, not another's")
            # With an engine reading the page shows it: its rows are drawn at once from the feed's data.
            terminal.put(m.BcastEngEngineStatus(payload=m.EngEngineStatus(
                n1_1=88.0, n2_1=92.0, egt_1=640.0, fuel_flow_1=2100.0, oil_pressure_1=55.0, thrust_1=70.0)))
            mfd.current_page = DisplayPage.ENGINE
            mfd.update()
            self.app.processEvents()
            self.assertFalse(getattr(mfd, "_paint_error", False))
            self.assertGreater(lit_pixels(mfd.grab().toImage()), 0)
        finally:
            window.close()
            self.app_module.uninstall_system_sources()

    # ---- the terrain page's health ---------------------------------------------------------------------------

    def test_the_terrain_page_health_is_the_systems_not_the_clearance_level(self):
        from fmofp_display.nav_rose import bus_mfd_class
        import FMOFP.Interfaces.userInterface.displays.mfd as mfd_module
        base = mfd_module.MultiFunctionDisplay
        repaired = bus_mfd_class(base)
        probe = repaired.__new__(repaired)
        with mock.patch.object(base, "_read_tfr_clearance", return_value=(250.0, "CLEAR")):
            self.assertEqual((250.0, "NORMAL"), repaired._read_tfr_clearance(probe))
        with mock.patch.object(base, "_read_tfr_clearance", return_value=(90.0, "PULL_UP")):
            self.assertEqual((90.0, "NORMAL"), repaired._read_tfr_clearance(probe),
                             "the level is the clearance's state: the radar is working")
        with mock.patch.object(base, "_read_tfr_clearance", return_value=(0.0, "UNKNOWN")):
            self.assertEqual((0.0, "UNKNOWN"), repaired._read_tfr_clearance(probe), "nothing heard stays unknown")
        with mock.patch.object(base, "_read_tfr_clearance", return_value=(None, "UNKNOWN")):
            self.assertEqual((None, "UNKNOWN"), repaired._read_tfr_clearance(probe))

    # ---- the TSD's metrics panel -----------------------------------------------------------------------------

    def test_the_tsd_metrics_panel_is_not_flooded_by_the_contacts_brush(self):
        import FMOFP.Interfaces.userInterface.displays.tsd as tsd_module
        terminal = StubTerminal()
        terminal.rt = 16
        window = self.app_module.TsdWindow(terminal, SystemsFeed(terminal))
        try:
            tsd = window.tsd
            rect = QRectF(0, 0, 240, 320)

            def panel(draw):
                image = QImage(240, 320, QImage.Format.Format_ARGB32)
                image.fill(QColor(0, 0, 0))
                painter = QPainter(image)
                painter.setBrush(QColor(255, 0, 0))  # what the radar warning contacts leave set
                draw(painter)
                painter.end()
                return image.pixelColor(3, 3)

            frozen = panel(lambda p: tsd_module.TacticalSituationDisplay._draw_metrics(tsd, p, rect))
            self.assertEqual((255, 0, 0), (frozen.red(), frozen.green(), frozen.blue()),
                             "the frozen panel is painted with whatever brush the contacts left")
            repaired = panel(lambda p: tsd._draw_metrics(p, rect))
            self.assertNotEqual(255, repaired.red(), "the repaired panel keeps its own background")
        finally:
            window.close()
            self.app_module.uninstall_system_sources()

    # ---- the PFD's Mach number -------------------------------------------------------------------------------

    def test_the_pfd_mach_number_is_beside_the_speed_box_not_on_the_tape(self):
        terminal = StubTerminal()
        terminal.rt = 11
        feed = FlightDataFeed(terminal)
        window = self.app_module.PfdWindow(terminal, feed)
        try:
            window.resize(900, 700)
            window.show()
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(
                flight_mode=FmsFlightMode.COMBAT, airspeed=420.0, mach=0.71, airspeed_ssm=Ssm.NORMAL,
                mach_ssm=Ssm.NORMAL)))
            window.pfd.update_flight_data()
            window.tick()
            self.app.processEvents()
            pfd = window.pfd
            self.assertEqual("RepairedPrimaryFlightDisplay", type(pfd).__name__)
            image = QImage(pfd.width(), pfd.height(), QImage.Format.Format_ARGB32)
            image.fill(QColor(0, 0, 0))
            painter = QPainter(image)
            recorder = Recorder(painter)
            pfd.draw_airspeed_tape(recorder)
            painter.end()
            mach = [(where, text) for where, text in recorder.texts if text.startswith("M0.7")]
            self.assertEqual(1, len(mach), "the Mach number is written once")
            where = mach[0][0]
            tape_width = min(pfd.width() / 8, 70)
            tape_y = pfd.height() / 2
            box_right = 20 - 10 + tape_width
            if isinstance(where, QRectF):
                left, top, bottom = where.left(), where.top(), where.bottom()
            else:
                left, top, bottom = where.x(), where.y() - 15, where.y() + 5
            self.assertGreaterEqual(left, box_right, "right of the airspeed box, off the tape's labels")
            self.assertLess(top, tape_y + 5)
            self.assertGreater(bottom, tape_y - 15, "level with the box, not below it")
        finally:
            window.close()
            self.app_module.uninstall_system_sources()

    # ---- the PFD's autopilot bugs (finishing plan C4) --------------------------------------------------------

    def test_the_pfd_marks_the_engaged_targets_only(self):
        terminal = StubTerminal()
        terminal.rt = 11
        window = self.app_module.PfdWindow(terminal, FlightDataFeed(terminal))
        try:
            window.resize(900, 700)
            window.show()
            terminal.put(m.BcastFmsFlightData(payload=flight_payload(altitude=10000.0, airspeed=420.0, heading=350.0)))
            window.pfd.update_flight_data()
            self.app.processEvents()
            pfd = window.pfd

            def texts(draw):
                image = QImage(pfd.width(), pfd.height(), QImage.Format.Format_ARGB32)
                painter = QPainter(image)
                recorder = Recorder(painter)
                draw(recorder)
                painter.end()
                return {text: where for where, text in recorder.texts}

            self.assertNotIn("VS +1500", texts(pfd.draw_altitude_tape))
            self.assertNotIn("010 RTE", texts(pfd.draw_heading_indicator), "nothing engaged: no heading bug")
            terminal.put(m.PfdAutopilot(payload=m.FmsNavUpdateStatus(
                altitude_engaged=True, altitude=10200.0, airspeed_engaged=True, airspeed=900.0,
                heading_engaged=True, heading=10.0, vertical_speed_engaged=True, vertical_speed=1500.0,
                route_engaged=True)))
            altitude = texts(pfd.draw_altitude_tape)
            self.assertIn("10200", altitude)
            self.assertIn("VS +1500", altitude)
            tape_y = pfd.height() / 2
            self.assertAlmostEqual(tape_y + 2 * 24 - 8, altitude["10200"].y(), msg="beside the tape's 10200 label")
            speed = texts(pfd.draw_airspeed_tape)
            self.assertAlmostEqual(tape_y + 5 * 24 - 8, speed["900"].y(), msg="off the tape: held at its end")
            heading = texts(pfd.draw_heading_indicator)
            self.assertIn("010 RTE", heading)
            self.assertGreater(heading["010 RTE"].x(), pfd.width() / 2, "20 degrees right of 350, across north")
        finally:
            window.close()
            self.app_module.uninstall_system_sources()

    def test_the_mach_painter_moves_only_the_mach_text(self):
        from fmofp_display.display_repairs import _MachMovingPainter
        calls = []

        class Fake:
            def drawText(self, *args):  # noqa: N802
                calls.append(args)

            def save(self):
                calls.append(("save",))

        proxy = _MachMovingPainter(Fake(), 70.0)
        proxy.save()
        proxy.drawText(QRectF(20, 300, 60, 20), 1, "M0.710")
        proxy.drawText(QPointF(20, 330), "M0.710")
        proxy.drawText(QRectF(20, 300, 60, 20), 1, "420")
        proxy.drawText(QPointF(20, 330), "M")
        self.assertEqual(("save",), calls[0])
        self.assertEqual(QRectF(90, 300 - 30, 60, 20), calls[1][0])
        self.assertEqual(QPointF(90, 330 - 40), calls[2][0])
        self.assertEqual(QRectF(20, 300, 60, 20), calls[3][0])
        self.assertEqual(QPointF(20, 330), calls[4][0])


if __name__ == "__main__":
    unittest.main()

"""Four faults of the frozen display classes, repaired from the port's side (finishing plan B6), and the PFD's
autopilot bugs (finishing plan C4).

The frozen files stay as they are (CLAUDE.md section 0.5): each repair is a subclass the window factories build in
place of the frozen class, with the same constructor and the same pictures wherever the fault does not reach.

* The MFD's ENGINE page. `draw_engine_page` exists and reads the engine computer's data, but the page is not in
  `self.pages` (so no menu item reaches it) and `draw_page_content` has no branch for it.
* The MFD's terrain page health. The frozen MFD passes the clearance level (CLEAR, LOW, CAUTION, PULL_UP) as the
  system health, and the terrain display colours anything but NORMAL and DEGRADED red: "Health: CLEAR" in red beside
  the radar window's green "Health: NORMAL". The system is healthy whenever it reports a clearance at all; the level
  is already shown as the clearance itself.
* The TSD's metrics panel. The radar warning contacts are drawn with a red brush that is never put back, so the
  panel's frame is painted with it: the whole panel floods red and the energy value is red on red.
* The PFD's Mach number. It is written under the airspeed box, on the speed tape's own labels; it is moved to the
  right of the box, in the space the tape leaves empty.
"""

import re

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPainterPath

_classes = {}

MACH_TEXT = re.compile(r"^M\d+\.\d{3}$")
# What the frozen PFD adds to the speed tape's own placement (draw_airspeed_tape): the box is 30 high, and the Mach
# number sits 5 below its lower edge (the gradient branch, a 20 high rectangle) or 15 below it (the plain branch).
_BOX_HEIGHT = 30.0
_RECT_DY = -(_BOX_HEIGHT / 2 + 5) - 10  # the rectangle's top at the box's centre less half its own height
_POINT_DY = -(_BOX_HEIGHT + 10)         # the baseline 5 below the box's centre


class _MachMovingPainter:
    """Hands every call to the real painter, but writes the Mach number beside the speed box, not under it."""

    def __init__(self, painter, dx):
        self._painter = painter
        self._dx = dx

    def __getattr__(self, name):
        return getattr(self._painter, name)

    def drawText(self, *args):  # noqa: N802 - Qt's name
        if len(args) >= 2 and isinstance(args[-1], str) and MACH_TEXT.match(args[-1]):
            first = args[0]
            if isinstance(first, QRectF):
                args = (first.translated(self._dx, _RECT_DY),) + args[1:]
            elif isinstance(first, QPointF):
                args = (first + QPointF(self._dx, _POINT_DY),) + args[1:]
        return self._painter.drawText(*args)


_TICK = 24.0  # the frozen tapes' tick spacing: 0.8 of their 30 high box


def _clamp(ticks, limit):
    """A bug beyond the tape's ticks sits at its end."""
    return max(-limit, min(limit, ticks))


def _tape_bug(painter, x, y, point, text, color):
    """A triangle whose tip is at (x, y), pointing right (point 1) or left (-1), with its value beside it."""
    path = QPainterPath()
    path.moveTo(x, y)
    path.lineTo(x - 8 * point, y - 6)
    path.lineTo(x - 8 * point, y + 6)
    path.closeSubpath()
    painter.fillPath(path, color)
    painter.setPen(color)
    painter.drawText(QPointF(x - 40 if point < 0 else x + 2, y - 8), text)


def bus_pfd_class(base):
    """The frozen PFD whose Mach number does not sit on the speed tape's labels."""
    if base in _classes:
        return _classes[base]

    class RepairedPrimaryFlightDisplay(base):
        def draw_airspeed_tape(self, painter):
            tape_width = min(self.width() / 8, 70)
            self.target_airspeed = self.airspeed  # the frozen marker is hidden: the bug below replaces it
            result = super().draw_airspeed_tape(_MachMovingPainter(painter, tape_width))
            target = self._autopilot().get("airspeed")
            if target is not None and self.validity.is_valid("airspeed"):
                _tape_bug(painter, 20.0, self.height() / 2 + _clamp((target - self.airspeed) / 10.0, 5) * _TICK,
                          1, f"{int(round(target)):03d}", self.target_color)
            return result

        def draw_altitude_tape(self, painter):
            self.target_altitude = self.altitude
            result = super().draw_altitude_tape(painter)
            targets = self._autopilot()
            if not self.validity.is_valid("altitude"):
                return result
            tape_width = min(self.width() / 8, 80)
            x = self.width() - tape_width - 20
            target = targets.get("altitude")
            if target is not None:
                # the tape's own labels put higher altitudes lower, so the bug sits beside the label of its value
                _tape_bug(painter, x + tape_width, self.height() / 2 + _clamp((target - self.altitude) / 100.0, 5) * _TICK,
                          -1, f"{int(round(target)):05d}", self.target_color)
            if "vertical_speed" in targets:
                painter.setPen(self.target_color)
                painter.drawText(QPointF(x, self.height() / 2 + 6 * _TICK),
                                 f"VS {int(round(targets['vertical_speed'])):+d}")
            return result

        def draw_heading_indicator(self, painter):
            result = super().draw_heading_indicator(painter)
            targets = self._autopilot()
            target = targets.get("heading")
            if target is None or not self.validity.is_valid("heading"):
                return result
            step = min(self.width() / 16, 50) * 1.2  # ten degrees
            off = (target - self.heading + 180.0) % 360.0 - 180.0
            x = self.width() / 2 + _clamp(off / 10.0, 3) * step
            top = self.height() / 10 + 15  # the heading box's lower edge
            path = QPainterPath()
            path.moveTo(x, top)
            path.lineTo(x - 6, top + 10)
            path.lineTo(x + 6, top + 10)
            path.closeSubpath()
            painter.fillPath(path, self.target_color)
            painter.setPen(self.target_color)
            label = f"{int(round(target)) % 360:03d}" + (" RTE" if targets.get("route") else "")
            painter.drawText(QPointF(x - 10, top + 24), label)
            return result

        def _autopilot(self):
            feed = getattr(self, "fms", None)
            return feed.autopilot_targets() if hasattr(feed, "autopilot_targets") else {}

    _classes[base] = RepairedPrimaryFlightDisplay
    return RepairedPrimaryFlightDisplay


def bus_tsd_class(base):
    """The frozen TSD whose metrics panel is drawn with no brush."""
    if base in _classes:
        return _classes[base]

    class RepairedTacticalSituationDisplay(base):
        def _draw_metrics(self, painter, r):
            painter.save()
            painter.setBrush(Qt.BrushStyle.NoBrush)  # the contacts' red brush is still set when the panel is framed
            try:
                return super()._draw_metrics(painter, r)
            finally:
                painter.restore()

    _classes[base] = RepairedTacticalSituationDisplay
    return RepairedTacticalSituationDisplay


def apply_mfd_repairs(cls, base):
    """Put the ENGINE page in the menu of `cls` (the bus MFD over the frozen `base`) and make the terrain page's health
    mean health. Set on the class itself, so the class keeps its name and its place over the frozen one."""
    from FMOFP.Interfaces.userInterface.displays.base_display import DisplayPage

    def __init__(self, *args, **kwargs):
        base.__init__(self, *args, **kwargs)
        if DisplayPage.ENGINE not in self.pages:
            at = self.pages.index(DisplayPage.SYSTEMS) + 1 if DisplayPage.SYSTEMS in self.pages else len(self.pages)
            self.pages.insert(at, DisplayPage.ENGINE)

    def draw_page_content(self, painter):
        if self.current_page != DisplayPage.ENGINE:
            return base.draw_page_content(self, painter)
        title_height = float(self.height()) / 12
        menu_width = float(self.width()) / 5
        margin = 20.0
        content_rect = QRectF(menu_width + margin, title_height + margin,
                              float(self.width()) - menu_width - margin * 2,
                              float(self.height()) - title_height - margin * 2)
        painter.setPen(self.hud_color)
        painter.save()
        try:
            self.draw_engine_page(painter, content_rect)
        finally:
            painter.restore()
        return None

    def _read_tfr_clearance(self):
        clearance, level = base._read_tfr_clearance(self)
        # The level (CLEAR, LOW, CAUTION, PULL_UP) is the clearance's state, not the radar's: a radar that reports a
        # clearance is working.
        return clearance, ("UNKNOWN" if clearance is None or level == "UNKNOWN" else "NORMAL")

    cls.__init__ = __init__
    cls.draw_page_content = draw_page_content
    cls._read_tfr_clearance = _read_tfr_clearance

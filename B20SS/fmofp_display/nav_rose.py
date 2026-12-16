"""The MFD's Navigation page draws its cardinal letters (ICD v1.30) and its range ring (ICD v1.31) from the bus.

The frozen `MultiFunctionDisplay.draw_nav_page` draws a circle and the four letters N, E, S, W at fixed places, from
the list `points = [("N", 0), ("E", 90), ("S", 180), ("W", 270)]` (each letter at that many degrees clockwise from
the top of the circle). It read nothing. The flight management computer now computes a compass rose from the true
heading and carries it in FMS_FLIGHT_DATA (`rose_north` ... `rose_west`, validity `rose_ssm`): where each cardinal
point lies clockwise from the nose. `BusMultiFunctionDisplay` is the frozen class with that one assignment replaced by
`self._compass_points()` (`holographic.rewrite_methods`, the frozen source changed in its syntax tree at import): the
letters turn with the heading, and none is drawn while the bus does not vouch for the rose.

The circle is the navigation display's range ring (v1.31): the mission computer chooses its scale and carries it in
MSN_STATUS (`nav_range`, nm; 0 = not vouched for). The frozen statements that draw it (the `compass_rect = ...`
assignment and the `if use_gradients: ... else: ...` that follows, everything before `points = ...`) are wrapped in
`if self._ring_drawn():`, with the range label `<N> NM` drawn inside the same test (a counted "guards" rewrite), so
no part of the ring is drawn while the bus does not vouch for a scale. `center` and `radius` are computed before
the ring, as the frozen method does, so the letters do not depend on it.

The frozen file is not edited. The standard MFD only: the MODERN theme's holographic MFD has no compass.
"""
import ast
import inspect

from PyQt6.QtCore import QRectF, Qt

from fmofp_display.holographic import RewriteError, rewrite_methods

RING_STATEMENTS = 2  # `compass_rect = QRectF(...)` and `if use_gradients: ... else: painter.drawEllipse(...)`
NAV_REWRITES = {"draw_nav_page": {
    "calls": [("points", "_compass_points")],
    "guards": [("compass_rect", "points", "_ring_drawn", ("_draw_ring_label", ("painter", "center", "radius")),
                RING_STATEMENTS)],
}}
LABEL_WIDTH = 70.0
LABEL_HEIGHT = 20.0
LABEL_OFFSET = 0.75  # of the radius, along each axis from the centre: just outside the ring at its lower right

_classes = {}


def _nav_page(cls):
    filename = inspect.getsourcefile(cls)
    with open(filename, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename)
    class_node = next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == cls.__name__), None)
    if class_node is None:
        return None
    return next((n for n in class_node.body if isinstance(n, ast.FunctionDef) and n.name == "draw_nav_page"), None)


def count_point_lists(cls):
    """How many `points = [...]` assignments the frozen draw_nav_page holds (the rewrite wants exactly one)."""
    method = _nav_page(cls)
    if method is None:
        return 0
    return sum(1 for n in ast.walk(method)
               if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
               and n.targets[0].id == "points" and isinstance(n.value, ast.List))


def count_ring_statements(cls):
    """How many statements the frozen draw_nav_page has from `compass_rect = ...` up to `points = ...` in the same
    block (the ring the rewrite wraps; it wants RING_STATEMENTS), or 0 when they are not in one block."""
    method = _nav_page(cls)
    if method is None:
        return 0
    for node in ast.walk(method):
        body = getattr(node, "body", None)
        if not isinstance(body, list):
            continue
        names = [s.targets[0].id if isinstance(s, ast.Assign) and len(s.targets) == 1
                 and isinstance(s.targets[0], ast.Name) else None for s in body]
        if "compass_rect" in names and "points" in names:
            return names.index("points") - names.index("compass_rect")
    return 0


def ring_label_rect(center, radius):
    """Where the range label goes: just outside the ring at its lower right, clear of the S and E letters' boxes."""
    return QRectF(center.x() + radius * LABEL_OFFSET, center.y() + radius * LABEL_OFFSET, LABEL_WIDTH, LABEL_HEIGHT)


def bus_mfd_class(base):
    """BusMultiFunctionDisplay over the frozen `base` (MultiFunctionDisplay), built once. Raises RewriteError when the
    frozen draw_nav_page does not hold the fixed list exactly once, or its ring is not the statements expected."""
    if base in _classes:
        return _classes[base]
    found = count_point_lists(base)
    if found != 1:
        raise RewriteError(f"{base.__name__}.draw_nav_page: {found} `points = [...]` lists, expected exactly 1")
    ring = count_ring_statements(base)
    if ring != RING_STATEMENTS:
        raise RewriteError(f"{base.__name__}.draw_nav_page: {ring} ring statements before `points`, "
                           f"expected {RING_STATEMENTS}")
    rebuilt = rewrite_methods(base, NAV_REWRITES)

    class BusMultiFunctionDisplay(base):
        """The frozen MFD whose Navigation page draws the FMS's compass rose and the mission computer's range ring."""

        compass_feed = None  # the SystemsFeed; set by make_mfd once the display is built

        def _compass_points(self):
            feed = self.compass_feed
            return feed.compass_points() if feed is not None else []

        def _ring_range(self):
            feed = self.compass_feed
            return feed.nav_ring_range() if feed is not None else None

        def _ring_drawn(self):
            return self._ring_range() is not None

        def _draw_ring_label(self, painter, center, radius):
            nm = self._ring_range()
            if nm is None:
                return
            painter.save()
            painter.setPen(self.hud_color)
            painter.drawText(ring_label_rect(center, radius),
                             Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, f"{nm} NM")
            painter.restore()

    BusMultiFunctionDisplay.draw_nav_page = rebuilt["draw_nav_page"]
    from fmofp_display.display_repairs import apply_mfd_repairs
    apply_mfd_repairs(BusMultiFunctionDisplay, base)  # the ENGINE page and the terrain page's health (B6)
    _classes[base] = BusMultiFunctionDisplay
    return BusMultiFunctionDisplay

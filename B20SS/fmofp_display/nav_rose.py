"""The MFD's Navigation page draws its cardinal letters from the bus (ICD v1.30).

The frozen `MultiFunctionDisplay.draw_nav_page` draws a circle and the four letters N, E, S, W at fixed places, from
the list `points = [("N", 0), ("E", 90), ("S", 180), ("W", 270)]` (each letter at that many degrees clockwise from
the top of the circle). It read nothing. The flight management computer now computes a compass rose from the true
heading and carries it in FMS_FLIGHT_DATA (`rose_north` ... `rose_west`, validity `rose_ssm`): where each cardinal
point lies clockwise from the nose. `BusMultiFunctionDisplay` is the frozen class with that one assignment replaced by
`self._compass_points()` (`holographic.rewrite_methods`, the frozen source changed in its syntax tree at import): the
letters turn with the heading, and none is drawn while the bus does not vouch for the rose. The frozen file is not
edited. The standard MFD only: the MODERN theme's holographic MFD has no compass.
"""
import ast
import inspect

from fmofp_display.holographic import RewriteError, rewrite_methods

NAV_REWRITES = {"draw_nav_page": {"calls": [("points", "_compass_points")]}}

_classes = {}


def count_point_lists(cls):
    """How many `points = [...]` assignments the frozen draw_nav_page holds (the rewrite wants exactly one)."""
    filename = inspect.getsourcefile(cls)
    with open(filename, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename)
    class_node = next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == cls.__name__), None)
    if class_node is None:
        return 0
    method = next((n for n in class_node.body if isinstance(n, ast.FunctionDef) and n.name == "draw_nav_page"), None)
    if method is None:
        return 0
    return sum(1 for n in ast.walk(method)
               if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
               and n.targets[0].id == "points" and isinstance(n.value, ast.List))


def bus_mfd_class(base):
    """BusMultiFunctionDisplay over the frozen `base` (MultiFunctionDisplay), built once. Raises RewriteError when the
    frozen draw_nav_page does not hold the fixed list exactly once."""
    if base in _classes:
        return _classes[base]
    found = count_point_lists(base)
    if found != 1:
        raise RewriteError(f"{base.__name__}.draw_nav_page: {found} `points = [...]` lists, expected exactly 1")
    rebuilt = rewrite_methods(base, NAV_REWRITES)

    class BusMultiFunctionDisplay(base):
        """The frozen MFD whose Navigation page draws the FMS's compass rose."""

        compass_feed = None  # the SystemsFeed; set by make_mfd once the display is built

        def _compass_points(self):
            feed = self.compass_feed
            return feed.compass_points() if feed is not None else []

    BusMultiFunctionDisplay.draw_nav_page = rebuilt["draw_nav_page"]
    _classes[base] = BusMultiFunctionDisplay
    return BusMultiFunctionDisplay

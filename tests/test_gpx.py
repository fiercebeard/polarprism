"""Reading and writing the GPX files that hold a route."""

from __future__ import annotations

import os
import tempfile

from routes.gpx import gpx_text, write_gpx
from routes.parser import Route, Waypoint, load_gpx


def test_written_file_reads_back_with_the_same_points() -> None:
    route = Route("Marks", [Waypoint(41.5, -81.75, "Start"), Waypoint(41.6, -81.9, "Gate")])
    text = gpx_text(route)
    assert "topografix.com/GPX/1/1" in text
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "nested", "marks.gpx")
        write_gpx(path, route)
        loaded = load_gpx(path)
    assert loaded is not None
    assert [wp.name for wp in loaded.waypoints] == ["Start", "Gate"]
    assert abs(loaded.waypoints[1].lon - -81.9) < 1e-6

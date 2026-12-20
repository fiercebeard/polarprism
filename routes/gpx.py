"""Writing route files in the GPX format."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET

from routes.parser import Route

GPX_NS = "http://www.topografix.com/GPX/1/1"


def gpx_text(route: Route) -> str:
    """The XML for one route as a ``<gpx><rte>`` document."""
    gpx = ET.Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "PolarPrism",
            "xmlns": GPX_NS,
            "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            "xsi:schemaLocation": f"{GPX_NS} http://www.topografix.com/GPX/1/1/gpx.xsd",
        },
    )
    rte = ET.SubElement(gpx, "rte")
    name = ET.SubElement(rte, "name")
    name.text = route.name
    for wp in route.waypoints:
        pt = ET.SubElement(rte, "rtept", {"lat": f"{wp.lat:.7f}", "lon": f"{wp.lon:.7f}"})
        label = ET.SubElement(pt, "name")
        label.text = wp.name
    ET.indent(gpx)
    return ET.tostring(gpx, encoding="unicode")


def write_gpx(path: str, route: Route) -> None:
    """Write ``route`` to ``path``; any folder on the way is created."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(gpx_text(route))

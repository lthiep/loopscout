from xml.etree.ElementTree import Element, SubElement, tostring

from ..models import SavedRoute


def safe_gpx_filename(name: str) -> str:
    safe = "".join(character for character in name if character.isalnum() or character in "-_ ")
    return f"{safe.strip() or 'loopscout-route'}.gpx"


def build_gpx(route: SavedRoute) -> bytes:
    root = Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "LoopScout",
            "xmlns": "http://www.topografix.com/GPX/1/1",
        },
    )
    metadata = SubElement(root, "metadata")
    SubElement(metadata, "name").text = route.name
    track = SubElement(root, "trk")
    SubElement(track, "name").text = route.name
    SubElement(track, "type").text = route.activity
    segment = SubElement(track, "trkseg")
    for point in route.geometry:
        attributes = {"lat": str(point["lat"]), "lon": str(point["lon"])}
        track_point = SubElement(segment, "trkpt", attributes)
        if point.get("ele") is not None:
            SubElement(track_point, "ele").text = str(point["ele"])
    return tostring(root, encoding="utf-8", xml_declaration=True)

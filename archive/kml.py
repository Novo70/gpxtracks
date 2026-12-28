"""Export the current track geometry without connecting recording gaps."""
import json
from xml.etree import ElementTree as ET

from . import metadata, waypoints


def render(row, points):
    root = ET.Element('kml', xmlns='http://www.opengis.net/kml/2.2')
    doc = ET.SubElement(root, 'Document')

    def placemark(name):
        mark = ET.SubElement(doc, 'Placemark')
        ET.SubElement(mark, 'name').text = waypoints.INVALID_XML.sub('�', name)
        return mark

    title = metadata.visible(json.loads(row['meta'])).get('Trackname') or row['title']
    track = placemark(title)
    line = ET.SubElement(ET.SubElement(track, 'Style'), 'LineStyle')
    ET.SubElement(line, 'color').text = 'ffaf600b'
    ET.SubElement(line, 'width').text = '4'
    geometry = ET.SubElement(track, 'MultiGeometry')
    for segment in json.loads(row['segments']):
        part = ET.SubElement(geometry, 'Point' if len(segment) == 1 else 'LineString')
        if len(segment) > 1:
            ET.SubElement(part, 'tessellate').text = '1'
        ET.SubElement(part, 'altitudeMode').text = 'clampToGround'
        ET.SubElement(part, 'coordinates').text = ' '.join(f'{lon},{lat}' for lat, lon in segment)
    for point in points:
        node = ET.SubElement(placemark(point['name']), 'Point')
        ET.SubElement(node, 'coordinates').text = f"{point['longitude']},{point['latitude']}"
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)

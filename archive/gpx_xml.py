"""GPX parsing and serialization without changing the global namespace registry."""
import xml.etree.ElementTree as ET

GPX = {'http://www.topografix.com/GPX/1/1','http://www.topografix.com/GPX/1/0'}
PREFIXES = {
    'http://www.garmin.com/xmlschemas/TrackPointExtension/v1':'gpxtpx',
    'http://www.garmin.com/xmlschemas/TrackPointExtension/v2':'gpxtpx2',
    'http://www.garmin.com/xmlschemas/GpxExtensions/v3':'gpxx',
    'http://www.garmin.com/xmlschemas/WaypointExtension/v1':'gpxwpx',
    'http://www.garmin.com/xmlschemas/TrackStatsExtension/v1':'gpxtrkx',
    'https://osmand.net':'osmand',
    'http://www.cluetrust.com/XML/GPXDATA/1/0':'gpxdata',
}


def serialize(root):
    default = root.tag[1:].partition('}')[0] if root.tag.startswith('{') else ''
    if default in GPX:
        root.set('xmlns',default)

    def visit(node, inherited):
        ns,_,local = node.tag[1:].partition('}') if node.tag.startswith('{') else ('','',node.tag)
        if ns == default and ns in GPX:
            node.tag = local
            if not inherited:
                node.set('xmlns',default)
            inherited = True
        elif not ns and inherited:
            node.set('xmlns','')
            inherited = False
        elif ns in PREFIXES:
            prefix = PREFIXES[ns]
            root.set('xmlns:'+prefix,ns)
            node.tag = prefix+':'+local
        # ElementTree still handles qualified attributes and unknown extensions.
        for child in node:
            visit(child,inherited)

    visit(root,default in GPX)
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)


class _GpxBuilder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError('DTD ist in GPX nicht zugelassen')


def parse(raw):
    try:
        return ET.fromstring(raw, parser=ET.XMLParser(target=_GpxBuilder()))
    except (ET.ParseError, LookupError) as exc:
        raise ValueError('Ungültiges GPX-XML') from exc
